#!/usr/bin/env bash
# Checks what the renderer needs and installs only what is missing. Prints the Python to use.
# Works on Linux, macOS and Windows (Git Bash, which Claude Code uses there).
cd "$(dirname "$0")"
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  case "$(uname)" in Darwin) c="brew install ffmpeg";; MINGW*|MSYS*|CYGWIN*) c="winget install Gyan.FFmpeg   (then restart VS Code)";; *) c="apt-get install -y ffmpeg";; esac
  echo "MISSING: ffmpeg. Run: $c"; exit 1
fi
check() { "$1" - <<'P'
import sys; sys.path.insert(0, ".")
import cv2, numpy, resvg_py, uharfbuzz
import engine, prepare; prepare.Matte(); engine.word("ক্ষুদ্র", "hero", 90, (255, 255, 255))
P
}
VENV="$HOME/.bangla-reel/venv"; VPY="$VENV/bin/python"
case "$(uname)" in MINGW*|MSYS*|CYGWIN*) VPY="$VENV/Scripts/python.exe";; esac
for PY in python3 python "$VPY"; do
  P="$(command -v "$PY" 2>/dev/null)" && check "$P" 2>/dev/null && { echo "ready. python: $P"; exit 0; }
done
for PY in python3 python py; do "$PY" -c "import sys; sys.exit(sys.version_info < (3, 10))" >/dev/null 2>&1 && { BASE="$PY"; break; }; done
[ -n "$BASE" ] || { echo "MISSING: Python 3.10 or newer (python.org)"; exit 1; }
echo "installing Python packages into ~/.bangla-reel (once)..."
"$BASE" -m venv "$VENV" && "$VPY" -m pip install -q --disable-pip-version-check -r ../requirements.txt
check "$VPY" && echo "ready. python: $VPY" || { echo "SETUP FAILED: see the error above"; exit 1; }
