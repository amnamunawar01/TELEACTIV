@echo off
cd /d "%~dp0"
echo Starting TeleACTIV FastAPI Backend on http://127.0.0.1:8001 ...
set PYTHONPATH=%~dp0backend
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
pause
