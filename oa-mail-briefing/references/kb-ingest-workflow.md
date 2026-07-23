# KB Ingestion Workflow (9-step pipeline) — 可选扩展模块

> **可选扩展**：本模块默认关闭（`config.json` 中 `kb_ingest.enabled=false`）。不启用时 skill 主流程完全可用。启用时额外把邮件知识沉淀到 Obsidian vault。
>
> Use when the task is "extract knowledge and write to Obsidian" (not "write daily brief"). Distilled from v3.0.7 `references/email-knowledge-extraction-workflow.md`.

## Key difference from daily brief

| Dimension | Daily brief | KB ingest |
|---|---|---|
| Output | IM message | Obsidian note (.md + frontmatter) |
| Depth | Subject + 2-3 sentence summary | Full mechanism / rule / history extraction |
| Dedup | Short-term memory | Persistent `kb_processed_ids.txt` |
| Classification | Urgent / notice / info / leadership | New note / append to existing / skip |
| Attachment handling | Must download + parse (regional data) | **Body first** — skip attachment if body has full data |
| File writes | Single daily report | Multiple structured notes + raw emails + index.md + log.md |

## 9-step pipeline

### Step 1: Scan

Same as daily brief Step 2. Use `himalaya envelope list --page-size 50` × 3 pages or `agent-mail ListMessages`.

### Step 2: Dedupe

```python
import os
DEDUP_FILE = os.path.expanduser('~/.workbuddy/kb_processed_ids.txt')

def load_processed() -> set:
    if not os.path.exists(DEDUP_FILE):
        return set()
    with open(DEDUP_FILE) as f:
        return set(line.strip() for line in f if line.strip())

def append_processed(ids: list[str]):
    # CRITICAL: use 'a' (append), never 'w' (overwrite)
    with open(DEDUP_FILE, 'a') as f:
        for id in ids:
            f.write(f'{id}\n')
```

> **P17**: All processed IDs (including skipped) must be appended. Otherwise they'll show as NEW next scan and form orphan entries.

### Step 3: Keyword filter

> 关键词列表默认面向电信/通信行业 OA 场景，按业务实际在 `config.json` 的 `filter` 段增减。

**Business keywords** (hit = candidate)：
考核 / 营销 / 渠道 / 产品 / 酬金 / 流程 / 系统 / 合规 / 商机 / 欠费 / 管理办法 / 规范 / 制度 / 实名制 / 反诈 / 稽核 / 通报 / 楼园 / 宽带 / 网格 / 异常 / 扣罚 / 评价 / 评优 / 重点 / 攻坚

**Non-business keywords** (hit = skip)：
福利 / 生日 / 工会 / 餐厅 / 实物兑换 / 端午节 / 体检 / 慰问 / 团建

**Single-point emails to skip** (have attachments but not knowledge):
- Single-point operation templates (工号 / 工单 / 审批表)
- Same-grid / same-community single-point activation reports
- Project-level (small-loop / home-broadband migration) single-point approvals
- Site / facility one-off renovation requests

**Judgment**: subject contains "模板/模版/提单/报备/审批表/整改/需求表" + CC list ≤ 5 grids → skip.

**Counter-example**: Multi-branch-CC emails (e.g. DICT partner recruitment) = company-wide → ingest. Single-grid feedback with cross-branch comparison data = regional-level → ingest.

### Step 4: Read full body

```bash
himalaya message read <ID>   # one ID per call
```

### Step 5: Classify

| Category | Trigger | Action |
|---|---|---|
| **New note** | New policy / process / scheme / theme (no existing note to attach to) | Create new .md in corresponding category dir |
| **Append to existing** | Recurring notices (channel share, penalty publication, audit weekly) / monthly eval results | Append to existing note's "历史记录" section + add related mechanism if applicable |
| **Skip** | Individual cases, insufficient info, pure notice, learning/party-building/corporate culture | Don't ingest, but still append ID to dedupe table |

### Step 6: Save raw email

**Location**: `<vault>/raw/emails/`

**Naming convention** (prefer the later):
- `unknown_<sender>_<email>_<subject>.md` (legacy auto-ingest)
- `YYYY-MM-DD_<sender>_<subject-summary>.md` (manual, preferred)

Subject summary ≤ 30 chars, strip `Fw:` / `Re:` prefixes.

**Frontmatter template**:
```yaml
---
title: 邮件主题
date: YYYY-MM-DD
from: 发件人 <email>
cc: [your-email, ...]  # only if you're in CC
to: [main recipients, ...]
source_email_id: <ID>
original_sender: <first sender in thread, if forwarded>
tags: [business-category]
---
```

Body 4 sections: summary → key mechanism/data → attachment → impact & action (link to vault notes).

### Step 7: Create/update Obsidian note

**New note**: follow `assets/obsidian-schema.template.md` frontmatter spec (type required, tags from category list, sources link back to raw/, confidence rating).

**Update existing**:
- Update `updated` field to today
- If adding independent mechanism (e.g. "indicator penalty" as second layer of "anti-fraud penalty"), add `## 关联机制：` section, don't cram into existing section
- Add 1 tag for the new mechanism
- Append new email ID to `sources` array

**Body rules**:
- Core conclusion first (1-2 sentences)
- Background + content + impact + data (if any)
- ≥2 wikilinks `[[]]` per note
- Multi-source: cite at paragraph end `^[raw/emails/xxx.md]`

> **Confidence handling**: Cross-mechanism "merge" updates (e.g. merging "indicator penalty" into "anti-fraud penalty" note) → downgrade confidence from high to medium, because the merge is interpretive.

### Step 8: Update index.md (single root)

> **P40**: `index.md` is a **single-root index** at vault root, NOT per-directory `INDEX.md`. Don't confuse the two.

**A. New note** — add a line under corresponding directory:
```
- [[dir/note-name]] `type` — one-sentence summary
```
Pinyin-sorted within group. If unsure of position, append to end (user can sort later).

**B. Update existing note** — MUST sync the one-line summary in index.md to reflect new mechanism/section.

> Skipping index.md sync causes index/body drift — future agent searches will miss the new mechanism.

### Step 9: Append ID to dedupe table

```bash
cat >> ~/.workbuddy/kb_processed_ids.txt << 'EOF'
50022307
50022306
50022304
EOF
```

**All** processed IDs (including skipped) must be appended. Use `>>`, never `>`.

Verify: `wc -l ~/.workbuddy/kb_processed_ids.txt` should equal previous count + new IDs.

## log.md update

Vault root `log.md`, reverse-chronological, format `## [YYYY-MM-DD] ingest | topic`.

```markdown
## [YYYY-MM-DD] ingest | 早晚间增量扫描（N封新邮件，X新建+Y更新+Z跳过）

- **新建笔记（X篇）：**
  - `path/note.md`: one-sentence description (source: email ID)
- **更新笔记（Y篇，添加...等历史记录）：**
  - path/note (section/mechanism name)
- **跳过（Z封）：** skip reason classification (e.g. "审批 N 封", "福利通知 N 封")
- **扫描范围：** N pages × M emails, date range, N new emails
- **关键观察：** most notable findings this batch
```

## Key pitfalls

1. `--output json` returns single-line JSON (not JSONL)
2. `himalaya message read` batch calls timeout — one ID per call
3. `himalaya attachment download` may misattribute files in batch mode
4. `index.md` is single-root (not per-directory)
5. Multi-subagent concurrent index.md editing has race conditions — current cron is single-agent serial; if changed to multi-worker, add file lock
6. Dedupe append uses `>>`, not `>`
7. Skipped emails also append ID
8. Updating existing note → must sync index.md one-line summary

## KB-ingest "no attachment download" principle

Daily brief: regional Excel must be downloaded + parsed.
KB ingest: **body first, attachment secondary**.

- If email body contains full data table → skip attachment download + decryption
- Exception: body says "详见附件" or body table is obviously truncated → download attachment

This opposes the daily brief's "must download" principle. The KB is interested in mechanisms/rules, not specific numbers.

---

## 具体案例演示（从邮件到笔记的完整转换）

> 以下为**虚构示例**，人名、邮箱、数据均为示意，仅演示流程。

### 输入：一封加盟厅考核邮件

```
From: 张三 <zhangsan@example.com>
Subject: 【加盟厅月度考核】6月加盟厅考核情况V6公示
Date: 2026-07-17 14:47
附件: 2026年6月加盟厅考核-V6.xlsx
```

### 9 步处理

| 步 | 动作 | 本案例具体操作 |
|---|---|---|
| 1 | 扫描 | himalaya envelope list 扫到这封 |
| 2 | 去重 | ID 不在 kb_processed_ids.txt → 新邮件 |
| 3 | 过滤 | 主题含"考核" → 业务候选 |
| 4 | 读全文 | himalaya message read <ID> |
| 5 | 分类 | **追加历史**（已有"加盟厅月度考核"笔记，追加 6 月数据） |
| 6 | 保存原始 | 写 `raw/emails/2026-07-17_张三_加盟厅考核V6.md` |
| 7 | 更新笔记 | 在已有笔记的"历史记录"段追加 6 月条目 |
| 8 | 更新 index | index.md 的摘要行无需改（机制没变） |
| 9 | 追加 ID | `echo <ID> >> kb_processed_ids.txt` |

### 入库后笔记长什么样

`vault/制度/加盟厅月度考核.md`：

```markdown
---
title: 加盟厅月度考核
type: 制度
tags: [考核, 加盟厅, 渠道]
created: 2026-06-15
updated: 2026-07-17
sources:
  - <ID_5月>  # 5月考核
  - <ID_6月>  # 6月考核 V6
confidence: high
related: "[[渠道份额通报]]"
---

# 加盟厅月度考核

> **TL;DR**: 每月公示加盟厅考核结果，含综合得分和系数。系数 1.0 = 无扣减。

## 核心内容

考核维度：业务发展 + 服务质量 + 合规经营。综合得分 = 各维度加权。最终系数决定酬金倍数。

## 历史记录

- **2026-05-20**: 5月考核 V4 公示，N 家加盟厅系数 1.0 ^[raw/emails/2026-05-20_张三_加盟厅考核V4.md]
- **2026-07-17**: 6月考核 V6 公示（V4→V5→V6 三轮迭代，以 V6 为准），N 家加盟厅系数 1.0 ^[raw/emails/2026-07-17_张三_加盟厅考核V6.md]

## 关联机制

### 版本迭代规则
同日同主题 V(N)→V(N+1) 多轮迭代时，以最后版本为准。旧版入 dedupe 但不写入笔记。

## References
- [[渠道份额通报]]
- [[酬金管理办法]]
```

### 关键点

1. **不存具体分数**：笔记存的是"机制"（考核维度 + 系数规则 + 版本迭代规则），不是每家厅的具体得分。具体得分在 raw 邮件里。
2. **追加历史**：每月新考核结果追加到"历史记录"段，不新建笔记。
3. **wikilinks**：`[[渠道份额通报]]` 和 `[[酬金管理办法]]` 是出链，让笔记之间互联。
4. **source 引用**：`^[raw/emails/...]` 标注每条记录的来源邮件。
5. **confidence = high**：直接引用邮件原文，无解释性判断。

### 反面案例（不该入库的邮件）

- ❌ "XX 小区扩容申请" → 单点操作，不入库
- ❌ "端午节放假通知" → 非业务，不入库
- ❌ "XX 员工转岗申请" → 个案，不入库
- ✅ "加盟厅考核办法 V3 修订" → 新制度，新建笔记
- ✅ "渠道份额月度通报" → 定期通报，追加历史
