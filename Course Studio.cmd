@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where uv >nul 2>&1
if errorlevel 1 (
  echo Install uv from https://docs.astral.sh/uv/ and reopen Course Studio.
  pause
  exit /b 1
)
echo Preparing Course Studio. The first launch downloads Python dependencies.
uv run --locked --no-dev --extra factory --extra classroom course-kit studio --edit
if errorlevel 1 (
  echo Studio could not start. Check the message above.
  pause
  exit /b 1
)
