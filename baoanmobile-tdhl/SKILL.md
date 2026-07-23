---
name: baoanmobile-tdhl
slug: baoanmobile-tdhl
displayName: 宝安退单回捞日报
description: 宝安退单回捞日报技能。从金山文档自动抽取网格退单数据、计算回捞成功率、自动补齐认领人、生成文字通报与长图、发送邮件。当用户需要设置退单回捞日报、部署到新网格、或调整通报配置时使用此技能。
agent_created: true
version: 2.1.0
category: 办公效率
platforms:
  - workbuddy
  - hermes
  - claude-code
  - cursor
  - openclaw
  - qclaw
---

## 安装

### 前置：安装 SkillHub CLI

如果尚未安装 SkillHub CLI，先按 [skillhub.cn/install/skillhub.md](https://skillhub.cn/install/skillhub.md) 安装（只装 CLI 即可）。

### 安装本技能

| 优先级 | 方式 | 适用场景 |
|--------|------|----------|
| P0 | `~/.skillhub/skills_store_cli.py install baoanmobile-tdhl` | 已安装 skillhub.cn Python CLI |
| P1 | `skillhub install baoanmobile-tdhl --dir ~/.skills/` | 已安装 npm @skill-hub/cli |
| P2 | 从 [skillhub.cn/skills/baoanmobile-tdhl](https://skillhub.cn/skills/baoanmobile-tdhl) 下载 zip 解压 | 离线 / CLI 不可用 |

Agent 按上述优先级依次尝试，P0 失败自动降级 P1，P1 失败降级 P2。不依赖单一安装通道。

## 交互规范 — AskUserQuestion（Agent 必须遵守）

在每个 Phase 需用户选择时，Agent 必须使用 `AskUserQuestion` 工具弹选项框，**禁止**让用户回复编号或提示词。

**每个问题必须包含**：
- 预设选项（2~4 个），选项 label 标明含义
- 一个 `[其他]` 选项（label="其他（自定义）"），配自由输入框，`multiSelect=false`
- 等待用户选择后再推进，不得自动代填或猜测

# 宝安退单回捞日报

从金山文档《宝安退单回捞清单跟进》自动抽取指定网格的退单数据，完成以下全链路操作：
**抽取(kdocs) → 分析(计算回捞率/未认领/TOP10) → 自动补齐认领人(写回在线表) → 生成通报(文字+浅色商务风长图) → 发送邮件**

## 核心原则

1. 零代码修改 — 所有网格差异集中在 `config.json`，切换网格只改此文件不改代码。
2. 展示而非描述 — 配置筛选项时，先读取在线表实际列名和值让用户看，不让用户背字段号或猜。
3. 渐进式引导 — Phase 0 自检 → Phase 1 配置 → Phase 2 试运行 → Phase 3 定时，不跳步。
4. 多平台适配 — Python 脚本是通用核心，邮件发送由各平台的 Agent 按自身能力完成。
5. 不可协商的约束 — A列必须是回捞状态、E列必须是负责人、G列(或指定列)必须是网格，违反则报错。

## Skill 文件结构（渐进式加载）

| 文件 | 用途 | 加载时机 |
|------|------|----------|
| `SKILL.md` (本文件) | 工作流地图 | 始终 |
| `config.json` | 所有可配置项（网格、文档、列映射、收件人） | Phase 1 配置/Phase 2 运行 |
| `scripts/check_deps.py` | 环境自检脚本 | Phase 0 |
| `scripts/daily_pipeline.py` | 通用一键管线 | Phase 2 运行 / 定时执行 |
| `scripts/extract_data.py` | 数据抽取（按网格筛选） | 管线自动调用 |
| `scripts/analyze_report.py` | 分析 + 通报 + 长图 + 写回计划 | 管线自动调用 |
| `scripts/writeback.py` | 认领人写回在线表 | 管线自动调用 |
| `references/setup_kdocs.md` | 金山文档 CLI 安装与授权指引 | 用户需要安装时加载 |
| `references/workbuddy-qqmail-guide.md` | WorkBuddy QQ 邮箱连接器配置指引 | 用户选择 QQ 邮箱时加载 |

---

## Phase 0: 环境自检

用户首次安装后，Agent 自动运行自检脚本：

```bash
python scripts/check_deps.py
```

### Agent 行为原则

**fail = Agent 必须自动修复**，不给用户抛命令行：
- Python、Kdocs CLI、Pillow 等工具依赖 → Agent 直接执行安装命令
- Kdocs 认证 → 引导用户运行 `kdocs-cli auth login`（唯一需人工操作的环节）

**warn = 不阻断**，记录并在后续步骤提示即可。

### 自检结果处理规则

| 检查项 | 状态 | Agent 动作 |
|--------|------|-----------|
| Python | fail | 自动安装 Python 3.10+ |
| config.json | fail | 进入 Phase 1 配置向导 |
| Kdocs CLI | fail | 加载 `references/setup_kdocs.md` 按指引安装（CDN 二进制，非 npm 包） |
| Kdocs 认证 | fail | 弹出提示：请运行 `kdocs-cli auth login` 完成授权 |
| Pillow | fail | 自动安装: `pip install Pillow` |

全部通过(fail_count=0) → 进入 Phase 1 或 Phase 2。

---

## Phase 1: 配置向导

首次运行（config.json 不存在或为空），Agent 按以下顺序引导用户配置。

**交互铁律**：每个步骤必须使用 AskUserQuestion，等待用户选择后再推进。

### 步骤 1.1: 网格选择（展示而非描述）

Agent 先尝试读取金山文档 G 列的所有可选网格值。由于 AskUserQuestion 最多 4 个选项，Agent 按以下规则处理：
- 网格数 ≤ 3：全部列为选项 + [其他（自定义）]
- 网格数 ≥ 4：取退单数 TOP3 网格列为选项 + [其他（自定义）]，用户选"其他"后自由输入

如果 Agent 无法读取在线表，改为直接 AskUserQuestion 询问网格名称（选项给 2-3 个常见网格名 + [其他]）。

### 步骤 1.2: 数据源确认

Agent 先询问提供方式。用 AskUserQuestion 弹出：
1. 已在此文件内 → 自动校验并确认
2. 提供金山文档链接 → 等待用户粘贴
3. 其他（自定义）

用户选择后**必须等待用户粘贴实际内容**，不贴就卡在此步骤。

用户粘贴链接后，Agent 解析文档，**自动识别并推荐**最匹配的子表：

**子表识别规则**（按优先级）：
1. 子表名含"回捞"+"反馈" → 最优先
2. 子表名含"退单" → 次优先
3. 列结构匹配：A列="是否回捞成功"、G列="网格"、E列="负责人" → 确认命中

Agent 展示推荐结果，**只列匹配的子表**（通常 1-2 个），不列出不相关的：

> 识别到《需网格反馈回捞情况》(sheetId=71)——
> 列头: A=是否回捞成功, E=负责人, G=网格, J=派单日期, K=装维站, L=小区
> 
> 这就是退单回捞数据源，确认吗？(是/否，选其他子表)

**列结构校验**：
- 匹配成功 → 直接确认，无需用户调整
- 匹配失败 → 提示"列结构与标准模板不一致，请联系分公司更新模板"，**不允许用户自行调整列映射**

### 步骤 1.3: 收件人配置

Agent 用 AskUserQuestion 引导用户配置，分两轮：

**第一轮**：AskUserQuestion 问主送对象角色（单选）：
- 网格退单接口人 / 营销总监 / 店长 / 其他（自定义）

**第二轮**：用户选完角色后，Agent 用 AskUserQuestion 问邮箱地址：
- 如果角色已知（如接口人），选项给"输入邮箱"提示 + [其他]
- 用户通过 [其他] 自由输入框填写邮箱

抄送同理：先问是否需要抄送（是/否），选"是"再重复上述流程收集抄送邮箱。

**校验规则**：
- 主送至少 1 个邮箱，未填则阻止进入 Phase 2
- 抄送可空
- 邮箱格式校验（至少含 @ 和 .）

### 步骤 1.4: 邮件发送方式

Agent 用 AskUserQuestion 弹出选项：
1. QQ 邮箱（推荐，扫码授权，免配置）
2. 移动 OA 邮箱（需企业邮箱配置）
3. 其他邮箱
4. 手动发送（只生成文件，不代发）

如果用户选 QQ 邮箱，加载 `references/workbuddy-qqmail-guide.md` 引导用户扫码授权。

Agent 根据用户选择写入 `config.json`：
- `email.transport` = `"native"`（WorkBuddy 连接器发送）
- `email.from.email` 记录发件地址

### 步骤 1.5: 写入并校验

Agent 写入 `config.json`，用 AskUserQuestion 展示确认摘要并询问：
- 选项 1: 确认无误，进入试运行
- 选项 2: 修改配置（返回步骤 1.1）

**进入 Phase 2 的前置校验**：
- `email.primary` 非空（至少 1 个收件人）
- `kdocs.file_id` 非空
- `grid.name` 非空
- 以上任一为空 → 拒绝进入 Phase 2，返回 Phase 1 补填

---

## Phase 2: 试运行

**前置检查**：Agent 必须先确认 config.json 中 `email.primary` 非空，否则退回 Phase 1。

配置完成后，Agent 执行一次试运行，验证全链路是否通畅：

```bash
python scripts/daily_pipeline.py
```

Agent 读取管线输出的 JSON，提取：

- `result.ok` — 是否成功
- `result.steps` — 各步骤日志
- `result.email_subject`, `result.email_body` — 邮件信息
- `result.recipients` — 收件人列表
- `result.text_path`, `result.image_path` — 输出文件路径

### 试运行结果处理

**成功(result.ok=true):**
- 展示统计摘要：退单总数、回捞成功率、未认领数、写回条数
- 展示输出文件路径
- 进入 Phase 3 或完成

**失败(result.ok=false):**
- 按步骤定位失败环节
- 每次重试最多 2 次
- 明确告知用户失败原因和修复建议

### 邮件发送

管线生成输出文件后，Agent 使用 WorkBuddy 的已连接邮箱发送：

- 读取 `result.email_body` 作为正文，`result.image_path` 作为附件，`result.email_subject` 作为标题
- 通过 WorkBuddy 邮箱连接器（QQ 邮箱 / 网易邮箱 等）的两阶段确认流程发送
- 如果用户选择「手动发送」，则只告知文件路径，不代发

参考（Agent 执行，不展示给用户）：
```
使用已连接的 WorkBuddy 邮箱连接器发送邮件到 recipients，两阶段确认流程。
```

---

## Phase 3: 定时设置（可选）

试运行成功后，Agent 用 AskUserQuestion 询问是否设置每日自动运行。选项（≤4）：
1. 每天早上 9:20
2. 每天早上 8:30
3. 自定义时间（用户输入）
4. 暂不设定时

### WorkBuddy 用户

Agent 使用 `automation_update` 创建定时任务：

- **prompt**: 执行管线的完整指令（参考下方模板）
- **scheduleType**: recurring
- **rrule**: 根据用户选择生成 RFC 5545 规则
- **cwds**: 技能根目录路径

Automation prompt 模板：
```
你是{网格名}退单回捞日报的定时执行器。每天自动运行：

1. 执行 python scripts/daily_pipeline.py
2. 读取输出 JSON，检查 ok 字段
3. 如果成功：使用 WorkBuddy 邮箱连接器发送邮件，汇报统计摘要
4. 如果失败：汇报失败环节，不重试超过 2 次
```

### 非 WorkBuddy 用户

告知用户在各自平台设置定时任务：
- Hermes: 设置定时触发器
- Kimi Work: 使用计划任务功能
- 系统级: Windows 任务计划 / Linux cron

---

## 支持文件加载指引

### references/setup_kdocs.md
当 Phase 0 检测到 Kdocs CLI 未安装时加载。包含：
- 完整安装步骤（Windows/macOS）
- 授权流程（kdocs-cli auth login）
- 常见问题排查

### references/workbuddy-qqmail-guide.md
当用户选择 QQ 邮箱发送时加载。包含 WorkBuddy QQ 邮箱连接器的扫码授权完整流程。

---

## 错误处理总则

| 场景 | 处理 |
|------|------|
| kdocs 读取失败 | 检查网络、file_id、sheet_id，重试最多 2 次 |
| Python 脚本报错 | 展示错误信息，不重试超过 2 次 |
| 输出文件缺失 | 检查磁盘空间和文件权限 |
| 写回失败 | 区分 CLI 错误 vs API 错误，CLI 错误可重试 |
| 字体未找到 (Linux) | 提示安装: `sudo apt install fonts-wqy-zenhei` 或 `fonts-noto-cjk` |

---

## 多网格部署

同一份 skill 代码，切换网格只需修改 `config.json` 中以下字段：

```json
{
  "grid": { "name": "沙井", "filter_value": "沙井" },
  "email": { "from": {"name":"","email":""}, "primary": [...], "cc": [...] }
}
```

Agent 可以帮用户从现有 config.json 快速生成新网格的配置，保留 kdocs 连接信息不变。

---

## 升级指南

从西乡老版本迁移到通用版：
1. 备份老脚本目录
2. 复制通用版到新位置
3. 将西乡的配置填入 config.json
4. 运行 `python scripts/check_deps.py` 自检
5. 运行 `python scripts/daily_pipeline.py` 试跑
6. 确认输出与老版本一致后，将 automation 指向新目录
