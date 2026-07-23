# tdhl AskUserQuestion 交互模式（v1.1.0 融合）

> 完整记录 `baoanmobile-tdhl` v2.1.0 的 AskMeQuestion 交互模式精华。这是 v1.1.0 替代 GitHub 对标猜测的"真实生产模式"。

## 来源

- skill 名：`baoanmobile-tdhl`（宝安退单回捞日报）
- 版本：v2.1.0
- 用途：从金山文档抽取网格退单数据 → 计算回捞率 → 自动补齐认领人 → 生成通报 + 长图 → 发邮件
- 文件结构：SKILL.md + config.json + 5 个 Python 脚本 + 2 个 references

## AskUserQuestion 铁律（Agent 必须遵守）

在每个 Phase 需用户选择时，Agent **必须**使用 `AskUserQuestion` 工具弹选项框，**禁止**让用户回复编号或提示词。

### 每个问题必须包含

1. **预设选项 2~4 个**，选项 label 标明含义
2. **一个 `[其他]` 选项**（label="其他（自定义）"），配自由输入框，`multiSelect=false`
3. **等待用户选择后再推进**，不得自动代填或猜测

### 选项超 4 个时的处理规则

- 网格数 ≤ 3：全部列为选项 + [其他（自定义）]
- 网格数 ≥ 4：取**退单数 TOP3** 网格列为选项 + [其他（自定义）]
- 用户选"其他"后自由输入

## 5 个核心原则

1. **零代码修改** — 所有网格差异集中在 `config.json`，切换网格只改此文件不改代码
2. **展示而非描述** — 配置筛选项时，先读取在线表实际列名和值让用户看，不让用户背字段号或猜
3. **渐进式引导** — Phase 0 自检 → Phase 1 配置 → Phase 2 试运行 → Phase 3 定时，不跳步
4. **多平台适配** — Python 脚本是通用核心，邮件发送由各平台 Agent 按自身能力完成
5. **不可协商的约束** — A列必须是回捞状态、E列必须是负责人、G列必须是网格，违反则报错

## 4 Phase 渐进式引导

### Phase 0: 环境自检

```bash
python scripts/check_deps.py
```

输出 JSON 给 Agent 读取。Agent 根据 `fail_count` 决定下一步：

| 检查项 | fail 时 Agent 动作 |
|---|---|
| Python | 自动安装 Python 3.10+（不抛命令给用户）|
| config.json | 进入 Phase 1 配置向导 |
| Kdocs CLI | 加载 `references/setup_kdocs.md` 按指引安装 |
| Kdocs 认证 | 弹提示让用户运行 `kdocs-cli auth login`（唯一需人工） |
| Pillow | 自动安装: `pip install Pillow` |

**fail = Agent 必须自动修复**，不给用户抛命令行。
**warn = 不阻断**，记录并在后续步骤提示即可。

### Phase 1: 配置向导（5 步，每步必用 AskUserQuestion）

#### 步骤 1.1: 网格选择（展示而非描述）

Agent 先尝试读取金山文档 G 列的所有可选网格值。由于 AskUserQuestion 最多 4 个选项：
- 网格数 ≤ 3：全部列为选项 + [其他（自定义）]
- 网格数 ≥ 4：取退单数 TOP3 网格列为选项 + [其他（自定义）]

如果 Agent 无法读取在线表 → 直接 AskUserQuestion 询问网格名称（选项给 2-3 个常见网格名 + [其他]）。

#### 步骤 1.2: 数据源确认

AskUserQuestion 弹出 3 选项 + 其他：
1. 已在此文件内 → 自动校验并确认
2. 提供金山文档链接 → 等待用户粘贴
3. 其他（自定义）

用户选 2 后**必须等待用户粘贴实际内容**，不贴就卡在此步骤。

**子表识别规则**（按优先级）：
1. 子表名含"回捞"+"反馈" → 最优先
2. 子表名含"退单" → 次优先
3. 列结构匹配：A列="是否回捞成功"、G列="网格"、E列="负责人" → 确认命中

Agent 展示推荐结果，**只列匹配的子表**（通常 1-2 个），不列出不相关的。

**列结构校验**：
- 匹配成功 → 直接确认，无需用户调整
- 匹配失败 → 提示"列结构与标准模板不一致，请联系分公司更新模板"，**不允许用户自行调整列映射**

#### 步骤 1.3: 收件人配置（分两轮）

**第一轮**：AskUserQuestion 问主送对象角色（单选）：
- 网格退单接口人 / 营销总监 / 店长 / 其他（自定义）

**第二轮**：用户选完角色后，AskUserQuestion 问邮箱地址：
- 如果角色已知（如接口人），选项给"输入邮箱"提示 + [其他]
- 用户通过 [其他] 自由输入框填写邮箱

抄送同理：先问是否需要抄送（是/否），选"是"再重复上述流程收集抄送邮箱。

**校验规则**：
- 主送至少 1 个邮箱，未填则阻止进入 Phase 2
- 抄送可空
- 邮箱格式校验（至少含 @ 和 .）

#### 步骤 1.4: 邮件发送方式

AskUserQuestion 弹出 4 选项：
1. QQ 邮箱（推荐，扫码授权，免配置）
2. 移动 OA 邮箱（需企业邮箱配置）
3. 其他邮箱
4. 手动发送（只生成文件，不代发）

选 QQ 邮箱 → 加载 `references/workbuddy-qqmail-guide.md` 引导扫码授权。

Agent 根据用户选择写入 `config.json`：
- `email.transport` = `"native"`（WorkBuddy 连接器发送）
- `email.from.email` 记录发件地址

#### 步骤 1.5: 写入并校验

Agent 写入 `config.json`，用 AskUserQuestion 展示确认摘要并询问：
- 选项 1: 确认无误，进入试运行
- 选项 2: 修改配置（返回步骤 1.1）

**进入 Phase 2 前置校验**：
- `email.primary` 非空（至少 1 个收件人）
- `kdocs.file_id` 非空
- `grid.name` 非空
- 以上任一为空 → 拒绝进入 Phase 2，返回 Phase 1 补填

### Phase 2: 试运行

**前置检查**：Agent 必须先确认 config.json 中 `email.primary` 非空，否则退回 Phase 1。

```bash
python scripts/daily_pipeline.py
```

Agent 读取管线输出的 JSON：
- `result.ok` — 是否成功
- `result.steps` — 各步骤日志
- `result.email_subject`, `result.email_body` — 邮件信息
- `result.recipients` — 收件人列表
- `result.text_path`, `result.image_path` — 输出文件路径

**成功**：展示统计摘要 + 输出文件路径 → 进入 Phase 3 或完成。
**失败**：按步骤定位失败环节，每次重试最多 2 次，明确告知用户失败原因和修复建议。

### Phase 3: 定时设置（可选）

试运行成功后，AskUserQuestion 询问是否设置每日自动运行。选项（≤4）：
1. 每天早上 9:20
2. 每天早上 8:30
3. 自定义时间（用户输入）
4. 暂不设定时

**WorkBuddy 用户**：Agent 用 `automation_update` 创建定时任务：
- prompt: 执行管线的完整指令
- scheduleType: recurring
- rrule: 根据用户选择生成 RFC 5545 规则
- cwds: 技能根目录路径

**非 WorkBuddy 用户**：告知在各自平台设置定时任务（Hermes / Kimi Work / Windows 任务计划 / Linux cron）。

## 关键设计差异（vs email-daily-summary v3.0.7）

| 维度 | tdhl 模式 | v3.0.7 模式 |
|---|---|---|
| 交互方式 | AskUserQuestion 强制 4 Phase | cron 无交互 |
| 配置管理 | config.json 集中 | 散布在 SKILL.md 占位符 |
| 错误处理 | fail = Agent 自动修复 | cron fail = 阻塞报告 |
| 用户介入 | 仅 Kdocs auth login 1 步 | 全程无人工 |
| 平台适配 | 多平台（workbuddy/hermes/claude-code/cursor/openclaw/qclaw） | 仅 Hermes CLI |

## v1.1.0 融合策略

email-daily-summary-pro v1.1.0 把 tdhl 模式应用到**手动模式**：

| tdhl Phase | email-daily-summary-pro 对应 |
|---|---|
| Phase 0 环境自检 | Pre-flight 5 项诊断（已有，扩展输出 JSON） |
| Phase 1 配置向导 | Checkpoint 1 入口澄清（升级为 5 步向导） |
| Phase 2 试运行 | Workflow A 手动模式（已有） |
| Phase 3 定时设置 | Checkpoint 4 出口确认后 + automation_update（已有） |

**保留 v3.0.7 的 cron 模式不变**（无交互、纯自动），新增 tdhl 模式作为**手动模式的强化交互层**。

## config.json 模板（v1.1.0 新增）

借鉴 tdhl 的 config.json 结构，让 email-daily-summary-pro 也支持"零代码修改，配置集中"：

```json
{
  "email_account": {
    "transport": "himalaya",
    "imap_host": "",
    "imap_port": 993,
    "smtp_host": "",
    "smtp_port": 465,
    "login": "",
    "auth_code": ""
  },
  "scan": {
    "folder": "INBOX",
    "page_size": 50,
    "max_pages": 3,
    "time_range_hours": 24
  },
  "filter": {
    "_note": "默认面向电信/通信行业 OA 场景。其他行业在 config.json 的 filter 段按业务实际增减。",
    "business_keywords": ["考核", "营销", "渠道", "产品", "酬金", "流程", "系统", "合规", "商机", "欠费", "管理办法", "规范", "制度", "实名制", "反诈", "稽核", "通报", "宽带", "网格", "异常", "扣罚", "评价", "评优", "重点", "攻坚"],
    "skip_keywords": ["福利", "生日", "工会", "餐厅", "实物兑换", "端午节", "体检", "慰问", "团建"]
  },
  "xlsx": {
    "decrypt_enabled": true,
    "max_password_attempts": 40,
    "password_candidates": ["<your-pwd-format-1>", "<your-pwd-format-2>", "<your-pwd-format-3>"]
  },
  "output": {
    "channel": "feishu",
    "feishu_chat_id": "",
    "wecom_chat_id": "",
    "smtp_recipients": [],
    "markdown_dir": "output",
    "segment_limit_chars": 195
  },
  "kb_ingest": {
    "enabled": false,
    "vault_path": "",
    "dedupe_file": "~/.workbuddy/kb_processed_ids.txt"
  },
  "schedule": {
    "morning_brief": "0 8 * * *",
    "evening_brief": "0 18 * * *",
    "kb_ingest_noon": "5 12 * * 1-5"
  }
}
```

切换用户/网格只改此文件，不改代码。
