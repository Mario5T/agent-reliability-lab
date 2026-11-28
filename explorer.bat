@echo off
REM Build and open the results explorer (one HTML page over your run files).
REM   explorer.bat                 -> ollama:qwen2.5:7b (the study model)
REM   explorer.bat ollama:<name>   -> another model's runs
REM   explorer.bat demo            -> records a fake-model study in seconds, then opens it
REM                                   (fake numbers mean nothing; only for seeing the page)
cd /d "%~dp0"
if not exist .venv (
  echo Run setup.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set MODEL=%1
if "%MODEL%"=="" set MODEL=ollama:qwen2.5:7b
if /i "%MODEL%"=="demo" (
  set MODEL=fake:noisy
  python -m scripts.run_study --model fake:noisy --workers 4 --no-pilot
)
python -m scripts.explorer --model %MODEL% || goto :fail
set SAFE=%MODEL::=_%
set SAFE=%SAFE:/=_%
start "" "docs\explorer_%SAFE%.html"
exit /b 0
:fail
echo Building the explorer failed.
pause
exit /b 1
