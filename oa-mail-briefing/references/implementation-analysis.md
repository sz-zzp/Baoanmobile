# Implementation Analysis

> Deep-dive analysis of email-daily-summary v3.0.7 + GitHub benchmarks + AskUserQuestion pattern research. Generated 2026-07-18 as the design document for email-daily-summary-pro v1.0.0.

## Source skill analysis

### v3.0.7 positioning

Production-grade, cron-driven OA email daily briefing system. Evolved Jun 2026 → v3.0.7 (68 production pitfalls). Core capability: IMAP scan → xlsx attachment decrypt+parse → Feishu IM segmented delivery. Originally built for a specific industry vertical; v1.2.0+ generalizes the framework for any OA email user.

**Note**: v3.0.7 is NOT a WorkBuddy skill. It's a Hermes CLI skill (`~/.hermes/skills/`) using himalaya + Python venv + cron.

### Tech stack

| Layer | Tech | Purpose |
|---|---|---|
| Email access | himalaya CLI v1.2.0 | IMAP envelope scan / message read / attachment download |
| Attachment parsing | Python venv + openpyxl / xlrd==1.2.0 / msoffcrypto-tool / cryptography<44 | Parse xlsx / xls / OLE2 encrypted |
| Knowledge base | Obsidian vault | Notes + raw emails + index.md + log.md |
| Delivery | send_im_safe.py + im_style_check.py | Feishu IM segmented delivery (≤195 chars/segment) |
| Scheduling | cron (morning 08:00 / evening 18:00 / kb-ingest 12:05) | Timed triggers |

### Three core workflows

**A. Daily brief (morning/evening)**: pre-flight 5-check → scan 3 pages → keyword filter → read full body → xlsx decrypt+parse → 4-segment classify → write seg files → wc -m self-check → im_style_check → send_im_safe --check-only loop delivery.

**B. KB ingest (noon)**: 9-step pipeline — scan → dedupe → filter → read → classify → save raw → create/update note → update index.md → append dedupe.

**C. First-run diagnostic**: 5-check + auto-repair (extract auth code from Foxmail DB → write config.toml).

### Design philosophy (4 rules)

1. Never fabricate data — annotate "加密无法解密" if decryption fails
2. Data派宁可低估 — use `data_only=True` for actual formula values
3. cron mode = emoji is the enemy of security and delivery — avoid Variation Selector emoji
4. Every segment must self-check — wc -m + im_style_check + send_im_safe --check-only three-layer defense

### Knowledge sedimentation

| Mechanism | Location | Purpose |
|---|---|---|
| Pitfall library | SKILL.md main + per-date references | P1-P68 production gold standards |
| Password table | SKILL.md mid-section | 10+ encrypted attachment password patterns |
| Session reference | `references/YYYY-MM-DD-<session-type>.md` | Per-date production cases |
| KPI snapshot | SKILL.md mid-section | Regional KPI real-time snapshot |
| 3-segment pattern family | SKILL.md table | cron trigger scenario matrix |

## GitHub benchmark matrix

| Project | Stars | Core mechanism | Learning points |
|---|---|---|---|
| Thysrael/Horizon | 3.9k | Multi-source news radar, dedup+score+multi-channel | Pluggable models (Claude/GPT/Gemini/DeepSeek/Ollama), JSON config for sources, multi-output (SMTP/Feishu/DingTalk/Slack/Discord/webhook/MCP) |
| openclaw/skills/email-daily-summary | - | browser-use CLI for email login | Browser automation route (Gmail/Outlook/QQ Mail), no IMAP needed |
| OpenClaw email digest workflow | - | Scan+priority sort+per-email summary+push | Priority logic (sender importance + urgency + content) |
| gyChen-3725/github-trending-email | - | GitHub Actions + SMTP + AI summary (Qwen) | Full GitHub Actions deployment template, HTML email template, error retry |
| Mao2973464622/lumapost | - | crontab + 8-section email + JSON data format | 4 daily time slots (06:00/12:00/16:00/24:00), section-based data structure |

### v3.0.7 vs benchmarks

| Dimension | v3.0.7 | Horizon | OpenClaw | lumapost |
|---|---|---|---|---|
| Email access | IMAP (himalaya) | Multi-source (no email) | browser-use / Maton OAuth | Active news scraping |
| Pluggable models | ❌ Fixed Claude | ✅ 7+ models | ❌ | ✅ AI summary module |
| Output channels | Feishu IM | SMTP/Feishu/DingTalk/Slack/Discord/webhook/MCP | - | SMTP |
| Scheduling | cron | GitHub Actions / Docker / local | - | crontab |
| Encrypted attachment | ✅ OLE2 + password table | ❌ | ❌ | ❌ |
| Business knowledge | ✅ 68 pitfall + password table + KPI snapshot | ❌ | ❌ | ❌ |
| Segmented delivery | ✅ ≤195 chars + im_style_check | ❌ | ❌ | ❌ |
| Interactive clarification | ❌ (cron-only) | ❌ | ❌ | ❌ |

### Key conclusions

1. v3.0.7's business depth is unique — 68 pitfall + password table + KPI snapshot is a moat no GitHub project has
2. Pluggable models is industry standard — Horizon supports 7+, new skill should support model switching
3. Multi-output channels is the trend — don't lock to Feishu only, reserve SMTP / WeCom / DingTalk at minimum
4. Encrypted attachment handling is v3.0.7's exclusive advantage — preserve it
5. No benchmark has interactive clarification — this is where tdhl's AskMeQuestion pattern differentiates the new skill

## AskUserQuestion pattern research

### Claude Code native AskUserQuestion

- Independent tool, model can call anytime, frontend shows modal, pauses agent loop until user answers
- Structure: 1-5 questions / 2-4 options each + Other / each option has label + description
- Best practice: declare `allowed-tools: AskUserQuestion, ...` in frontmatter, body explicitly requires "Use AskUserQuestion to ask: ..."

### sanchomuzax/AskUserQuestion-tool-for-Codex

- Instruction-only skill, detects ambiguity → asks 1-5 multiple-choice → pauses → emits normalized `user_answers` JSON → continues with answers
- Trigger words: "ask user questions" / "clarify first" / "ask back" / "double-check preferences" / "interview me"
- Key design: minimal targeted questions + validate response + structured JSON output for branching

### spec skill + AskUserQuestion combination (zenn.dev)

- SKILL.md declares AskUserQuestion as mandatory step
- Transform "implement first → fix if wrong" into "clarify first → build right"

### Four trigger points

| Trigger | Purpose | Example |
|---|---|---|
| Entry clarification | Confirm key params at task arrival | Email account? Time range? Output channel? |
| Branch decision | Multi-choice fork in flow | xlsx decrypt fails: skip / try more / block |
| Exit confirmation | User confirms before delivery | Long report segmented: deliver / edit / re-sort |

### Design recommendation for new skill

cron mode can't interact (v3.0.7 hard constraint), so AskUserQuestion is mainly for **manual trigger mode**:

1. First-time config: email account / IMAP host / output channel / enable xlsx parsing?
2. Manual run: time range / email classification / KB ingest? / long or short report?
3. Ambiguity: xlsx decrypt fails → continue trying / skip / block?
4. Pre-delivery: long report segmented → deliver / edit / re-sort?

## Design decisions for v1.0.0

Based on user clarifications:

1. **Target platform**: WorkBuddy Skillhub team edition (project-level `.workbuddy/skills/`)
2. **Input source**: himalaya + IMAP (per user "主要走协议"), with notes on agent-mail connector as alternative
3. **Retention scope**: Generic framework + 15 curated pitfalls (strip telecom-specific content, keep universal patterns)
4. **tdhl integration**: Deferred to v1.1 — user needs to `skillhub login` first to install baoanmobile-tdhl v2.1.0 locally

## Attribution

- Original v3.0.7: email-daily-summary v3.0.7 (Hermes CLI skill)
- GitHub benchmarks: Thysrael/Horizon (3.9k★), openclaw/skills, Mao2973464622/lumapost, gyChen-3725/github-trending-email
- AskUserQuestion patterns: sanchomuzax/AskUserQuestion-tool-for-Codex, JLugagne/claude-skills, WorkBuddy native AskUserQuestion tool
- This skill: `agent_created: true`, distributable via WorkBuddy Skillhub team edition
