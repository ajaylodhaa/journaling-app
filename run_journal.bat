@echo off
cd /d "%~dp0"
set SECRET_KEY=mindful-journal-secret-2026
set FLASK_DEBUG=false
python app.py
pause