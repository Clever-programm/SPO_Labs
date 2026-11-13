@echo off
chcp 65001 >nul
title Lab4 - Deadlock - manual-reset events
mode con: cols=105 lines=20
color 0F
cd /d "C:\Users\Cleverok\Documents\SamGTU\СПО\Lab4\x64\Release"
echo Command: SPO_Lr4_Deadlock.exe
echo.
SPO_Lr4_Deadlock.exe
echo.
echo Exit code: %ERRORLEVEL% (expected timeout)
echo Process finished. The window will close automatically.
timeout /t 180 /nobreak >nul
