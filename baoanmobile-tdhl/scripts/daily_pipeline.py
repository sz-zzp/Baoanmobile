# -*- coding: utf-8 -*-
"""退单回捞日报 · 通用一键管线（供 AI Agent 调用）
流程: 抽取(kdocs) → 分析 → 写回认领人 → 输出文件
注意：邮件发送由 Agent 根据 SKILL.md 指示完成，不在此脚本直接调用 agently-cli。

输出给 Agent 的 JSON 结果包含：
  - grid_name, total, rate, unclaimed, filled
  - text_path, image_path（相对路径）
  - email_subject, email_body（供 Agent 组装邮件）
  - recipients（从 config.json 的主送+抄送）
"""
import subprocess, json, os, sys, datetime

def load_config():
    base = os.path.dirname(os.path.abspath(__file__))
    skill_root = os.path.dirname(base) if os.path.basename(base) == "scripts" else base
    for _ in range(2):
        cfg_path = os.path.join(skill_root, "config.json")
        if os.path.exists(cfg_path):
            break
        skill_root = os.path.dirname(skill_root)
    if not os.path.exists(cfg_path):
        print(json.dumps({"ok": False, "error": "config.json not found"}, ensure_ascii=False))
        sys.exit(1)
    with open(cfg_path, encoding="utf-8") as f:
        return json.load(f), skill_root

def find_python():
    """自动查找可用 Python 路径"""
    candidates = [
        r"C:\Users\inst\.workbuddy\binaries\python\envs\default\Scripts\python.exe",
        r"C:\Users\inst\.workbuddy\binaries\python\versions\3.13.12\python.exe",
        r"C:\Users\inst\AppData\Local\Programs\Python\Python311\python.exe",
        "python",
        "python3",
    ]
    for c in candidates:
        if c in ("python", "python3"):
            return c
        if os.path.exists(c):
            return c
    return "python"

def main():
    cfg, ROOT = load_config()
    g = cfg["grid"]
    out_cfg = cfg["output"]
    email_cfg = cfg["email"]

    NOW = datetime.datetime.now()
    STAMP = NOW.strftime("%Y-%m-%d")
    GRID_NAME = g["name"]
    PY = find_python()
    SCRIPTS = os.path.join(ROOT, "scripts")

    result = {"ok": True, "grid": GRID_NAME, "date": STAMP, "steps": {}}

    # Step 1: 抽取数据
    try:
        r = subprocess.run([PY, os.path.join(SCRIPTS, "extract_data.py")],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        result["steps"]["extract"] = r.stdout.strip()
        if r.returncode != 0:
            result["ok"] = False
            result["error"] = f"extract failed: {r.stderr[-500:]}"
            print(json.dumps(result, ensure_ascii=False))
            sys.exit(1)
    except Exception as e:
        result["ok"] = False
        result["error"] = f"extract exception: {e}"
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(1)

    # Step 2: 分析
    try:
        r = subprocess.run([PY, os.path.join(SCRIPTS, "analyze_report.py")],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        result["steps"]["analyze"] = r.stdout.strip()[-5000:]
        if r.returncode != 0:
            result["ok"] = False
            result["error"] = f"analyze failed: {r.stderr[-500:]}"
            print(json.dumps(result, ensure_ascii=False))
            sys.exit(1)
    except Exception as e:
        result["ok"] = False
        result["error"] = f"analyze exception: {e}"
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(1)

    # Step 3: 写回
    try:
        r = subprocess.run([PY, os.path.join(SCRIPTS, "writeback.py")],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        result["steps"]["writeback"] = r.stdout.strip()[:1000]
        if r.returncode != 0:
            print(f"⚠️ 写回步骤出错: {r.stderr[-500:]}", file=sys.stderr)
    except Exception as e:
        print(f"⚠️ 写回步骤异常: {e}", file=sys.stderr)

    # Step 4: 收集输出文件
    out_dir = os.path.join(ROOT, out_cfg["dir"])
    txt_name = out_cfg["text_filename"].replace("{grid}", GRID_NAME).replace("{date}", STAMP)
    img_name = out_cfg["image_filename"].replace("{grid}", GRID_NAME).replace("{date}", STAMP)

    txt_path = os.path.join(out_dir, txt_name)
    img_path = os.path.join(out_dir, img_name)

    result["text_path"] = txt_path
    result["image_path"] = img_path
    result["text_exists"] = os.path.exists(txt_path)
    result["image_exists"] = os.path.exists(img_path)

    # Step 5: 组装邮件信息（供 Agent 使用）
    subject = f"{email_cfg['subject_prefix']} · {GRID_NAME}网格 · {NOW.strftime('%Y年%m月%d日')}"
    result["email_subject"] = subject
    result["recipients"] = {
        "primary": [r for r in email_cfg.get("primary", []) if r.get("email")],
        "cc": [r for r in email_cfg.get("cc", []) if r.get("email")],
    }
    result["email_transport"] = email_cfg.get("transport", "agently-cli")

    # 读取文字通报作为邮件正文
    if os.path.exists(txt_path):
        with open(txt_path, encoding="utf-8") as f:
            result["email_body"] = f.read()
    else:
        result["email_body"] = f"通报文件未生成，请检查数据源。\n网格: {GRID_NAME}\n日期: {STAMP}"

    # 清理临时文件
    for tmp in ["_payload.json", "_wb_payload.json", "_verify_payload.json"]:
        p = os.path.join(ROOT, tmp)
        if os.path.exists(p):
            try:
                os.remove(p)
            except:
                pass

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
