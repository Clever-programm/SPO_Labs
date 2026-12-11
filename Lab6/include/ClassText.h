// Названия классов строки из таблицы 21 для бригад № 9 и № 10.

#pragma once

typedef int (*ClassifyFn)(const wchar_t* text);

inline const wchar_t* ClassTitle(int code)
{
    switch (code)
    {
    case 1: return L"идентификатор";
    case 2: return L"целое число";
    default: return L"произвольная строка";
    }
}
