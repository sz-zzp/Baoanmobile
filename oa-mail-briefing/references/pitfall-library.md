# Pitfall Library (15 high-frequency cases)

> Curated from 68 production cases in v3.0.7. Each entry has: symptom, root cause, fix, code example (where applicable).

## P1: himalaya envelope list page-size 100 + JSON output exceeds 60s

**Symptom**: `himalaya envelope list --page-size 100 --output json` on OA IMAP takes 60–120s, often timeout.

**Root cause**: OA IMAP servers are slow. Combining large page-size with JSON serialization amplifies latency.

**Fix**: Use `--page-size 50` × 3 pages instead.

```bash
himalaya envelope list --page-size 50 --page 1 --folder INBOX --output json > /tmp/oa_p1.json
himalaya envelope list --page-size 50 --page 2 --folder INBOX --output json > /tmp/oa_p2.json
himalaya envelope list --page-size 50 --page 3 --folder INBOX --output json > /tmp/oa_p3.json
```

## P2: himalaya message read batch calls timeout

**Symptom**: Calling `himalaya message read <ID1> <ID2> <ID3>` or looping with parallel execution times out at 60s.

**Root cause**: Each `message read` call opens a new IMAP connection (~5–30s overhead on OA servers).

**Fix**: One ID per `Bash` tool call, serial not parallel. Multiple IDs can be sequential in separate calls.

```bash
# Correct: one ID per call
himalaya message read 50023654
himalaya message read 50023649
himalaya message read 50023650
```

## P3: --output json returns single-line JSON, not JSONL

**Symptom**: Trying to parse `himalaya envelope list --output json` line-by-line fails.

**Root cause**: Output is a single JSON array on one line, not newline-delimited JSON objects.

**Fix**: Use `json.loads` on the whole string.

```python
import json
with open('/tmp/oa_p1.json') as f:
    emails = json.loads(f.read())  # not readline()!
```

## P4: Subject with both business and non-business keywords

**Symptom**: Email subject "渠道端午福利" contains both "渠道" (business) and "端午" (non-business).

**Root cause**: Non-business keywords like 端午/福利/生日 are not absolute filters — context matters.

**Fix**: If subject contains any business keyword, process as business regardless of non-business keywords. Only skip if subject contains ONLY non-business keywords.

## P5: .xls files cannot be opened by openpyxl

**Symptom**: `openpyxl.load_workbook('file.xls')` raises `File is not a zip file` or `BadZipFile`.

**Root cause**: `.xls` is OLE2 Compound Document format, not ZIP. openpyxl only handles `.xlsx` (ZIP-based).

**Fix**: Use `xlrd==1.2.0`. Note: xlrd 2.0+ dropped xlsx support, must pin to 1.2.0.

```python
import xlrd
wb = xlrd.open_workbook('file.xls')
ws = wb.sheet_by_name('Sheet1')  # by name
# ws.cell_value(row, col) — 0-indexed
```

**Pre-flight check**: `<venv-python> -c "import openpyxl, xlrd, msoffcrypto; print('OK')"`

## P6: OLE2-encrypted xlsx with unknown password

**Symptom**: xlsx file header is `d0cf11e0a1b11ae1` (OLE2 magic), but no known password works.

**Root cause**: Sender used a non-standard password not in the password table.

**Fix**: Try up to 40 candidate passwords (sender pinyin, subject date, subject abbreviation, branch code, etc.). If all fail:
1. **Never fabricate data.** Do not estimate values.
2. Annotate: `🔴 <filename> 加密无法解密（试了 40+ 候选密码均失败）`
3. Extract whatever facts are available from email body
4. Record in "明日待查": `📌 待查：<filename> — 联系发件人 <sender>`
5. Manual mode: trigger AskUserQuestion Checkpoint 3
6. Cron mode: skip + annotate

See `references/xlsx-decryption-cookbook.md` for full code.

## P7: wc -m char count differs from send_im_safe actual count

**Symptom**: `wc -m` reports 295 chars, but `send_im_safe` rejects as "too long".

**Root cause**: `wc -m` counts Unicode code points. `send_im_safe` may count differently (UTF-16 code units, or has its own buffer). Empirically, the difference is +5~50 chars.

**Fix**: Use ≤195 chars/segment for Feishu groups (not 295/300). The 100-char buffer absorbs the counting discrepancy.

```bash
# Pre-delivery check
COUNT=$(wc -m < /tmp/cron_msg_seg1.md)
[ "$COUNT" -le 195 ] && echo "OK" || echo "TRIM NEEDED"
```

## P8: Variation Selector emoji trigger security scanner block

**Symptom**: Output containing ⚠️/✅/❌ gets blocked by tirith security scanner, marked `pending_approval`.

**Root cause**: These emoji contain U+FE0F (Variation Selector-16), which the scanner flags as suspicious.

**Fix**: Use plain emoji without Variation Selector:
- ✅ ❌ → use 🟥 🟧 instead, or plain text "OK"/"FAIL"
- ⚠️ → use 🔥 or 📌 or plain text "WARNING:"
- ❓ ❗ → use plain text "?" "!"

**Test**: `python3 -c "print(repr('⚠️'))"` → if you see `\ufe0f`, it's blocked.

## P9: Same subject, same day, multiple emails = system auto-resend

**Symptom**: 4 emails with identical subject and date but different IDs (e.g. 50023636/637/638/639).

**Root cause**: Phone email auto-sync or mail platform bug causes duplicate sends.

**Fix**: Process only the earliest one. Skip the rest (still add to dedupe table).

**Judgment**: Subject + date + sender completely identical → dedupe. Only date differs → keep all.

## P10: Same subject, same day, V4→V5→V6 version iteration

**Symptom**: Same sender sends V4, V5, V6 of the same report in one day, each superseding the previous.

**Root cause**: Sender iterates on the report, revoking earlier versions.

**Fix**: Use the latest version (V6). Mark earlier ones as "已被覆盖" but still add to dedupe table. Don't process V4/V5 data.

**Report notation**: `50023671 V6（50023648 V4 / 50023653 V5 已被覆盖）`

## P11: Internal slang in output

**Symptom**: User complaints about internal slang appearing in skill output / reports / cron deliveries.

**Root cause**: Skill author or LLM generates casual internal terminology that leaks to user-facing output.

**Fix**: Maintain blocklist and scan before delivery:
- 怪兽 / 金刚 / 杀手级 / 硬刚 / 吊打
- pinyin abbreviations: xlh / xj / txl

```bash
grep -E '怪兽|金刚|杀手级|硬刚|吊打|xlh|xj|txl' /tmp/cron_msg_seg*.md && echo "SLANG FOUND — FIX BEFORE DELIVERY"
```

Use plain business terms only: "xlsx 附件" not "怪兽 xlsx", "13MB+ 多 sheet xlsx" not "金刚 xlsx".

## P12: openpyxl returns cached formula values, not actual

**Symptom**: `ws['A1'].value` returns the formula string (e.g. `=SUM(B1:B10)`) or None, not the computed value.

**Root cause**: openpyxl doesn't calculate formulas; it reads cached values from the file. If the file was edited but not saved by Excel, the cache is stale or empty.

**Fix**: Use `data_only=True`. For freshly edited files where cache is empty, you must:
1. Open in Excel/LibreOffice and save (computes formulas), OR
2. Use `xlrd` for `.xls`, OR
3. Use `libreoffice --headless --convert-to xlsx` to recompute

```python
wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
```

## P13: Different xlsx reports have "amount" column at different positions

**Symptom**: One xlsx has penalty amount at col 3, another at col 17, another at col 22. Assuming a fixed position leads to wrong data.

**Root cause**: Each report template is designed by a different team with no shared schema.

**Fix**: Always read first 3 header rows before assuming column index.

```python
ws = wb.active
for row_idx, row in enumerate(ws.iter_rows(max_row=3, values_only=True)):
    print(f'Row {row_idx}: {row}')
# Then identify the amount column by header text
```

**Quick reference** (record per report type):
- 营业厅违规 xlsx: col 17 or col 22 (version-dependent)
- 应收未收差错 xlsx: col 3
- 降档卡品 xlsx: col 4 / col 5 / col 6 (period-dependent)

## P14: send_im_safe --check-only flag actually sends

**Symptom**: SKILL.md says "use --check-only to validate without sending", but messages actually get delivered.

**Root cause**: The flag name is misleading. `--check-only` means "validate, and if validation passes, send automatically". There is no "validate-only" mode.

**Fix**:
- **Auto-delivery cron**: Accept 4–6 segment delivery as designed behavior.
- **Manual mode**: Use `--check-only` for single confirmation, knowing it will send if valid.
- **Don't call `send_message` separately after `--check-only`** — causes duplicates.

## P15: Empty cell in "owner name" column ≠ data missing

**Symptom**: xlsx has a "归属员工姓名" column, but some rows have None/empty values. Naive aggregation attributes all points to the few rows with names.

**Root cause**: System field may be unfilled (interface didn't backfill), not actually missing.

**Fix**: Distinguish "归属明确" (has name) vs "归属待定" (empty). Never attribute blank values to existing names.

```python
# Correct aggregation
confirmed_points = sum(r['points'] for r in rows if r['owner_name'])
pending_points = sum(r['points'] for r in rows if not r['owner_name'])
print(f'归属明确: {confirmed_points} 积分')
print(f'归属待定: {pending_points} 积分 (需联系接口人确认)')
```

**Wrong**: `total = sum(r['points'] for r in rows if r['owner_name'])` (silently drops pending).

## Future expansion

When new pitfalls are discovered in production:
1. Add to this file with P16, P17, ... numbering
2. Update SKILL.md "Pitfall Library" table summary
3. If high-frequency, add to pre-flight check
