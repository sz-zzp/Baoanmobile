# xlsx Decryption Cookbook

> Patterns for handling OLE2-encrypted xlsx attachments in OA emails. Distilled from v3.0.7 P50/P52/P55/P58/P65.

## File type detection

```python
import zipfile, struct

def detect_xlsx_type(path: str) -> str:
    """Returns 'xlsx', 'xls', 'ole2-encrypted', or 'unknown'."""
    with open(path, 'rb') as f:
        header = f.read(8)
    # OLE2 Compound Document magic
    if header == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return 'ole2-encrypted'  # likely encrypted xlsx or old xls
    # ZIP magic (xlsx is a zip)
    if header[:4] == b'PK\x03\x04':
        # Could be plain xlsx or zip-wrapped xlsx
        if path.endswith('.xlsx'):
            return 'xlsx'
        if path.endswith('.zip'):
            return 'zip-wrapped'
    return 'unknown'
```

## Library selection by file type

| File type | Library | Notes |
|---|---|---|
| `.xlsx` (plain) | `openpyxl` | `load_workbook(path, data_only=True, read_only=True)` |
| `.xlsx` (OLE2-encrypted) | `msoffcrypto-tool` + `openpyxl` | Decrypt to BytesIO, then load |
| `.xls` (old format) | `xlrd==1.2.0` | xlrd 2.0+ dropped xlsx support; must pin to 1.2.0 |
| `.xlsm` (macro) | `openpyxl` | keep_vba=True if macros needed |
| `.zip` containing xlsx | `zipfile` + above | Extract first, then detect inner type |

## OLE2 decryption pattern

```python
import msoffcrypto, io, openpyxl

def decrypt_xlsx(path: str, password: str):
    """Decrypt an OLE2-encrypted xlsx. Returns openpyxl Workbook or raises."""
    with open(path, 'rb') as f:
        office = msoffcrypto.OfficeFile(f)
        office.load_key(password=password)
        out = io.BytesIO()
        office.decrypt(out)
    out.seek(0)
    return openpyxl.load_workbook(out, data_only=True, read_only=True)

def try_password_candidates(path: str, candidates: list[str]):
    """Try up to 40 candidate passwords. Returns (workbook, used_password) or (None, None)."""
    for i, pwd in enumerate(candidates[:40]):
        try:
            wb = decrypt_xlsx(path, pwd)
            return wb, pwd
        except Exception:
            continue
    return None, None
```

## Password candidate table (template)

> Replace `<placeholder>` with your organization's actual password patterns. Never commit real passwords to the skill.

| Sender pattern | Subject pattern | Password template | Notes |
|---|---|---|---|
| Audit bureau | Monthly report | `<month-prefix><MM>` | Password increments by month |
| Finance dept | Settlement | `<subject-abbrev>` | 8-char alphanumeric from subject |
| Branch office | Penalty notice | `<branch-abbrev><YYYYMM>` | Branch code + year-month |
| Operations | Inspection report | `<sender-pinyin>` | Sender's pinyin name |
| Generic | Date in subject | `<YYYYMMDD>` | Subject date as password |
| Generic | Version in subject | `<subject-version>` | e.g. "V6" |

## Common candidate generation

```python
def generate_candidates(sender: str, subject: str, date_str: str) -> list[str]:
    """Generate password candidates from email metadata."""
    candidates = []
    # 1. Common patterns from password table
    candidates.extend(['<your-pwd-format-1>', '<your-pwd-format-2>', '<your-pwd-format-3>'])
    # 2. Sender pinyin (strip @domain)
    sender_local = sender.split('@')[0]
    candidates.append(sender_local)
    candidates.append(sender_local.lower())
    candidates.append(sender_local.upper())
    # 3. Date in subject (YYYYMMDD, YYYYMM, MMDD)
    import re
    date_matches = re.findall(r'\d{4,8}', subject)
    candidates.extend(date_matches)
    # 4. Subject abbreviation (first letter of each Chinese word, max 8 chars)
    # 5. Branch abbreviations
    # 6. Version numbers from subject
    return candidates
```

## Failure protocol

When all 40 candidates fail:

1. **Never fabricate data.** Do not estimate values.
2. Annotate in report: `🔴 <filename> 加密无法解密（试了 40+ 候选密码均失败）`
3. Extract whatever facts are available from email body (often contains summary numbers).
4. Record in "明日待查" section: `📌 待查：<filename> — 联系发件人 <sender> 索要密码`
5. In **manual mode**: trigger AskUserQuestion Checkpoint 3 (branch decision).
6. In **cron mode**: skip + annotate + extract from body.

## Pitfall notes (from v3.0.7)

- **P50**: Some senders update password by month (e.g. audit bureau: 5月=格式A, 6月=格式B, 7月=格式C). Always try month-specific patterns.
- **P52**: Tried 40+ candidates all failed → report "已尝试 40+ 候选密码均失败", don't keep trying indefinitely.
- **P55**: `.xls` files cannot be opened by openpyxl (raises `File is not a zip file`). Must use `xlrd==1.2.0`.
- **P58**: Same-subject same-day V4→V5→V6 version iteration — use latest version's password (older versions' passwords may be different).
- **P65**: When a new month's password succeeds, immediately update the password table for future runs.

## Zip-with-multiple-xlsx pattern

Some emails attach a single `.zip` containing multiple xlsx files with different passwords:

```python
import zipfile, tempfile, os

def extract_zip_mixed_passwords(zip_path: str, password_candidates: list[str]):
    """Extract a zip that may contain differently-encrypted xlsx files."""
    extracted = []
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.endswith('.xlsx'):
                continue
            tmp = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False)
            tmp.close()
            # Try without password first
            try:
                with zf.open(name) as src, open(tmp.name, 'wb') as dst:
                    dst.write(src.read())
                extracted.append((name, tmp.name, None))
                continue
            except RuntimeError:
                pass
            # Try each password
            for pwd in password_candidates:
                try:
                    with zf.open(name, pwd=pwd.encode()) as src, open(tmp.name, 'wb') as dst:
                        dst.write(src.read())
                    extracted.append((name, tmp.name, pwd))
                    break
                except (RuntimeError, zipfile.BadZipFile):
                    continue
    return extracted
```

## Performance notes

- `read_only=True` is mandatory for xlsx > 5MB (avoids loading entire file into memory).
- `data_only=True` returns cached formula values; for freshly edited files, formulas may return None. Open in Excel first to compute, or use `xlrd` for `.xls`.
- For xlsx with 1M+ rows: use `ws.iter_rows(values_only=True)` and process in chunks.
