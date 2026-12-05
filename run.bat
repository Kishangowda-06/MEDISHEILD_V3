@echo off
REM MedShield one-command start (Windows). Needs Python 3.10+.
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
echo Starting MedShield on http://localhost:8000  (Ctrl+C to stop)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
