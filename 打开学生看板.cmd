@echo off
setlocal
chcp 65001 >nul
set "KDOCS_SETUP=%~dp0scripts\setup-kdocs.ps1"
powershell.exe -NoProfile -Command "& ([scriptblock]::Create([IO.File]::ReadAllText($env:KDOCS_SETUP, [Text.Encoding]::UTF8))) -Install -Connect -SkillScriptDirectory (Split-Path -Parent $env:KDOCS_SETUP)"
if errorlevel 1 goto failed
echo 看板运行期间请保留此窗口，关闭窗口可停止服务。
python -B -X utf8 "%~dp0scripts\dashboard.py" --serve --open
if not errorlevel 1 exit /b 0
:failed
echo 请检查 Python 3、Git Bash 和 WPS 授权。
pause
exit /b 1
