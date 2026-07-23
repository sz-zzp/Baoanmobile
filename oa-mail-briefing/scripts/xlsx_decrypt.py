#!/usr/bin/env python3
"""Generic OLE2-encrypted xlsx decryption with password candidate table.

Tries up to 40 candidate passwords. If all fail, returns None (never fabricates data).

Usage:
    python xlsx_decrypt.py <path> [--sender <email>] [--subject <text>] [--date <YYYY-MM-DD>]

Exit codes:
    0 = decryption succeeded (decrypted file written to <path>.decrypted.xlsx)
    1 = decryption failed (all 40 candidates exhausted)
    2 = file is not OLE2-encrypted (use openpyxl directly)
"""

import argparse
import io
import os
import re
import sys
from pathlib import Path


def detect_xlsx_type(path: str) -> str:
    """Detect file type by header magic bytes."""
    with open(path, 'rb') as f:
        header = f.read(8)
    if header == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return 'ole2-encrypted'  # could be encrypted xlsx or old xls
    if header[:4] == b'PK\x03\x04':
        return 'xlsx'  # plain zip-based xlsx
    return 'unknown'


def decrypt_xlsx(path: str, password: str):
    """Decrypt an OLE2-encrypted xlsx with given password. Returns openpyxl Workbook or raises."""
    import msoffcrypto
    import openpyxl
    with open(path, 'rb') as f:
        office = msoffcrypto.OfficeFile(f)
        office.load_key(password=password)
        out = io.BytesIO()
        office.decrypt(out)
    out.seek(0)
    return openpyxl.load_workbook(out, data_only=True, read_only=True)


def generate_candidates(sender: str, subject: str, date_str: str, custom_table: list[str] = None) -> list[str]:
    """Generate password candidates from email metadata + custom table.

    Order matters: most-likely candidates first.
    """
    candidates = []

    # 1. Custom table (org-specific patterns, replace <placeholder> with real values)
    if custom_table:
        candidates.extend(custom_table)
    else:
        # Default placeholders — replace with your org's actual patterns
        candidates.extend([
            '<your-pwd-format-1>', '<your-pwd-format-2>', '<your-pwd-format-3>',
            '<your-pwd-format-4>', '<your-pwd-format-5>', '<your-pwd-format-6>',
            '<your-pwd-format-7>',
        ])

    # 2. Sender local part (before @)
    if sender:
        local = sender.split('@')[0]
        candidates.extend([local, local.lower(), local.upper()])

    # 3. Date variations from subject
    if subject:
        date_matches = re.findall(r'\d{4,8}', subject)
        candidates.extend(date_matches)

    # 4. Date from --date arg
    if date_str:
        candidates.extend([
            date_str,
            date_str.replace('-', ''),
            date_str.replace('-', '')[2:],  # YYMMDD
            date_str[:7].replace('-', ''),  # YYYYMM
            date_str[5:7].replace('-', ''),  # MM only
        ])

    # 5. Subject abbreviation (first letters of Chinese words)
    # This is a simplification — full pinyin extraction needs jieba or similar
    if subject:
        # Take ASCII alphanumeric chars from subject
        ascii_chars = re.findall(r'[A-Za-z0-9]+', subject)
        candidates.extend(ascii_chars)

    # Dedupe while preserving order
    seen = set()
    unique = []
    for c in candidates:
        if c and c not in seen and len(c) <= 32:  # skip empty + too long
            seen.add(c)
            unique.append(c)

    return unique[:40]  # cap at 40


def try_decrypt(path: str, candidates: list[str]):
    """Try each candidate. Returns (workbook, used_password) or (None, None)."""
    for i, pwd in enumerate(candidates, 1):
        try:
            wb = decrypt_xlsx(path, pwd)
            print(f'✅ Decryption succeeded on attempt {i} (password: {pwd})', file=sys.stderr)
            return wb, pwd
        except Exception as e:
            continue
    return None, None


def main():
    parser = argparse.ArgumentParser(description='OLE2 xlsx decryption with password candidates')
    parser.add_argument('path', help='Path to the encrypted xlsx file')
    parser.add_argument('--sender', help='Email sender address', default='')
    parser.add_argument('--subject', help='Email subject', default='')
    parser.add_argument('--date', help='Email date YYYY-MM-DD', default='')
    parser.add_argument('--custom-table', help='Comma-separated custom password candidates', default='')
    parser.add_argument('--output', help='Output file path (default: <input>.decrypted.xlsx)', default='')
    args = parser.parse_args()

    if not os.path.exists(args.path):
        print(f'ERROR: File not found: {args.path}', file=sys.stderr)
        sys.exit(2)

    file_type = detect_xlsx_type(args.path)
    if file_type != 'ole2-encrypted':
        print(f'INFO: File is not OLE2-encrypted (type={file_type}). Use openpyxl directly.', file=sys.stderr)
        sys.exit(2)

    custom = [p.strip() for p in args.custom_table.split(',') if p.strip()] if args.custom_table else None
    candidates = generate_candidates(args.sender, args.subject, args.date, custom)

    print(f'Trying {len(candidates)} candidates...', file=sys.stderr)
    wb, used_pwd = try_decrypt(args.path, candidates)

    if wb is None:
        print(f'❌ All {len(candidates)} candidates failed.', file=sys.stderr)
        print(f'   Do NOT fabricate data. Annotate: 加密无法解密', file=sys.stderr)
        print(f'   Contact sender for password.', file=sys.stderr)
        sys.exit(1)

    # Save decrypted file
    output_path = args.output or (args.path + '.decrypted.xlsx')
    wb.save(output_path)
    print(f'✅ Decrypted workbook saved to: {output_path}', file=sys.stderr)
    print(f'   Used password: {used_pwd}', file=sys.stderr)
    sys.exit(0)


if __name__ == '__main__':
    main()
