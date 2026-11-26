@echo off
REM Full study on a local Ollama model. Resumable: close it any time, double-click again to continue.
REM Default model qwen2.5:7b. Other model: run_study.bat ollama:<name>
cd /d "%~dp0"
if not exist .venv (
  echo Run setup.bat or ollama_smoke.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set MODEL=%1
if "%MODEL%"=="" set MODEL=ollama:qwen2.5:7b
echo Running the full study on %MODEL%. Progress: results\study.log
echo Pass 1 (pilot, about 1 hour) runs every step a few times and writes docs\results_*_pilot.md.
echo Pass 2 then tops up to the full plan. Stopping after pass 1 is fine.
echo Keep the laptop plugged in and awake. You can close this window and re-run later.
python -m scripts.run_study --model %MODEL%
echo.
echo Window can be closed. Re-run run_study.bat to continue if it stopped early.
pause
