@echo off
rem Watchdog for the website: production build if rebuild_site.ps1 made one, else the dev server.
cd /d "C:\PROJECTS\family-financial-dashboard\web"
:loop
netstat -ano | findstr /r /c:":3210 .*LISTENING" >nul
if not errorlevel 1 goto wait
if exist ".next\PROD_READY" (
  call "C:\Program Files\Node.js\npm.cmd" run start >> "C:\PROJECTS\family-financial-dashboard\data\logs\web.log" 2>&1
) else (
  call "C:\Program Files\Node.js\npm.cmd" run dev >> "C:\PROJECTS\family-financial-dashboard\data\logs\web.log" 2>&1
)
:wait
timeout /t 10 /nobreak >nul
goto loop
