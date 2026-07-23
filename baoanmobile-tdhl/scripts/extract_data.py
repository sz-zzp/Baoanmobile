# -*- coding: utf-8 -*-
"""从金山文档按网格筛选抽取全量行（参数化版）。
从 config.json 读取：file_id, sheet_id, grid.filter_column, grid.filter_value
"""
import subprocess, json, os, sys

def load_config():
    base = os.path.dirname(os.path.abspath(__file__))
    skill_root = os.path.dirname(base) if os.path.basename(base) == "scripts" else base
    for _ in range(2):
        cfg_path = os.path.join(skill_root, "config.json")
        if os.path.exists(cfg_path):
            break
        skill_root = os.path.dirname(skill_root)
    if not os.path.exists(cfg_path):
        print("错误: 找不到 config.json，请先运行配置向导", file=sys.stderr)
        sys.exit(1)
    with open(cfg_path, encoding="utf-8") as f:
        return json.load(f), skill_root

def find_kdocs_cli():
    """自动查找 kdocs-cli 路径（跨平台，不硬编码用户名）"""
    candidates = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "kdocs-cli", "kdocs-cli.exe"),  # Windows
        os.path.expanduser("~/.local/bin/kdocs-cli"),                                     # Linux/macOS
        "kdocs-cli",  # PATH 回退
    ]
    for c in candidates:
        if c == "kdocs-cli" or os.path.exists(c):
            return c
    print("错误: 找不到 kdocs-cli。请先安装金山文档 CLI", file=sys.stderr)
    sys.exit(1)

def main():
    cfg, ROOT = load_config()
    g = cfg["grid"]
    kd = cfg["kdocs"]
    col = cfg["columns"]

    BASE = ROOT
    CLI = find_kdocs_cli()
    OUT = os.path.join(BASE, "data.json")
    PAGE_SIZE = 500
    ROW_TO = 7777
    COL_TO = max(v for k, v in col.items() if isinstance(v, int))  # 读取到最大列号，跳过 _说明 等非数字字段

    def call_kdocs(payload):
        p = os.path.join(BASE, "_payload.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        r = subprocess.run([CLI, "sheet", "find-range-data", "--file", p, "--compact"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            print("CLI ERR:", r.stderr[:500], file=sys.stderr)
            raise RuntimeError("kdocs-cli failed")
        # kdocs-cli v2.5.12+ 可能追加版本警告行，只取第一行 JSON
        first_line = r.stdout.strip().split('\n')[0]
        return json.loads(first_line)

    all_rows = {}
    page = 1
    total_reported = None

    while True:
        payload = {
            "file_id": kd["file_id"],
            "worksheet_id": kd["sheet_id"],
            "range": {"col_from": 0, "col_to": COL_TO, "row_from": 0, "row_to": ROW_TO},
            "page": {"page": page, "page_size": PAGE_SIZE},
            "filter": {
                "condition": [{
                    "col": g["filter_column"],
                    "info": [{"value": g["filter_value"]}],
                    "mode": "filter_mode_and"
                }]
            },
            "show_total": True,
        }
        d = call_kdocs(payload)
        inner = d["data"]["data"]
        rd = inner.get("range_data", [])
        if total_reported is None:
            total_reported = inner.get("total")
        if not rd:
            break
        for c in rd:
            r = c["row_from"]
            col_idx = c["col_from"]
            all_rows.setdefault(r, {})[col_idx] = c.get("cell_text", c.get("original_cell_value", ""))
        if len(rd) < PAGE_SIZE:
            break
        page += 1
        if page > 60:
            break

    # 校验筛选值
    bad = [r for r in all_rows if all_rows[r].get(g["filter_column"], "") != g["filter_value"]]
    rows = [{"row": r, "cells": all_rows[r]} for r in sorted(all_rows)]

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)

    print(f"抽取 {g['filter_value']} 行: {len(rows)} 条 (接口total={total_reported}, 误命中={len(bad)})")
    print(f"已保存: {OUT}")

if __name__ == "__main__":
    main()
