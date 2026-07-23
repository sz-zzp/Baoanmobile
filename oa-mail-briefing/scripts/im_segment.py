#!/usr/bin/env python3
"""IM segment writer + char-count self-check + Variation Selector emoji scanner.

Splits a long report into channel-appropriate segments, writes each to a file,
verifies char count against channel limit, and scans for blocked emoji.

Usage:
    python im_segment.py <input.md> [--channel feishu|feishu_dm|clawbot|markdown] [--outdir <dir>]

Output:
    <outdir>/seg1.md, <outdir>/seg2.md, ... + summary on stdout
"""

import argparse
import os
import re
import sys
from pathlib import Path


CHANNEL_LIMITS = {
    'feishu': 195,       # 飞书群 (oc_)
    'feishu_dm': 400,    # 飞书 DM
    'clawbot': 500,      # 微信 Clawbot
    'markdown': 10**9,   # Markdown 文件，无限制
}

# Emoji with Variation Selector-16 (U+FE0F) — blocked by security scanners
BLOCKED_EMOJI_PATTERNS = [
    '\u26a0\ufe0f',  # ⚠️
    '\u2705\ufe0f',  # ✅ (technically VS-16 on some platforms)
    '\u274c\ufe0f',  # ❌
    '\u2753\ufe0f',  # ❓
    '\u2757\ufe0f',  # ❗
    '\u2728\ufe0f',  # ✨
]

# Internal slang to flag (业务术语外的随意缩写)
SLANG_PATTERNS = [
    '怪兽', '金刚', '杀手级', '硬刚', '吊打',
]

# Section markers — split here first
SECTION_MARKERS = re.compile(r'^(🟥|🟧|🟨|🟩|🟦|🟪|📊|📋|📅|⏰|📌|---|## )', re.MULTILINE)


def count_chars(text: str) -> int:
    """Count characters (Unicode code points). Equivalent to wc -m."""
    return len(text)


def scan_blocked_emoji(text: str) -> list[str]:
    """Return list of blocked emoji found in text."""
    found = []
    for pattern in BLOCKED_EMOJI_PATTERNS:
        if pattern in text:
            found.append(pattern)
    return found


def scan_slang(text: str) -> list[str]:
    """Return list of slang terms found in text."""
    found = []
    for pattern in SLANG_PATTERNS:
        if pattern.lower() in text.lower():
            found.append(pattern)
    return found


def split_by_markers(content: str) -> list[str]:
    """Split content by section markers, preserving the markers."""
    # Find all marker positions
    positions = [m.start() for m in SECTION_MARKERS.finditer(content)]
    if not positions:
        return [content]

    # Add end position
    positions.append(len(content))

    sections = []
    for i in range(len(positions) - 1):
        section = content[positions[i]:positions[i + 1]].strip()
        if section:
            sections.append(section)
    return sections


def hard_split(text: str, limit: int) -> list[str]:
    """Hard-split a long section by lines, then by characters if needed."""
    lines = text.split('\n')
    segments = []
    current = ''
    for line in lines:
        if count_chars(current) + count_chars(line) + 1 <= limit:
            current = (current + '\n' + line) if current else line
        else:
            if current:
                segments.append(current)
            # If single line exceeds limit, hard-split by chars
            if count_chars(line) > limit:
                for i in range(0, len(line), limit):
                    segments.append(line[i:i + limit])
                current = ''
            else:
                current = line
    if current:
        segments.append(current)
    return segments


def segment_report(content: str, channel: str) -> list[str]:
    """Split a long report into channel-appropriate segments."""
    limit = CHANNEL_LIMITS.get(channel, 500)

    if count_chars(content) <= limit:
        return [content]

    sections = split_by_markers(content)

    # Greedy pack: combine sections until adding next would exceed limit
    segments = []
    current = ''
    for section in sections:
        if count_chars(current) + count_chars(section) + 2 <= limit:
            current = (current + '\n\n' + section) if current else section
        else:
            if current:
                segments.append(current)
            if count_chars(section) > limit:
                segments.extend(hard_split(section, limit))
                current = ''
            else:
                current = section
    if current:
        segments.append(current)

    return segments


def main():
    parser = argparse.ArgumentParser(description='IM segment writer with self-check')
    parser.add_argument('input', help='Input markdown file')
    parser.add_argument('--channel', choices=list(CHANNEL_LIMITS.keys()),
                        default='feishu-group', help='Output channel (default: feishu-group)')
    parser.add_argument('--outdir', default='/tmp/cron_msg',
                        help='Output directory (default: /tmp/cron_msg)')
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f'ERROR: Input file not found: {args.input}', file=sys.stderr)
        sys.exit(2)

    with open(args.input, encoding='utf-8') as f:
        content = f.read()

    os.makedirs(args.outdir, exist_ok=True)

    # Pre-scan for blocked content
    blocked_emoji = scan_blocked_emoji(content)
    slang = scan_slang(content)
    if blocked_emoji:
        print(f'⚠️  BLOCKED EMOJI FOUND: {blocked_emoji}', file=sys.stderr)
        print(f'   These contain Variation Selector-16 and will be blocked by security scanner.', file=sys.stderr)
        print(f'   Replace with plain emoji: 🟥 🟧 🟨 🟩 🟦 🟪 🔥 📊 📋 📅', file=sys.stderr)
    if slang:
        print(f'⚠️  SLANG FOUND: {slang}', file=sys.stderr)
        print(f'   Replace with plain business terms.', file=sys.stderr)

    # Segment
    segments = segment_report(content, args.channel)
    limit = CHANNEL_LIMITS[args.channel]

    # Write + verify each segment
    print(f'Channel: {args.channel} (limit: {limit} chars)')
    print(f'Total segments: {len(segments)}')
    print(f'Total chars: {sum(count_chars(s) for s in segments)}')
    print()
    print(f'{"Seg":<5} {"Chars":<8} {"Status":<8} Preview')
    print('-' * 80)

    all_ok = True
    for i, seg in enumerate(segments, 1):
        char_count = count_chars(seg)
        status = '✅ OK' if char_count <= limit else '❌ OVER'
        if char_count > limit:
            all_ok = False
        preview = seg[:50].replace('\n', ' ') + ('...' if len(seg) > 50 else '')
        print(f'{i:<5} {char_count:<8} {status:<8} {preview}')

        outpath = Path(args.outdir) / f'seg{i}.md'
        with open(outpath, 'w', encoding='utf-8') as f:
            f.write(seg)

    print()
    if all_ok:
        print(f'✅ ALL SEGMENTS PASS — ready for delivery')
        print(f'   Files written to: {args.outdir}/seg1.md ... seg{len(segments)}.md')
        sys.exit(0)
    else:
        print(f'❌ SOME SEGMENTS OVER LIMIT — trim before delivery')
        sys.exit(1)


if __name__ == '__main__':
    main()
