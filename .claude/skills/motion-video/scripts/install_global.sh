#!/usr/bin/env bash
# Pasang skill motion-video secara GLOBAL (semua proyek di komputer ini): ~/.claude/skills/motion-video
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}/motion-video"
mkdir -p "$(dirname "$DST")"
rm -rf "$DST"
cp -r "$SRC" "$DST"
find "$DST" -name __pycache__ -type d -prune -exec rm -rf {} +
echo "terpasang → $DST"
python3 "$DST/scripts/build.py" doctor . || echo "(lengkapi alat yang bertanda ✗ di atas)"
