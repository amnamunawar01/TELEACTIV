@echo off
cd /d "%~dp0"
echo === TeleACTIV Windows Setup ===
if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
)
echo Installing backend and ML Python packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt

echo Installing frontend Node packages...
cd frontend
call npm install
cd ..

if not exist ".env" (
    copy .env.example .env
    echo Created .env from .env.example - please open .env and add your Supabase and Gemini keys.
)
echo Setup complete!
pause
