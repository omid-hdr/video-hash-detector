@echo off
cd /d "%~dp0"
echo Starting Video Hash Detector on http://127.0.0.1:8080/
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload
pause
