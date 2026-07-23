# -*- coding: utf-8 -*-
"""环境自检脚本 — v1.1.0 借鉴 tdhl 模式。

运行后输出 JSON 给 Agent 读取，Agent 根据结果决定下一步：
- fail = Agent 必须自动修复（不抛命令给用户）
- warn = 不阻断，记录在后续步骤提示
- ok = 通过

Usage:
    python scripts/check_deps.py
    python scripts/check_deps.py --json   # 仅输出 JSON
"""
import json
import os
import subprocess
import sys

CHECKS = []


def add(name, status, detail="", action=""):
    CHECKS.append({
        "name": name,
        "status": status,  # ok / warn / fail
        "detail": detail,
        "action": action
    })


# ---------- 1. Python ----------
found_py = sys.executable
if found_py:
    r = subprocess.run([found_py, "--version"], capture_output=True, text=True)
    version_str = r.stdout.strip()
    # Check Python 3.10+
    try:
        major, minor = sys.version_info[:2]
        if major >= 3 and minor >= 10:
            add("Python", "ok", f"{found_py} → {version_str}")
        else:
            add("Python", "fail", f"{version_str} 版本过低",
                "请安装 Python 3.10+: https://www.python.org/downloads/")
    except Exception:
        add("Python", "ok", f"{found_py} → {version_str}")
else:
    add("Python", "fail", "未找到 Python",
        "请安装 Python 3.10+: https://www.python.org/downloads/")


# ---------- 2. config.json ----------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
CFG_PATH = os.path.join(SKILL_DIR, "config.json")

if os.path.exists(CFG_PATH):
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
        transport = cfg.get("email_account", {}).get("transport", "?")
        channel = cfg.get("output", {}).get("channel", "?")
        add("config.json", "ok",
            f"transport={transport}, channel={channel}")
    except Exception as e:
        add("config.json", "fail", f"配置文件损坏: {e}",
            "请重新创建 config.json（参考 config.json 模板）")
else:
    add("config.json", "fail", "未找到 config.json",
        "请运行 Phase 1 配置向导，或从模板创建 config.json")


# ---------- 3. Python 依赖（openpyxl / xlrd / msoffcrypto）----------
def check_python_pkg(pkg_name, import_name=None):
    """Check if a Python package is importable."""
    import_name = import_name or pkg_name
    try:
        result = subprocess.run(
            [found_py, "-c", f"import {import_name}; print({import_name}.__version__)"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            return True, result.stdout.strip()
        return False, result.stderr.strip()
    except Exception as e:
        return False, str(e)

for pkg, imp in [("openpyxl", "openpyxl"), ("xlrd", "xlrd"), ("msoffcrypto", "msoffcrypto")]:
    ok, ver = check_python_pkg(pkg, imp)
    if ok:
        add(f"Python pkg: {pkg}", "ok", ver)
    else:
        add(f"Python pkg: {pkg}", "fail", "未安装",
            f"Agent 自动安装: {found_py} -m pip install {pkg}" +
            ("==1.2.0" if pkg == "xlrd" else ""))


# ---------- 4. himalaya CLI（仅 transport=himalaya 时必查）----------
transport = cfg.get("email_account", {}).get("transport", "himalaya") if os.path.exists(CFG_PATH) else "himalaya"

if transport == "himalaya":
    himalaya_bin = None
    # Try PATH
    try:
        r = subprocess.run(["himalaya", "--version"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            himalaya_bin = "himalaya"
            add("himalaya CLI", "ok", r.stdout.strip())
    except Exception:
        pass

    if not himalaya_bin:
        # Try common install locations
        candidates = [
            "/opt/homebrew/bin/himalaya",  # macOS arm64
            "/usr/local/bin/himalaya",     # macOS Intel / Linux
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "himalaya", "himalaya.exe"),  # Windows
        ]
        for c in candidates:
            if os.path.exists(c):
                himalaya_bin = c
                add("himalaya CLI", "ok", f"已安装: {c}")
                break

    if not himalaya_bin:
        add("himalaya CLI", "fail", "未找到 himalaya",
            "macOS: brew install himalaya | Linux: cargo install himalaya | Windows: 下载 release")

    # Check himalaya config
    himalaya_cfg_paths = [
        os.path.expanduser("~/.config/himalaya/config.toml"),
        os.path.expanduser("~/Library/Application Support/himalaya/config.toml"),
        os.path.join(os.environ.get("APPDATA", ""), "himalaya", "config.toml"),
    ]
    cfg_found = False
    for p in himalaya_cfg_paths:
        if os.path.exists(p):
            add("himalaya config", "ok", p)
            cfg_found = True
            break
    if not cfg_found:
        add("himalaya config", "fail", "未找到 config.toml",
            "Agent 自动创建配置（参考 assets/himalaya-config.template.toml），需用户提供 IMAP host + 授权码")
elif transport == "agent-mail-connector":
    add("himalaya CLI", "warn", "使用 WorkBuddy agent-mail connector，无需 himalaya",
        "在 WorkBuddy 连接器管理页面连接 agent-mail")
else:
    add("himalaya CLI", "warn", f"未知 transport: {transport}",
        "在 config.json 设置 transport 为 himalaya 或 agent-mail-connector")


# ---------- 5. 输出渠道可达性 ----------
channel = cfg.get("output", {}).get("channel", "feishu") if os.path.exists(CFG_PATH) else "feishu"

if channel == "feishu":
    chat_id = cfg.get("output", {}).get("feishu_chat_id", "") if os.path.exists(CFG_PATH) else ""
    if chat_id:
        add("飞书渠道", "ok", f"chat_id={chat_id}")
    else:
        add("飞书渠道", "warn", "feishu_chat_id 未配置",
            "Phase 1 步骤 1.4 时填入 oc_xxx")
elif channel == "clawbot":
    webhook = cfg.get("output", {}).get("clawbot_webhook_url", "") if os.path.exists(CFG_PATH) else ""
    if webhook:
        add("Clawbot 渠道", "ok", f"webhook={webhook[:40]}...")
    else:
        add("Clawbot 渠道", "warn", "clawbot_webhook_url 未配置",
            "Phase 1 步骤 1.4 时填入 webhook URL")
elif channel == "markdown":
    md_dir = cfg.get("output", {}).get("markdown_dir", "output") if os.path.exists(CFG_PATH) else "output"
    abs_md_dir = os.path.join(SKILL_DIR, md_dir) if not os.path.isabs(md_dir) else md_dir
    try:
        os.makedirs(abs_md_dir, exist_ok=True)
        # Test write
        test_file = os.path.join(abs_md_dir, ".write_test")
        with open(test_file, "w") as f:
            f.write("ok")
        os.remove(test_file)
        add("Markdown 渠道", "ok", f"目录可写: {abs_md_dir}")
    except Exception as e:
        add("Markdown 渠道", "fail", f"目录不可写: {e}",
            f"修改目录权限或更换 markdown_dir")


# ---------- 输出 ----------
fail_count = sum(1 for c in CHECKS if c["status"] == "fail")
warn_count = sum(1 for c in CHECKS if c["status"] == "warn")
ok_count = sum(1 for c in CHECKS if c["status"] == "ok")

result = {
    "ok": fail_count == 0,
    "fail_count": fail_count,
    "warn_count": warn_count,
    "ok_count": ok_count,
    "checks": CHECKS,
    "next_phase": "Phase 1" if fail_count == 0 else "fix_failures",
    "agent_action": "自动修复所有 fail 项" if fail_count > 0 else "进入 Phase 1 配置向导"
}

# Pretty print
if "--json" in sys.argv:
    print(json.dumps(result, ensure_ascii=False, indent=2))
else:
    print(f"\n{'='*60}")
    print(f"  环境自检 — oa-mail-briefing v1.2.0")
    print(f"{'='*60}\n")
    for c in CHECKS:
        icon = {"ok": "✅", "warn": "⚠️ ", "fail": "❌"}[c["status"]]
        print(f"  {icon} {c['name']:<22} {c['detail']}")
        if c["status"] != "ok" and c["action"]:
            print(f"      → {c['action']}")
    print(f"\n{'='*60}")
    print(f"  统计: {ok_count} ok / {warn_count} warn / {fail_count} fail")
    print(f"  下一步: {result['agent_action']}")
    print(f"{'='*60}\n")
    # Also output JSON for Agent parsing
    print("--- JSON ---")
    print(json.dumps(result, ensure_ascii=False, indent=2))
