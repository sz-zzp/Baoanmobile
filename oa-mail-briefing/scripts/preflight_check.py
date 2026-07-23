#!/usr/bin/env python3
"""Cross-platform pre-flight diagnostic for email-daily-summary-pro skill.

Runs 5 checks within 60 seconds. Any FAIL → exit non-zero with blockage report.
Never fabricate results.

Usage:
    python preflight_check.py [--source himalaya|agent-mail] [--channel feishu|wecom|dingtalk|smtp|markdown]

Exit codes:
    0 = all checks passed
    1 = one or more checks failed (see blockage report on stderr)
"""

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

PLATFORM = platform.system()
IS_WINDOWS = PLATFORM == 'Windows'
IS_MACOS = PLATFORM == 'Darwin'
IS_LINUX = PLATFORM == 'Linux'


def venv_python() -> str:
    """Return the venv python path for the current platform."""
    if IS_WINDOWS:
        temp = os.environ.get('TEMP', os.path.expanduser('~/AppData/Local/Temp'))
        return str(Path(temp) / 'email-venv' / 'Scripts' / 'python.exe')
    return '/tmp/email-venv/bin/python3'


def check_venv() -> tuple[bool, str]:
    """Check 1: Python venv exists and has openpyxl/xlrd/msoffcrypto."""
    py = venv_python()
    if not os.path.exists(py):
        return False, f'VENV: MISSING (expected at {py})'
    try:
        result = subprocess.run(
            [py, '-c', 'import openpyxl, xlrd, msoffcrypto; print("OK")'],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0 and 'OK' in result.stdout:
            return True, f'VENV: OK ({py})'
        return False, f'VENV: BROKEN (python exists but imports fail: {result.stderr.strip()})'
    except subprocess.TimeoutExpired:
        return False, 'VENV: TIMEOUT (import took >15s)'
    except Exception as e:
        return False, f'VENV: ERROR ({e})'


def check_himalaya_bin() -> tuple[bool, str]:
    """Check 2: himalaya binary installed (skip if using agent-mail)."""
    try:
        which = 'where' if IS_WINDOWS else 'which'
        result = subprocess.run([which, 'himalaya'], capture_output=True, text=True, timeout=5)
        if result.returncode != 0:
            return False, 'HIMALAYA_BIN: MISSING (run: brew install himalaya or download from github.com/pimalaya/himalaya/releases)'
        version = subprocess.run(['himalaya', '--version'], capture_output=True, text=True, timeout=5)
        return True, f'HIMALAYA_BIN: OK ({version.stdout.strip()})'
    except Exception as e:
        return False, f'HIMALAYA_BIN: ERROR ({e})'


def check_himalaya_config() -> tuple[bool, str]:
    """Check 3: himalaya config exists."""
    candidates = []
    if IS_MACOS:
        candidates.append(Path.home() / 'Library' / 'Application Support' / 'himalaya' / 'config.toml')
    candidates.append(Path.home() / '.config' / 'himalaya' / 'config.toml')
    if IS_WINDOWS:
        candidates.append(Path(os.environ.get('APPDATA', '')) / 'himalaya' / 'config.toml')

    for cfg in candidates:
        if cfg.exists():
            return True, f'HIMALAYA_CFG: OK ({cfg})'
    return False, f'HIMALAYA_CFG: MISSING (looked in: {[str(c) for c in candidates]})'


def check_output_target(channel: str) -> tuple[bool, str]:
    """Check 4: Output target reachable."""
    if channel == 'feishu':
        target = os.environ.get('FEISHU_TARGET', '')
        if target.startswith(('oc_', 'ou_')):
            return True, f'FEISHU: OK (target={target})'
        return False, 'FEISHU: MISSING or INVALID (set FEISHU_TARGET env var to oc_xxx or ou_xxx)'
    elif channel == 'wecom':
        if os.environ.get('WECOM_CORPID') and os.environ.get('WECOM_SECRET'):
            return True, 'WECOM: OK'
        return False, 'WECOM: MISSING (set WECOM_CORPID and WECOM_SECRET env vars)'
    elif channel == 'smtp':
        if all(os.environ.get(k) for k in ['SMTP_HOST', 'SMTP_USER', 'SMTP_PASS']):
            return True, 'SMTP: OK'
        return False, 'SMTP: MISSING (set SMTP_HOST, SMTP_USER, SMTP_PASS env vars)'
    elif channel == 'markdown':
        target_dir = os.environ.get('MARKDOWN_DIR', os.getcwd())
        if os.path.isdir(target_dir) and os.access(target_dir, os.W_OK):
            return True, f'MARKDOWN: OK (dir={target_dir})'
        return False, f'MARKDOWN: MISSING or NOT WRITABLE (dir={target_dir})'
    return False, f'UNKNOWN_CHANNEL: {channel}'


def check_environment() -> tuple[bool, str]:
    """Check 5: Current user / cwd / Python version."""
    user = os.environ.get('USER') or os.environ.get('USERNAME', 'unknown')
    cwd = os.getcwd()
    py = venv_python()
    try:
        version = subprocess.run([py, '--version'], capture_output=True, text=True, timeout=5)
        py_version = version.stdout.strip() or version.stderr.strip()
    except Exception:
        py_version = 'UNKNOWN'
    return True, f'ENV: OK (user={user}, cwd={cwd}, python={py_version}, platform={PLATFORM})'


def main():
    parser = argparse.ArgumentParser(description='Pre-flight diagnostic for email-daily-summary-pro')
    parser.add_argument('--source', choices=['himalaya', 'agent-mail'], default='himalaya',
                        help='Email source (default: himalaya)')
    parser.add_argument('--channel', choices=['feishu', 'wecom', 'dingtalk', 'smtp', 'markdown'],
                        default='markdown', help='Output channel (default: markdown)')
    args = parser.parse_args()

    print('=' * 60)
    print('Email Daily Summary Pro — Pre-flight Diagnostic')
    print(f'Source: {args.source} | Channel: {args.channel} | Platform: {PLATFORM}')
    print('=' * 60)

    checks = [
        ('Check 1: Python venv', check_venv),
        ('Check 2: himalaya binary', lambda: (True, 'SKIPPED (using agent-mail)') if args.source == 'agent-mail' else check_himalaya_bin()),
        ('Check 3: himalaya config', lambda: (True, 'SKIPPED (using agent-mail)') if args.source == 'agent-mail' else check_himalaya_config()),
        ('Check 4: Output target', lambda: check_output_target(args.channel)),
        ('Check 5: Environment', check_environment),
    ]

    all_passed = True
    for name, check_fn in checks:
        try:
            passed, msg = check_fn()
        except Exception as e:
            passed, msg = False, f'ERROR ({e})'
        status = '✅' if passed else '❌'
        print(f'{status} {name}: {msg}')
        if not passed:
            all_passed = False

    print('=' * 60)
    if all_passed:
        print('RESULT: ALL CHECKS PASSED — proceed with scanning')
        sys.exit(0)
    else:
        print('RESULT: BLOCKED — fix failing checks before scanning')
        print()
        print('Blockage report:')
        print(f'- Time: {os.popen("date").read().strip() if not IS_WINDOWS else os.popen("date /t").read().strip()}')
        print(f'- Failed checks: see above')
        print(f'- Fix instructions: see references/preflight-cross-platform.md')
        sys.exit(1)


if __name__ == '__main__':
    main()
