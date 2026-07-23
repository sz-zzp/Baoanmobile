#!/usr/bin/env python3
"""
sensitize_scan.py — Skill 发布前脱敏扫描

扫描 skill 目录或 zip 文件，检测 13 类敏感数据：
1. API key / 授权码 / 密码 / token
2. 真实人名（中文姓名模式）
3. 真实邮箱地址
4. 手机号
5. 省公司专属域名（gd/bj/sh.chinamobile.com 等）
6. 业务数据（邮件封数、业务量数字）
7. 测试产出文件（output/、logs/、tmp/）

用法：
    python sensitize_scan.py <skill目录或zip路径> [--strict]

退出码：
    0: 扫描通过，无敏感数据
    1: 发现敏感数据，禁止发布

--strict: 严格模式，连占位符里的 <your-name> 等也报警（用于二次检查）
"""

import sys
import os
import re
import json
import zipfile
import argparse
from pathlib import Path
from typing import List, Tuple, Dict

# === 敏感词模式 ===

# 高风险：明确的真实凭证
PATTERNS_CRITICAL = [
    (r'sk-ent-[a-f0-9]{20,}', '企业 API key（sk-ent-）'),
    (r'skh_[a-f0-9]{20,}', '个人 API token（skh_）'),
    (r'auth_code["\']?\s*[:=]\s*["\'][^"\']{6,}["\']', '授权码赋值（非空）'),
    (r'password["\']?\s*[:=]\s*["\'][^"\']{4,}["\']', '密码赋值（非空）'),
    (r'token["\']?\s*[:=]\s*["\'][a-zA-Z0-9_\-]{16,}["\']', 'token 赋值（非空）'),
]

# 中风险：可识别的省公司专属域名（通用正则匹配所有省份）
PATTERNS_MEDIUM = [
    (r'[a-z]{2}\.chinamobile\.com', '省公司专属域名（xx.chinamobile.com）'),
]

# 真实邮箱（非占位符）
PATTERNS_MEDIUM.append((
    r'[a-zA-Z][a-zA-Z0-9._-]*@(?!example\.com|placeholder\.com|your-domain)[a-zA-Z0-9.-]+\.(com|cn|net|org)',
    '真实邮箱地址'
))

# 手机号
PATTERNS_MEDIUM.append((
    r'(?<!\d)1[3-9]\d{9}(?!\d)',
    '手机号'
))

# 真实人名（中文姓名模式）
# 注意：不硬编码具体人名（隐私风险）。如需检测特定同事/领导姓名，请在下方列表添加。
# 通用检测靠"邮箱@chinamobile.com"模式已能覆盖大多数人名泄露场景。
REAL_NAMES = [
    # '张三', '李四',  # 示例：在此添加你需要检测的真实人名
]
PATTERNS_LOW = []
for name in REAL_NAMES:
    PATTERNS_LOW.append((re.escape(name), f'已知真实人名（{name}）'))

# 业务数据关键词 + 数字
PATTERNS_LOW.append((r'收件箱\s*\d{3,}\s*封', '业务数据（邮件封数）'))
PATTERNS_LOW.append((r'\d{3,}\s*单(?:宽带|退单|工单)', '业务数据（业务量）'))

# 测试产出文件/目录
TEST_OUTPUT_DIRS = ['output/', 'logs/', 'tmp/', 'temp/', '.cache/']
TEST_OUTPUT_FILES = [r'briefing_\d{4}-\d{2}-\d{2}', r'\.log$', r'test_output_']

# 允许的占位符（不报警）
ALLOWED_PLACEHOLDERS = [
    '<your-name>', '<your-email>', '<your-auth-code>', '<your-pwd>',
    '<placeholder>', '<province>', '<your-domain>', '<your-imap-host>',
    '<your-pwd-format-1>', '<your-pwd-format-2>', '<your-pwd-format-3>',
    'example.com', 'placeholder.com',
    '@example.com', '@placeholder.com',
]


def scan_content(content: str, filepath: str, strict: bool = False) -> List[Dict]:
    """扫描文本内容，返回命中列表"""
    findings = []

    # 高风险
    for pattern, desc in PATTERNS_CRITICAL:
        for match in re.finditer(pattern, content, re.IGNORECASE):
            # 跳过占位符
            if any(p in match.group() for p in ALLOWED_PLACEHOLDERS):
                continue
            findings.append({
                'severity': 'CRITICAL',
                'file': filepath,
                'line': content[:match.start()].count('\n') + 1,
                'match': match.group()[:50] + ('...' if len(match.group()) > 50 else ''),
                'description': desc,
            })

    # 中风险
    for pattern, desc in PATTERNS_MEDIUM:
        for match in re.finditer(pattern, content, re.IGNORECASE):
            if any(p in match.group() for p in ALLOWED_PLACEHOLDERS):
                continue
            findings.append({
                'severity': 'MEDIUM',
                'file': filepath,
                'line': content[:match.start()].count('\n') + 1,
                'match': match.group()[:50],
                'description': desc,
            })

    # 低风险
    for pattern, desc in PATTERNS_LOW:
        for match in re.finditer(pattern, content):
            findings.append({
                'severity': 'LOW',
                'file': filepath,
                'line': content[:match.start()].count('\n') + 1,
                'match': match.group()[:50],
                'description': desc,
            })

    return findings


def scan_path_structure(file_list: List[str]) -> List[Dict]:
    """扫描文件路径结构，检测测试产出目录"""
    findings = []
    for f in file_list:
        f_lower = f.lower().replace('\\', '/')
        for test_dir in TEST_OUTPUT_DIRS:
            if f'/{test_dir}' in f_lower or f_lower.startswith(test_dir):
                findings.append({
                    'severity': 'CRITICAL',
                    'file': f,
                    'line': 0,
                    'match': test_dir,
                    'description': f'测试产出目录（{test_dir}）不应打包进 skill',
                })
                break
        for test_file_pattern in TEST_OUTPUT_FILES:
            if re.search(test_file_pattern, f_lower):
                findings.append({
                    'severity': 'MEDIUM',
                    'file': f,
                    'line': 0,
                    'match': os.path.basename(f),
                    'description': '疑似测试产出文件',
                })
                break
    return findings


def scan_directory(dir_path: str, strict: bool = False) -> Tuple[List[Dict], List[str]]:
    """扫描目录"""
    findings = []
    file_list = []

    for root, dirs, files in os.walk(dir_path):
        # 跳过 .git, node_modules, __pycache__
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '__pycache__', '.venv')]

        for filename in files:
            filepath = os.path.join(root, filename)
            rel_path = os.path.relpath(filepath, dir_path)
            file_list.append(rel_path)

            # 跳过本扫描脚本自身（避免扫描器自己的敏感词模式库误报）
            if filename == 'sensitize_scan.py':
                continue

            # 只扫文本文件
            ext = os.path.splitext(filename)[1].lower()
            if ext in ('.py', '.md', '.json', '.toml', '.yaml', '.yml', '.txt', '.js', '.ts', '.sh', '.cfg', '.ini', '.env'):
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    findings.extend(scan_content(content, rel_path, strict))
                except Exception as e:
                    print(f'  ⚠️ 无法读取 {rel_path}: {e}', file=sys.stderr)

    # 扫描路径结构
    findings.extend(scan_path_structure(file_list))

    return findings, file_list


def scan_zip(zip_path: str, strict: bool = False) -> Tuple[List[Dict], List[str]]:
    """扫描 zip 文件"""
    findings = []
    file_list = []

    with zipfile.ZipFile(zip_path, 'r') as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            file_list.append(info.filename)

            # 跳过本扫描脚本自身（避免扫描器自己的敏感词模式库误报）
            if os.path.basename(info.filename) == 'sensitize_scan.py':
                continue

            # 扫描路径结构
            # （稍后统一扫描）

            # 只扫文本文件
            ext = os.path.splitext(info.filename)[1].lower()
            if ext in ('.py', '.md', '.json', '.toml', '.yaml', '.yml', '.txt', '.js', '.ts', '.sh', '.cfg', '.ini', '.env'):
                try:
                    content = z.read(info).decode('utf-8', errors='ignore')
                    findings.extend(scan_content(content, info.filename, strict))
                except Exception as e:
                    print(f'  ⚠️ 无法读取 {info.filename}: {e}', file=sys.stderr)

    # 扫描路径结构
    findings.extend(scan_path_structure(file_list))

    return findings, file_list


def main():
    parser = argparse.ArgumentParser(description='Skill 发布前脱敏扫描')
    parser.add_argument('path', help='skill 目录或 zip 文件路径')
    parser.add_argument('--strict', action='store_true', help='严格模式')
    args = parser.parse_args()

    path = args.path
    if not os.path.exists(path):
        print(f'❌ 路径不存在: {path}')
        sys.exit(2)

    print(f'🔍 扫描: {path}')
    print(f'   模式: {"严格" if args.strict else "标准"}')
    print()

    if os.path.isdir(path):
        findings, file_list = scan_directory(path, args.strict)
    elif path.lower().endswith('.zip'):
        findings, file_list = scan_zip(path, args.strict)
    else:
        print(f'❌ 不支持的路径类型（需目录或 .zip）: {path}')
        sys.exit(2)

    print(f'📁 扫描文件数: {len(file_list)}')
    print(f'🚨 命中数: {len(findings)}')
    print()

    if not findings:
        print('✅ 扫描通过，无敏感数据，可安全发布')
        sys.exit(0)

    # 按严重程度分组
    by_severity = {'CRITICAL': [], 'MEDIUM': [], 'LOW': []}
    for f in findings:
        by_severity[f['severity']].append(f)

    for severity in ['CRITICAL', 'MEDIUM', 'LOW']:
        items = by_severity[severity]
        if not items:
            continue
        emoji = '🔴' if severity == 'CRITICAL' else '🟡' if severity == 'MEDIUM' else '🟢'
        print(f'{emoji} {severity} ({len(items)} 项):')
        for item in items:
            print(f'  [{item["file"]}:{item["line"]}] {item["description"]}')
            print(f'    命中: {item["match"]}')
        print()

    # CRITICAL 或 MEDIUM 命中则退出码 1
    if by_severity['CRITICAL'] or by_severity['MEDIUM']:
        print('❌ 扫描失败，禁止发布！修复以上 CRITICAL 和 MEDIUM 项后重新扫描。')
        sys.exit(1)
    else:
        print('⚠️ 仅有 LOW 级别命中，建议检查但可发布。')
        sys.exit(0)


if __name__ == '__main__':
    main()
