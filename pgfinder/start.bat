@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt || goto :err
start "" http://127.0.0.1:5000
py app.py
:err
pause
