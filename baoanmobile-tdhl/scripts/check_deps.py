# -*- coding: utf-8 -*-
"""环境自检脚本 — 安装后运行，检测所有依赖是否就绪。
输出 JSON 给 Agent 读取，Agent 根据结果引导用户修复。
"""
import json, os, sys, subprocess

CHECKS = []

def add(name, status, detail="", action=""):
    CHECKS.append({"name": name, "status": status, "detail": detail, "action": action})

# 1. Python 检查 — 优先用当前运行的 Python
found_py = sys.executable
if found_py:
    r = subprocess.run([found_py, "--version"], capture_output=True, text=True)
    add("Python", "ok", f"{found_py} → {r.stdout.strip()}")
else:
    for cmd in ["python3", "python"]:
        r = subprocess.run([cmd, "--version"], capture_output=True, text=True)
        if r.returncode == 0:
            found_py = cmd
            add("Python", "ok", r.stdout.strip())
            break
    if not found_py:
        add("Python", "fail", "未找到 Python", "请安装 Python 3.10+: https://www.python.org/downloads/")

# 2. config.json 检查
cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")
if os.path.exists(cfg_path):
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
        add("config.json", "ok", f"网格: {cfg.get('grid',{}).get('name','?')}")
    except:
        add("config.json", "fail", "配置文件损坏", "请重新创建 config.json")
else:
    add("config.json", "fail", "未找到 config.json", "请运行配置向导或从模板创建")

# 3. Kdocs CLI 检查 — 动态探测（跨平台）
kdocs_cli = None
kdocs_candidates = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "kdocs-cli", "kdocs-cli.exe"),  # Windows
    os.path.join(os.environ.get("APPDATA", ""), "npm", "kdocs-cli.cmd"),             # Windows npm
    os.path.expanduser("~/.local/bin/kdocs-cli"),                                     # Linux/macOS
]
for c in kdocs_candidates:
    if os.path.exists(c):
        kdocs_cli = c
        break
# PATH 回退：验证命令是否真的可执行
if not kdocs_cli:
    try:
        r = subprocess.run(["kdocs-cli", "version"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            kdocs_cli = "kdocs-cli"
    except:
        pass
if kdocs_cli:
    add("Kdocs CLI", "ok", f"已安装: {kdocs_cli}")
else:
    add("Kdocs CLI", "fail", "未找到 kdocs-cli",
        "请加载 references/setup_kdocs.md 按指引安装（CDN 二进制，非 npm 包）")

# 4. Kdocs 认证检查
if kdocs_cli:
    try:
        r = subprocess.run([kdocs_cli, "sheet", "--help"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            add("Kdocs 认证", "ok", "CLI 可正常调用")
        else:
            add("Kdocs 认证", "fail", f"CLI 返回 {r.returncode}",
                "请运行: kdocs-cli auth login 完成授权")
    except subprocess.TimeoutExpired:
        add("Kdocs 认证", "warn", "检查超时", "请手动确认 kdocs-cli 已授权")
    except:
        add("Kdocs 认证", "warn", "无法自动检测", "请手动确认 kdocs-cli 已授权")

# 5. 邮件连接器检查（WorkBuddy 平台内置，无法从 CLI 检测）
add("邮箱连接器", "warn", "WorkBuddy 邮箱连接器需在平台 UI 中配置",
    "在 WorkBuddy 左侧连接器管理页面，连接 QQ 邮箱或其他邮箱连接器")

# 6. Pillow 检查（长图生成依赖）
try:
    import PIL
    add("Pillow(长图)", "ok", f"Pillow {PIL.__version__}")
except ImportError:
    add("Pillow(长图)", "fail", "未安装，无法生成长图",
        f"安装: {found_py or 'python'} -m pip install Pillow")

# 汇总
ok_count = sum(1 for c in CHECKS if c["status"] == "ok")
warn_count = sum(1 for c in CHECKS if c["status"] == "warn")
fail_count = sum(1 for c in CHECKS if c["status"] == "fail")

summary = {
    "total": len(CHECKS),
    "ok": ok_count,
    "warn": warn_count,
    "fail": fail_count,
    "ready": fail_count == 0,
    "checks": CHECKS
}

print(json.dumps(summary, ensure_ascii=False, indent=2))
