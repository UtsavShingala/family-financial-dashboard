@echo off
rem Watchdog for the API: start it when nothing listens on 8210, check again every 10 s.
cd /d "C:\PROJECTS\family-financial-dashboard"
:loop
netstat -ano | findstr /r /c:":8210 .*LISTENING" >nul
if errorlevel 1 "C:\Users\259473\.local\bin\uv.exe" run --no-sync financial-dashboard serve >> "C:\PROJECTS\family-financial-dashboard\data\logs\api.log" 2>&1
timeout /t 10 /nobreak >nul
goto loop
