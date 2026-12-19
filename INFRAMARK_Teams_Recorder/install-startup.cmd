@echo off
rem Starts the Teams Call Recorder now and at every logon (shortcut in your Startup folder; no admin needed).
set "HERE=%~dp0"
set "SU=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
> "%SU%\Teams Call Recorder.cmd" echo @start "" pyw -3.14 "%HERE%teams_call_recorder.py" watch
start "" pyw -3.14 "%HERE%teams_call_recorder.py" watch
echo Installed: "%SU%\Teams Call Recorder.cmd"
echo The recorder is running in the background. To remove it, delete that file.
pause
