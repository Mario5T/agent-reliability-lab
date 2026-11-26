@echo off
REM Local smoke test on Ollama: sets up the environment if needed, then runs a few cases.
REM Output is also written to results\ollama_smoke.log
cd /d "%~dp0"
if not exist .venv (
  echo First run: creating environment, this takes a few minutes...
  py -m venv .venv || goto :fail
  call .venv\Scripts\activate.bat || goto :fail
  python -m pip install --upgrade pip -q
  pip install -r requirements.txt || goto :fail
  pip install -r requirements-providers.txt
) else (
  call .venv\Scripts\activate.bat || goto :fail
  python -c "import langchain_ollama" 2>nul || pip install -r requirements-providers.txt
)
python -m scripts.ollama_smoke %*
echo.
echo Finished. Results are in results\ollama_smoke.log
pause
exit /b 0
:fail
echo Setup failed. >> results\ollama_smoke.log
echo Setup failed.
pause
exit /b 1
