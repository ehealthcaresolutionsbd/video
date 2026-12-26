# Installs (or updates) the bangla-reel skill for Claude Code on Windows, in the terminal and in VS Code.
$ErrorActionPreference = "Stop"
$base = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME ".claude" }
$dest = Join-Path $base "skills\bangla-reel"; $tmp = Join-Path ([IO.Path]::GetTempPath()) ("bangla-reel-" + [guid]::NewGuid())
New-Item -ItemType Directory -Force $tmp | Out-Null
try {
  Invoke-WebRequest -UseBasicParsing "https://github.com/ehealthcaresolutionsbd/video/raw/main/bangla-reel.zip" -OutFile "$tmp\s.zip"
  Expand-Archive "$tmp\s.zip" $tmp
  if (-not (Test-Path "$tmp\bangla-reel\SKILL.md")) { throw "download failed" }
  if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
  New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
  Copy-Item -Recurse "$tmp\bangla-reel" $dest
} finally { Remove-Item -Recurse -Force $tmp }
Write-Host "Installed to $dest"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Write-Host "Still needed: winget install Gyan.FFmpeg" }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Still needed: winget install Python.Python.3.12" }
Write-Host "Restart VS Code, open a new Claude Code chat and write: bangla-reel skill diye video ta edit kore dao"
