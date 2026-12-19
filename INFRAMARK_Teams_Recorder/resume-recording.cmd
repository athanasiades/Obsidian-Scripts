@echo off
py -3.14 "%~dp0teams_call_recorder.py" resume
timeout /t 3 >nul
