@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo Build the frontend first. See README.md.
  exit /b 1
)
cd backend
echo Open http://127.0.0.1:8765/app/ after startup. Use Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765
