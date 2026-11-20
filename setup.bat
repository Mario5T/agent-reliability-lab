@echo off
REM One-time setup for agent-reliability-lab. Double-click, or run "setup.bat" from this folder.
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.10+ from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during install. Then run this again.
  pause
  exit /b 1
)

py -c "import sys; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 (
  echo Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)

if not exist .venv (
  echo Creating virtual environment...
  py -m venv .venv || goto :fail
)

echo Installing packages...
call .venv\Scripts\activate.bat || goto :fail
python -m pip install --upgrade pip -q
pip install -r requirements.txt || goto :fail
echo Installing optional model providers (Gemini, Groq, Ollama)...
pip install -r requirements-providers.txt || echo WARNING: some optional providers failed to install. OpenAI and OpenRouter still work.

if not exist .env (
  copy .env.example .env >nul
  echo Created .env - open it in Notepad and paste your API key.
)

echo.
echo Running offline tests...
python -m pytest -q || goto :fail

echo.
echo Setup done. Tests passed.
pause
exit /b 0

:fail
echo.
echo Something failed. Copy everything above and paste it to Claude.
pause
exit /b 1
