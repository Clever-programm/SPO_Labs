@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 >nul
if errorlevel 1 exit /b 1
cl.exe /nologo /std:c++17 /EHsc /O2 /utf-8 terminal_launcher.cpp /Fe:terminal_launcher.exe
if errorlevel 1 exit /b 1
copy /y terminal_launcher.exe mutex_sync.exe >nul
copy /y terminal_launcher.exe mutex_no_sync.exe >nul
copy /y terminal_launcher.exe event_sync.exe >nul
copy /y terminal_launcher.exe event_no_sync.exe >nul
copy /y terminal_launcher.exe deadlock.exe >nul
