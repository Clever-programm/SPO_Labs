// Экспортируемая функция DLL лабораторной работы № 6.
// Класс строки: 1 — идентификатор, 2 — целое число, 3 — произвольная строка.

#pragma once

#ifndef WINVER
#define WINVER 0x0601
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#include <windows.h>

#ifdef SPO_LR6_DLL_EXPORTS
#define SPO_LR6_API extern "C" __declspec(dllexport)
#else
#define SPO_LR6_API extern "C" __declspec(dllimport)
#endif

SPO_LR6_API int ClassifyString(const wchar_t* text);
