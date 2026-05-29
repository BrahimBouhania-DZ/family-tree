@echo off
chcp 65001 >nul
title تطبيق سُلالة - شجرة العائلة
echo ===================================================
echo   جاري تشغيل تطبيق "سُلالة" محلياً على جهازك...
echo   الرجاء عدم إغلاق هذه النافذة السوداء أثناء استخدام التطبيق.
echo   لإغلاق التطبيق، قم بإغلاق هذه النافذة.
echo ===================================================

REM Start default browser in background after 3 seconds
start /b cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8000"

REM Run FastAPI server using the venv python
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
