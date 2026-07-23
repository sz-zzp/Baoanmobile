# -*- coding: utf-8 -*-
"""将 fill_plan.json 中的建议认领人写回金山文档（参数化版）。
从 config.json 读取：file_id, sheet_id, auto_fill.fill_column
"""
import json, os, sys, subprocess

def main():
    base = os.path.dirname(os.path.abspath(__file__))
    skill_root = os.path.dirname(base) if os.path.basename(base) == "scripts" else base
    for _ in range(2):
        cfg_path = os.path.join(skill_root, "config.json")
        if os.path.exists(cfg_path):
            break
        skill_root = os.path.dirname(skill_root)

    if not os.path.exists(cfg_path):
        print("错误: 找不到 config.json", file=sys.stderr)
        sys.exit(1)

    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)

    kd = cfg["kdocs"]
    af = cfg["auto_fill"]
    FILE_ID = kd["file_id"]
    SHEET_ID = kd["sheet_id"]
    COL_PERSON = af["fill_column"]
    BATCH_SIZE = 20

    # 查找 kdocs-cli（跨平台，不硬编码用户名）
    cli_candidates = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "kdocs-cli", "kdocs-cli.exe"),  # Windows
        os.path.expanduser("~/.local/bin/kdocs-cli"),                                     # Linux/macOS
        "kdocs-cli",  # PATH 回退
    ]
    CLI = None
    for c in cli_candidates:
        if os.path.exists(c) or c == "kdocs-cli":
            CLI = c
            break
    if not CLI:
        print("错误: 找不到 kdocs-cli", file=sys.stderr)
        sys.exit(1)

    plan_path = os.path.join(skill_root, "fill_plan.json")
    if not os.path.exists(plan_path):
        print("错误: 找不到 fill_plan.json，请先运行 analyze_report.py", file=sys.stderr)
        sys.exit(1)

    with open(plan_path, encoding="utf-8") as f:
        plan = [x for x in json.load(f) if x.get("suggest")]

    if not plan:
        print("无需写回：所有行已有认领人")
        return

    print(f"待写回: {len(plan)} 条")

    def call_kdocs(payload):
        p = os.path.join(skill_root, "_wb_payload.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        r = subprocess.run([CLI, "sheet", "update-range-data", "--file", p, "--compact"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            print("CLI ERR:", r.stderr[:500], file=sys.stderr)
            raise RuntimeError("writeback failed")
        first_line = r.stdout.strip().split('\n')[0]
        return json.loads(first_line)

    batches = []
    for i in range(0, len(plan), BATCH_SIZE):
        chunk = plan[i:i + BATCH_SIZE]
        items = [
            {"opType": "formula", "rowFrom": x["row"], "rowTo": x["row"],
             "colFrom": COL_PERSON, "colTo": COL_PERSON, "formula": x["suggest"]}
            for x in chunk
        ]
        batches.append(items)

    success_count = 0
    for bi, rd in enumerate(batches):
        payload = {"file_id": FILE_ID, "sheetId": SHEET_ID, "rangeData": rd}
        result = call_kdocs(payload)
        code = result.get("code", -1)
        msg = result.get("msg", "")
        if code == 0:
            success_count += len(rd)
        print(f"  批次{bi + 1}/{len(batches)}: code={code} msg={msg} ({len(rd)}条)")

    # 验证
    rows_to_check = sorted(set(x["row"] for x in plan))
    min_r = min(rows_to_check)
    max_r = max(rows_to_check)
    read_payload = {
        "file_id": FILE_ID,
        "sheetId": SHEET_ID,
        "range": {"rowFrom": min_r, "rowTo": max_r, "colFrom": COL_PERSON, "colTo": COL_PERSON}
    }
    vp = os.path.join(skill_root, "_verify_payload.json")
    with open(vp, "w", encoding="utf-8") as f:
        json.dump(read_payload, f, ensure_ascii=False)
    r2 = subprocess.run([CLI, "sheet", "get-range-data", "--file", vp, "--compact"],
                        capture_output=True, text=True, encoding="utf-8")
    d2 = json.loads(r2.stdout.strip().split('\n')[0])
    cells = d2["data"]["detail"]["rangeData"]
    actual = {}
    for c in cells:
        actual[c["rowFrom"]] = c.get("cellText", c.get("originalCellValue", ""))

    ok = 0
    mismatches = []
    for x in plan:
        expected = x["suggest"]
        got = actual.get(x["row"])
        if got == expected:
            ok += 1
        else:
            mismatches.append((x["row"], expected, got))

    print(f"\n验证: {ok}/{len(plan)} 匹配")
    if mismatches:
        print(f"不匹配 ({len(mismatches)}):")
        for row, exp, got in mismatches[:10]:
            print(f"  行{row}: 预期={exp}, 实际={got}")
    else:
        print("全部写入成功")


if __name__ == "__main__":
    main()
