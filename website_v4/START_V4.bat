@echo off
cd /d "%~dp0"
"%~dp0..\..\gpsenv\Scripts\python.exe" -m uvicorn v4_server:app --host 127.0.0.1 --port 8004
pause
