#!/usr/bin/env bash
# Installs (or updates) the bangla-reel skill for Claude Code, in the terminal and in VS Code.
set -e
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"; TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
curl -fsSL "https://github.com/ehealthcaresolutionsbd/video/archive/refs/heads/main.tar.gz" | tar -xz -C "$TMP"
SRC="$(ls -d "$TMP"/*/skills/bangla-reel)"; [ -f "$SRC/SKILL.md" ] || { echo "download failed"; exit 1; }
mkdir -p "$DEST"; rm -rf "$DEST/bangla-reel"; cp -R "$SRC" "$DEST/bangla-reel"
echo "Installed to $DEST/bangla-reel"
for c in ffmpeg python3; do command -v $c >/dev/null || echo "Still needed: $c"; done
echo "Start a new Claude Code chat and write: bangla-reel skill diye video ta edit kore dao"
