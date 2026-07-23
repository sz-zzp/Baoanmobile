# IM Delivery Protocol (v1.2.0)

> 飞书 + 微信 Clawbot + Markdown 三渠道的分段规则、字符自检、emoji 黑名单。
> v1.2.0 已删除钉钉/SMTP/企微（不在适配范围内）。

## 渠道限制

| 渠道 | 单段字符上限 | 单段行数上限 | 多段支持 | 平台 |
|---|---|---|---|---|
| 飞书群 (oc_) | ≤195 | ≤30 | ✅ 3–6 段 | WorkBuddy connector / Hermes send_im_safe.py |
| 飞书 DM | ≤400 | ≤50 | ✅ 3–5 段 | 同上 |
| 微信 Clawbot | ≤500 | ≤30 | ✅ 3–5 段 | WorkBuddy Clawbot connector / Hermes webhook 适配器 |
| Markdown 文件 | 无限 | 无限 | 单文件 | Write 工具 / Hermes terminal |

## 分段算法

```python
def segment_report(content: str, channel: str) -> list[str]:
    """Split a long report into channel-appropriate segments."""
    limits = {
        'feishu': 195,
        'feishu_dm': 400,
        'clawbot': 500,
        'markdown': 10**9,  # effectively unlimited
    }
    limit = limits.get(channel, 500)

    if len(content) <= limit:
        return [content]

    sections = split_by_markers(content)

    segments = []
    current = ''
    for section in sections:
        if len(current) + len(section) + 2 <= limit:
            current = (current + '\n\n' + section) if current else section
        else:
            if current:
                segments.append(current)
            if len(section) > limit:
                segments.extend(hard_split(section, limit))
                current = ''
            else:
                current = section
    if current:
        segments.append(current)

    return segments
```

## 投递前自检

```bash
# 1. 每段字符数 (用 wc -m，不是 wc -c，处理 Unicode)
for i in 1 2 3 4 5 6; do
  COUNT=$(wc -m < /tmp/cron_msg_seg${i}.md)
  echo "seg${i}: ${COUNT} chars"
done

# 2. Variation Selector emoji 扫描 (会被安全扫描阻断)
# 黑名单: ⚠️ ✅ ❌ ✓ ✗ ✦ ✨ ❓ ❗ (含 U+FE0F)
grep -P '[\x{2600}-\x{27BF}\x{FE00}-\x{FE0F}]' /tmp/cron_msg_seg*.md && echo "BLOCKED EMOJI FOUND"

# 3. 内部 slang 扫描
grep -E '怪兽|金刚|杀手级|硬刚|吊打' /tmp/cron_msg_seg*.md && echo "SLANG FOUND"
```

## Emoji 使用规则

✅ **允许**（无 Variation Selector）：
- 🟥 🟧 🟨 🟩 🟦 🟪（彩色方块）
- 🔥 📊 📋 📅 ⏰ 📌（常见对象）

❌ **禁止**（含 Variation Selector-16，触发安全扫描阻断）：
- ⚠️ ✅ ❌ ❓ ❗ ✨

**测试命令**：`python3 -c "print(repr('⚠️'))"` → 输出含 `\ufe0f` 即禁止。

## cron 模式自动投递协议

`send_im_safe.py --check-only` 实际会发送消息（名字误导）。auto-delivery cron 接受 4-6 段投递。

```bash
PY=/tmp/email-venv/bin/python3
for i in 1 2 3 4 5 6; do
  $PY send_im_safe.py --check-only \
    --target "feishu:oc_xxxx" \
    --file /tmp/cron_msg_seg${i}.md 2>&1 | tail -4
done
```

> **P43**：`--check-only` 不存在"只检查不发送"模式。验证通过即投递。

## 多段编号

投递多段时，每段加序号头：

```
[📬 早报 1/6 · 2026-07-18 · 🟥 今晚必办]
... content ...

[📬 早报 2/6 · 2026-07-18 · 🟧 明天必办]
... content ...
```

头部计入字符限制，控制在 ≤30 字符。

## 渠道特定投递代码

### 飞书（WorkBuddy connector）

```python
# 使用 WorkBuddy 飞书 connector
# 工具: mcp__feishu__send_message 或等效
{
  "target": "oc_xxxx",  # 群 chat ID
  "content": "segment content here"
}
```

### 飞书（Hermes send_im_safe.py）

```bash
$PY send_im_safe.py --check-only \
  --target "feishu:oc_xxxx" \
  --file /tmp/cron_msg_seg1.md
```

### 微信 Clawbot（WorkBuddy connector）

```python
# 使用 WorkBuddy Clawbot connector（如有）
# 配置项: output.clawbot_webhook_url + output.clawbot_chat_id
```

### 微信 Clawbot（Hermes webhook 适配器）

```python
import requests

def send_via_clawbot(webhook_url: str, chat_id: str, content: str):
    """Send a message via Clawbot webhook."""
    payload = {
        "chatid": chat_id,
        "msgtype": "text",
        "text": {"content": content}
    }
    r = requests.post(webhook_url, json=payload, timeout=10)
    r.raise_for_status()
    return r.json()
```

### Markdown 文件（兜底）

```python
from pathlib import Path
from datetime import datetime

def write_markdown(content: str, output_dir: str = "output"):
    """Write the report to a Markdown file. Always available."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    filename = f"briefing_{datetime.now().strftime('%Y-%m-%d_%H%M')}.md"
    path = Path(output_dir) / filename
    path.write_text(content, encoding='utf-8')
    return str(path)
```

## 反模式

❌ 飞书群单段 > 195 字符（会被拒或截断）
❌ Variation Selector emoji（安全扫描阻断）
❌ 内部 slang（用户反馈反模式）
❌ `send_im_safe --check-only` 后又调 `send_message`（重复投递）
❌ 硬编码字符限制为 295 或 300（wc -m 与实际计数差 +5~50）
❌ 用 `wc -c` 而非 `wc -m`（字节 ≠ Unicode 字符）

## 平台差异速查

| 能力 | WorkBuddy | Hermes |
|---|---|---|
| 飞书投递 | connector（推荐） | send_im_safe.py |
| Clawbot 投递 | connector（如有） | webhook 适配器 |
| Markdown | Write 工具 | terminal heredoc |
| 定时调度 | automation_update 工具 | cron trigger |
| AskUserQuestion | 原生工具 | 不支持（cron 模式专用）|
