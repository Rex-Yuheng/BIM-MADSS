@echo off
setlocal
"%~dp0standalone_runtime_r1\venv\Scripts\python.exe" -I -B -X utf8 "%~dp0standalone_r1\public_entry.py" manage-project
exit /b %errorlevel%
