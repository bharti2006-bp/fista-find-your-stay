@echo off
cd /d "%~dp0"
set /p EMAIL=Signup wali email likhein: 
py -m flask --app app make-admin %EMAIL%
pause
