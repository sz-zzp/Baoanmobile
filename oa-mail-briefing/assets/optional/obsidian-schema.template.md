---
# Obsidian note frontmatter schema template
# Use this template when creating new notes in the KB-ingest workflow.
# See references/kb-ingest-workflow.md for the full 9-step pipeline.

title: <note-title>           # Required. Brief title (≤30 chars preferred)
type: <note-type>             # Required. One of: 制度 / 通报 / 评价 / 流程 / 系统 / 数据 / 框架
tags: [<tag1>, <tag2>]        # Required. From category list below.
created: YYYY-MM-DD           # Required. Note creation date.
updated: YYYY-MM-DD           # Required. Last update date (sync on every update).
sources:                      # Required. List of source email IDs.
  - <email-id-1>
  - <email-id-2>
confidence: <level>           # Required. One of: high / medium / low
related:                      # Optional. Wikilinks to related notes.
  - "[[other-note]]"
  - "[[another-note]]"
---

# <note-title>

> **TL;DR**: <1-2 sentence core conclusion>

## Background

<Why this note exists, what triggered its creation. Link back to source emails.>

^[raw/emails/YYYY-MM-DD_<sender>_<subject>.md]

## Core Content

### <Section 1: Key mechanism / rule / data>

<Detailed description. Each fact should cite its source.>

### <Section 2: Impact and operations>

<What changes because of this. What needs to be done. By whom. By when.>

## Data (if applicable)

| Metric | Value | Period | Source |
|---|---|---|---|
| <metric-1> | <value> | <period> | <email-id> |
| <metric-2> | <value> | <period> | <email-id> |

## History

<For recurring notices (channel share, penalty publication, audit weekly reports).
Append new entries here, newest first.>

- **YYYY-MM-DD**: <one-line summary of new data/update> ^[raw/emails/...]
- **YYYY-MM-DD**: <one-line summary> ^[raw/emails/...]

## Related Mechanisms

<For "merge" updates where a new mechanism is added to an existing note.
Each mechanism gets its own subsection.>

### <Mechanism name>

<Description of the new mechanism, when it was added, by which email.>

## References

- [[related-note-1]]
- [[related-note-2]]
- External: <URL if applicable>

---

## Type categories

| Type | Use for |
|---|---|
| 制度 | Formal policies, regulations, management methods |
| 通报 | Recurring notices (channel share, penalty publication, audit reports) |
| 评价 | Monthly/quarterly evaluation results |
| 流程 | Operational procedures, workflows |
| 系统 | System usage guides, interface documentation |
| 数据 | KPI snapshots, data tables |
| 框架 | Strategic frameworks, work deployment schemes |

## Tag categories (choose 2-5 per note)

> 默认面向电信/通信行业 OA 场景。其他行业在 `config.json` 的 `filter.business_keywords` 段按业务实际增减。

考核 / 营销 / 渠道 / 产品 / 酬金 / 流程 / 系统 / 合规 / 商机 / 欠费 / 管理办法 / 规范 / 制度 / 实名制 / 反诈 / 稽核 / 通报 / 楼园 / 宽带 / 网格 / 异常 / 扣罚 / 评价 / 评优 / 重点 / 攻坚 / 商客 / DICT / 政企 / 投诉 / 工单 / 终端 / 5G / 千兆 / 加密 / 解密 / xlsx

## Confidence levels

| Level | Criteria |
|---|---|
| high | Direct quote from source email, single mechanism, no interpretation needed |
| medium | Cross-mechanism merge, or interpretation required to combine sources |
| low | Indirect inference, partial data, or pending confirmation |

## Body rules

1. Core conclusion first (1-2 sentences)
2. Background + content + impact + data (if any)
3. ≥2 wikilinks `[[]]` per note
4. Multi-source: cite at paragraph end `^[raw/emails/xxx.md]`
5. When updating existing note, sync the one-line summary in index.md
