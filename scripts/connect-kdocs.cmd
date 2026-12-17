@echo off
set "KDOCS_SETUP=%~dp0setup-kdocs.ps1"
powershell.exe -NoProfile -Command "& ([scriptblock]::Create([IO.File]::ReadAllText($env:KDOCS_SETUP, [Text.Encoding]::UTF8))) -Install -Connect -SkillScriptDirectory (Split-Path -Parent $env:KDOCS_SETUP)"
set "RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %RESULT%
