# Pre-flight Diagnostic (Cross-Platform)

> 5-check diagnostic run within 60 seconds before every scan. Any FAIL → stop and deliver blockage report.

## Platform detection

```python
import platform, sys, os

PLATFORM = platform.system()  # 'Darwin' (macOS), 'Linux', 'Windows'
IS_WINDOWS = PLATFORM == 'Windows'
IS_MACOS = PLATFORM == 'Darwin'
IS_LINUX = PLATFORM == 'Linux'

def venv_python():
    """Return the venv python path for the current platform."""
    if IS_WINDOWS:
        return os.path.join(os.environ.get('TEMP', '/tmp'), 'email-venv', 'Scripts', 'python.exe')
    else:
        return '/tmp/email-venv/bin/python3'
```

## Check 1: Python venv exists and has required packages

### Linux/macOS

```bash
VENV_PY=/tmp/email-venv/bin/python3
if [ -x "$VENV_PY" ]; then
  $VENV_PY -c "import openpyxl, xlrd, msoffcrypto; print('VENV: OK')" || echo "VENV: BROKEN"
else
  echo "VENV: MISSING"
fi
```

### Windows (PowerShell or Git Bash)

```bash
VENV_PY="$TEMP/email-venv/Scripts/python.exe"
if [ -x "$VENV_PY" ]; then
  "$VENV_PY" -c "import openpyxl, xlrd, msoffcrypto; print('VENV: OK')" || echo "VENV: BROKEN"
else
  echo "VENV: MISSING"
fi
```

### Fix on FAIL

```bash
# Linux/macOS
uv venv /tmp/email-venv --python python3.11
/tmp/email-venv/bin/python -m ensurepip
/tmp/email-venv/bin/pip install "cryptography<44" openpyxl xlrd==1.2.0 msoffcrypto-tool

# Windows
uv venv "%TEMP%\email-venv" --python python3.11
"%TEMP%\email-venv\Scripts\python.exe" -m ensurepip
"%TEMP%\email-venv\Scripts\python.exe" -m pip install "cryptography<44" openpyxl xlrd==1.2.0 msoffcrypto-tool
```

## Check 2: himalaya binary installed

> Skip if using WorkBuddy `agent-mail` connector instead.

### Linux/macOS

```bash
which himalaya && himalaya --version || echo "HIMALAYA_BIN: MISSING"
```

### Windows

```bash
where himalaya && himalaya --version || echo "HIMALAYA_BIN: MISSING"
```

### Fix on FAIL

```bash
# Linux/macOS
brew install himalaya   # macOS
# or
cargo install himalaya  # from source (slower)

# Windows: download from https://github.com/pimalaya/himalaya/releases
# Extract himalaya.exe to a PATH directory
```

## Check 3: himalaya config exists

> Skip if using WorkBuddy `agent-mail` connector.

### Linux/macOS

```bash
CFG=$(ls -1 ~/.config/himalaya/config.toml ~/Library/Application\ Support/himalaya/config.toml 2>/dev/null | head -1)
[ -n "$CFG" ] && echo "HIMALAYA_CFG: OK ($CFG)" || echo "HIMALAYA_CFG: MISSING"
```

### Windows

```bash
CFG="$APPDATA/himalaya/config.toml"
[ -f "$CFG" ] && echo "HIMALAYA_CFG: OK ($CFG)" || echo "HIMALAYA_CFG: MISSING"
```

### Fix on FAIL

Copy `assets/himalaya-config.template.toml` to the config location, fill in placeholders.

## Check 4: Output target reachable

### Feishu

```bash
# Verify chat ID is configured (oc_xxx for groups, ou_xxx for DMs)
FEISHU_TARGET="<your-feishu-chat-id>"
echo "$FEISHU_TARGET" | grep -qE '^(oc_|ou_)' && echo "FEISHU: OK" || echo "FEISHU: MISSING or INVALID"
```

### WeCom

```bash
# Verify corpid + secret are set (env vars or config file)
[ -n "$WECOM_CORPID" ] && [ -n "$WECOM_SECRET" ] && echo "WECOM: OK" || echo "WECOM: MISSING"
```

### SMTP

```bash
[ -n "$SMTP_HOST" ] && [ -n "$SMTP_USER" ] && [ -n "$SMTP_PASS" ] && echo "SMTP: OK" || echo "SMTP: MISSING"
```

### Markdown file

```bash
TARGET_DIR="<your-output-dir>"
[ -d "$TARGET_DIR" ] && [ -w "$TARGET_DIR" ] && echo "MARKDOWN: OK" || echo "MARKDOWN: MISSING or NOT WRITABLE"
```

## Check 5: Current user / cwd / Python version

```bash
echo "USER: $(whoami)"
echo "CWD: $(pwd)"
echo "PYTHON: $($VENV_PY --version 2>&1)"
# Verify these match expected values for the deployment
```

## Blockage report template

If any check fails, do not proceed with scanning. Deliver this report instead:

```markdown
## ⛔ 邮件简报阻塞报告

**时间**: YYYY-MM-DD HH:MM
**失败检查**: <check name>

**详情**:
<error details>

**修复建议**:
<fix instructions from above>

**修复后重试**:
- 手动模式: 重新触发"扫一下今天邮件"
- cron 模式: 下一个 cron 周期会自动重试
```

## Auto-repair (advanced)

For repeated failures, attempt auto-repair before delivering blockage:

1. VENV broken → recreate from scratch (uv venv + pip install)
2. himalaya config missing → try extracting auth code from local email client DB (Foxmail/Outlook)
3. Output target invalid → fall back to Markdown file in cwd

Auto-repair is best-effort. If it fails, deliver blockage report.
