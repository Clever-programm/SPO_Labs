// Вывод лабораторной работы № 6.
// В консоли пишем Unicode, при перенаправлении вывода — UTF-8.

#pragma once

#ifndef WINVER
#define WINVER 0x0601
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#include <windows.h>

#include <cstdarg>
#include <cstdio>
#include <string>

inline void Print(const std::wstring& text)
{
    HANDLE handle = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD written = 0;
    if (GetFileType(handle) == FILE_TYPE_CHAR)
    {
        WriteConsoleW(handle, text.c_str(), static_cast<DWORD>(text.size()), &written, NULL);
        return;
    }

    if (text.empty())
        return;

    int bytes = WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()),
        NULL, 0, NULL, NULL);
    if (bytes <= 0)
        return;

    std::string utf8(static_cast<size_t>(bytes), '\0');
    WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()),
        utf8.data(), bytes, NULL, NULL);
    fwrite(utf8.data(), 1, utf8.size(), stdout);
    fflush(stdout);
}

inline void Printf(const wchar_t* format, ...)
{
    wchar_t buffer[4096];
    va_list args;
    va_start(args, format);
    int count = vswprintf(buffer, sizeof(buffer) / sizeof(buffer[0]), format, args);
    va_end(args);
    if (count < 0)
        buffer[(sizeof(buffer) / sizeof(buffer[0])) - 1] = L'\0';
    Print(buffer);
}
