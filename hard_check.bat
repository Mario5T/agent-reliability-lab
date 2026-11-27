@echo off
REM 5-10 minute check of the hard cases on local Ollama, before the pilot pass.
REM Output: results\ollama_smoke.log (send it to Claude to read).
cd /d "%~dp0"
if not exist .venv (
  echo Run setup.bat or ollama_smoke.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set MODEL=%1
if "%MODEL%"=="" set MODEL=qwen2.5:7b
python -m scripts.ollama_smoke --model %MODEL% --hard
echo.
echo Finished. Results are in results\ollama_smoke.log
pause
