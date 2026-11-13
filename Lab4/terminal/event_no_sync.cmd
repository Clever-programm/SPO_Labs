@echo off
chcp 65001 >nul
title Lab4 - Manual-reset events - synchronization OFF
mode con: cols=105 lines=34
color 0F
cd /d "C:\Users\Cleverok\Documents\SamGTU\СПО\Lab4\x64\Release"
echo Command: SPO_Lr4_Event.exe 0 1
echo.
SPO_Lr4_Event.exe 0 1
echo.
echo Process finished. The window will close automatically.
timeout /t 180 /nobreak >nul
