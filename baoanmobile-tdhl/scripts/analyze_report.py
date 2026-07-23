# -*- coding: utf-8 -*-
"""退单回捞分析 + 文字通报 + 长图生成 + 写回计划（参数化版）。
从 config.json 读取所有配置，从 data.json 读取抽取数据。
"""
import json, os, sys
from collections import defaultdict, Counter
from datetime import datetime

def load_config():
    base = os.path.dirname(os.path.abspath(__file__))
    # 确保工作目录是技能根目录
    skill_root = os.path.dirname(base) if os.path.basename(base) == "scripts" else base
    # 试试回到上级
    for _ in range(3):
        cfg_path = os.path.join(skill_root, "config.json")
        if os.path.exists(cfg_path):
            break
        skill_root = os.path.dirname(skill_root)
    if not os.path.exists(cfg_path):
        print("错误: 找不到 config.json", file=sys.stderr)
        sys.exit(1)
    with open(cfg_path, encoding="utf-8") as f:
        return json.load(f), skill_root

def main():
    cfg, ROOT = load_config()
    g = cfg["grid"]
    col = cfg["columns"]
    out_cfg = cfg["output"]
    af = cfg["auto_fill"]

    OUT_DIR = os.path.join(ROOT, out_cfg["dir"])
    os.makedirs(OUT_DIR, exist_ok=True)

    NOW = datetime.now()
    DATE_STR = NOW.strftime("%Y年%m月%d日")
    STAMP = NOW.strftime("%Y-%m-%d")
    GRID_NAME = g["name"]

    SUCCESS_WORDS = {"是", "成功", "回捞成功", "已回捞", "y", "yes", "1"}

    data_path = os.path.join(ROOT, "data.json")
    if not os.path.exists(data_path):
        print(f"错误: 找不到 {data_path}，请先运行 extract_data.py", file=sys.stderr)
        sys.exit(1)

    with open(data_path, encoding="utf-8") as f:
        entries = json.load(f)

    def clean(v):
        return str(v).strip()

    def is_success(v):
        return clean(v).lower() in SUCCESS_WORDS

    # 解析数据
    data = []
    for e in entries:
        cells = {int(k): v for k, v in e["cells"].items()}
        row = e["row"]
        header_val = clean(cells.get(0, ""))
        grid_val = clean(cells.get(col["grid"], ""))
        if grid_val == g["filter_value"] and "是否回捞成功" not in header_val:
            data.append((row, cells))

    xi_total = len(data)
    print(f"有效数据行数: {xi_total}")

    # 每人回捞成功率
    person_stats = defaultdict(lambda: {"total": 0, "success": 0})
    for row, cells in data:
        p = clean(cells.get(col["person"], ""))
        a = cells.get(col["success"], "")
        if p and clean(a):
            person_stats[p]["total"] += 1
            if is_success(a):
                person_stats[p]["success"] += 1

    person_rate = []
    for n, s in person_stats.items():
        rt = round(s["success"] / s["total"] * 100) if s["total"] else 0
        person_rate.append((n, s["total"], s["success"], rt))
    person_rate.sort(key=lambda x: (-x[3], -x[1]))

    overall_s = sum(s["success"] for s in person_stats.values())
    overall_t = sum(s["total"] for s in person_stats.values())
    overall_rate = round(overall_s / overall_t * 100) if overall_t else 0

    # 未认领
    unclaimed = [(row, cells) for row, cells in data if not clean(cells.get(col["person"], ""))]
    unclaimed_n = len(unclaimed)
    comm_unclaimed = Counter(clean(cells.get(col["community"], "")) for row, cells in unclaimed if clean(cells.get(col["community"], "")))
    comm_unclaimed_list = comm_unclaimed.most_common()

    # 看管关系：社区→认领最多的人；兜底 装维站→认领最多的人
    comm_claimer = defaultdict(Counter)
    micro_claimer = defaultdict(Counter)
    for row, cells in data:
        p = clean(cells.get(col["person"], ""))
        c = clean(cells.get(col["community"], ""))
        m = clean(cells.get(col["micro"], ""))
        if p and c:
            comm_claimer[c][p] += 1
        if p and m:
            micro_claimer[m][p] += 1

    comm_manager = {c: cnt.most_common(1)[0][0] for c, cnt in comm_claimer.items()}
    micro_manager = {m: cnt.most_common(1)[0][0] for m, cnt in micro_claimer.items()}

    # 写回计划
    fill_plan = []
    still_unclaimed = []
    for row, cells in unclaimed:
        c = clean(cells.get(col["community"], ""))
        m = clean(cells.get(col["micro"], ""))
        sug = comm_manager.get(c) or micro_manager.get(m)
        fill_plan.append({"row": row, "community": c, "micro": m, "suggest": sug})
        if sug is None:
            still_unclaimed.append((row, cells))

    fillable = sum(1 for x in fill_plan if x["suggest"])

    # 保存社区→认领人映射（供兄弟网格参考 & 后续复用）
    mapping = {c: comm_manager.get(c) or micro_manager.get(next(
        (cells.get(col["micro"], "") for _r, cells in data if clean(cells.get(col["community"], ""))==c), ""
    )) for c in comm_claimer}
    mapping_path = os.path.join(ROOT, "community_owner.json")
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)

    # TOP10 社区
    comm_all = Counter(clean(cells.get(col["community"], "")) for row, cells in data if clean(cells.get(col["community"], "")))
    top10 = comm_all.most_common(10)

    # ===== 文字通报 =====
    def build_text():
        L = []
        L.append(f"【{cfg['email']['subject_prefix']} · {GRID_NAME}网格】{DATE_STR}")
        L.append("━" * 30)
        L.append(f"📊 核心数据（{g['filter_column']}列={g['filter_value']} 全量）")
        L.append(f"{GRID_NAME}退单总数：{xi_total} 条")
        L.append(f"已回捞成功（有认领人且标记成功）：{overall_s} 条")
        L.append(f"整体回捞成功率：{overall_rate}%")
        L.append("━" * 30)
        L.append("🏆 回捞成功率排行（按人）")
        for i, (n, t, s, rt) in enumerate(person_rate, 1):
            L.append(f"{i}. {n}：{s}/{t}（{rt}%）")
        L.append("━" * 30)
        zero = [n for (n, t, s, rt) in person_rate if rt == 0]
        if zero:
            L.append(f"🔴 回捞成功率 0% 人员（{len(zero)}人）：{'、'.join(zero)}")
        L.append("━" * 30)
        L.append("📋 退单 TOP10 社区")
        for i, (c, n) in enumerate(top10, 1):
            L.append(f"{i}. {c}：{n} 条")
        L.append("━" * 30)
        L.append(f"⚠️ 未认领（E空）：{unclaimed_n} 条 / {len(comm_unclaimed_list)} 小区")
        for c, n in comm_unclaimed_list:
            sug = comm_manager.get(c) or micro_manager.get(next(
                (x["micro"] for x in fill_plan if x["community"] == c), ""
            ))
            L.append(f"· {c}：{n} 条 → 建议认领人：{sug if sug else '（无匹配·待人工认领）'}")
        L.append("━" * 30)
        L.append(f"📌 自动补齐可填 {fillable} 条；仍空白（无看管关系）{len(still_unclaimed)} 条，需人工认领。")
        if still_unclaimed:
            still_comm = Counter(clean(cells.get(col["community"], "")) for row, cells in still_unclaimed if clean(cells.get(col["community"], "")))
            L.append("仍空白小区：" + "、".join(f"{c}({n})" for c, n in still_comm.most_common()))
        L.append("━" * 30)
        L.append(f"📎 数据来源：金山文档 · 子表《{cfg['kdocs']['sheet_name']}》")
        return "\n".join(L)

    text = build_text()

    # 替换文件名中的占位符
    txt_name = out_cfg["text_filename"].replace("{grid}", GRID_NAME).replace("{date}", STAMP)
    img_name = out_cfg["image_filename"].replace("{grid}", GRID_NAME).replace("{date}", STAMP)

    txt_path = os.path.join(OUT_DIR, txt_name)
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(text)

    # 保存写回计划
    plan_path = os.path.join(ROOT, "fill_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(fill_plan, f, ensure_ascii=False, indent=1)

    # ===== 长图（浅色商务风）=====
    try:
        from PIL import Image, ImageDraw, ImageFont
        FONT_PATHS = [
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/arphic/uming.ttc",
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/NotoSansSC-VF.ttf",
            "C:/Windows/Fonts/simhei.ttf",
            "/System/Library/Fonts/PingFang.ttc",
            "/Library/Fonts/PingFang.ttc",
        ]
        def load_font(size):
            for fp in FONT_PATHS:
                if os.path.exists(fp):
                    try:
                        return ImageFont.truetype(fp, size)
                    except:
                        pass
            raise RuntimeError("未找到任何中文字体，请安装 fonts-wqy-zenhei 或 Noto Sans CJK")

        BG = (245, 247, 251); CARD = (255, 255, 255); NAVY = (31, 58, 95); INK = (40, 48, 60)
        MUTE = (120, 130, 145); LINE = (225, 230, 238); GREEN = (46, 158, 91); RED = (214, 90, 90)
        ACCENT = (37, 128, 185); ZEBRA = (250, 251, 253)

        W = 900; PAD = 40
        HEADER_H = 120; KPI_H = 110; KPI_GAP = 28; SECTION_H = 38; ROW_H = 44; TABLE_GAP = 22
        FOOT_H = 42; BOTTOM = 30

        n_person = len(person_rate); n_top = len(top10); n_unc = len(comm_unclaimed_list)
        total_h = HEADER_H + PAD + KPI_H + KPI_GAP
        total_h += SECTION_H + (ROW_H + n_person * ROW_H + TABLE_GAP)
        total_h += SECTION_H + (ROW_H + n_top * ROW_H + TABLE_GAP)
        total_h += SECTION_H + (ROW_H + n_unc * ROW_H + TABLE_GAP)
        total_h += FOOT_H + BOTTOM

        img = Image.new("RGB", (W, total_h), BG)
        d = ImageDraw.Draw(img)
        y = 0

        def rr(x, yy, w, h, r, fill, outline=None, wd=1):
            d.rounded_rectangle([x, yy, x + w, yy + h], radius=r, fill=fill, outline=outline, width=wd)

        # 头部
        d.rectangle([0, 0, W, HEADER_H], fill=NAVY)
        d.text((PAD, 34), cfg["email"]["subject_prefix"], font=load_font(34), fill=(255, 255, 255))
        d.text((PAD, 78), f"{GRID_NAME}网格 · {DATE_STR}  ·  G列={g['filter_value']} 全量",
               font=load_font(18), fill=(200, 214, 230))
        y = HEADER_H + PAD

        # KPI 卡片
        kpis = [
            (f"{GRID_NAME}退单总数", f"{xi_total}", ACCENT),
            ("整体回捞成功率", f"{overall_rate}%", GREEN if overall_rate >= 50 else RED),
            ("未认领", f"{unclaimed_n}", RED),
            ("未认领小区", f"{len(comm_unclaimed_list)}", ACCENT),
        ]
        cw = (W - 2 * PAD - 3 * 16) // 4
        ch = KPI_H
        for i, (lab, val, clr) in enumerate(kpis):
            x = PAD + i * (cw + 16)
            rr(x, y, cw, ch, 14, CARD, outline=LINE)
            d.text((x + 14, y + 18), lab, font=load_font(17), fill=MUTE)
            d.text((x + 14, y + 48), val, font=load_font(40), fill=clr)
        y += ch + KPI_GAP

        def section(t):
            nonlocal y
            d.text((PAD, y), t, font=load_font(24), fill=NAVY)
            y += SECTION_H

        def table(headers, rd, col_w, row_h=ROW_H, color_fn=None, head_fill=NAVY, head_fg=(255, 255, 255)):
            nonlocal y
            x = PAD
            rr(x, y, sum(col_w), row_h, 8, head_fill)
            cx = x
            for h, w in zip(headers, col_w):
                d.text((cx + 10, y + (row_h - 18) // 2), h, font=load_font(17), fill=head_fg)
                cx += w
            y += row_h
            for ri, row in enumerate(rd):
                bg = CARD if ri % 2 == 0 else ZEBRA
                rr(x, y, sum(col_w), row_h, 0, bg)
                cx = x
                for ci, (val, w) in enumerate(zip(row, col_w)):
                    clr = color_fn(ri, ci, val, row) if color_fn else INK
                    d.text((cx + 10, y + (row_h - 18) // 2), str(val), font=load_font(16), fill=clr)
                    cx += w
                y += row_h
            y += TABLE_GAP

        section("🏆 回捞成功率排行（按人）")
        def rc(ri, ci, val, row):
            if ci == 3:
                try: v = int(str(val).replace("%", ""))
                except: return INK
                return GREEN if v >= 70 else (RED if v == 0 else INK)
            return INK
        table(["排名", "认领人", "回捞/总量", "成功率"],
              [[i + 1, n, f"{s}/{t}", f"{rt}%"] for i, (n, t, s, rt) in enumerate(person_rate)],
              [90, 260, 200, 150], color_fn=rc)

        section("📋 退单 TOP10 社区")
        table(["排名", "社区", "退单条数"],
              [[i + 1, c, n] for i, (c, n) in enumerate(top10)],
              [90, 480, 200])

        section("⚠️ 未认领清单（按小区，待认领）")
        def uc(ri, ci, val, row):
            if ci == 2:
                return GREEN if ("待" not in str(val)) else RED
            return INK

        def sug_for(c):
            fp = next((x for x in fill_plan if x["community"] == c), None)
            return (fp["suggest"] if fp and fp["suggest"] else "待人工认领")

        table(["小区", "未认领条数", "建议认领人"],
              [[c, n, sug_for(c)] for c, n in comm_unclaimed_list],
              [320, 140, 360], color_fn=uc)

        d.text((PAD, y), f"数据来源：金山文档 · 子表《{cfg['kdocs']['sheet_name']}》", font=load_font(14), fill=MUTE)
        y += 22
        d.text((PAD, y), f"自动补齐可填 {fillable} 条；仍空白 {len(still_unclaimed)} 条需人工认领。",
               font=load_font(14), fill=MUTE)
        y += 20

        img = img.crop((0, 0, W, y + BOTTOM))
        img_path = os.path.join(OUT_DIR, img_name)
        img.save(img_path, "PNG")

        print("=== 分析结果 ===")
        print(f"{GRID_NAME}退单总数: {xi_total}")
        print(f"有认领人且A有数据: {overall_t}  成功: {overall_s}  成功率: {overall_rate}%")
        print(f"未认领: {unclaimed_n} 条 / {len(comm_unclaimed_list)} 小区")
        print(f"可自动补齐: {fillable}  仍空白: {len(still_unclaimed)}")
        print(f"参与回捞人数: {len(person_rate)}")
        print("TOP5社区:", top10[:5] if top10 else [])
        print("文字:", txt_path)
        print("长图:", img_path)
        print("写回计划:", plan_path)

    except ImportError:
        print("⚠️ Pillow 未安装，跳过长图生成。文字通报已生成:", txt_path)
        print("安装 Pillow: pip install Pillow")


if __name__ == "__main__":
    main()
