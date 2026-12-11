// Лабораторная работа № 6. Динамически загружаемая библиотека.
// Индивидуальное задание бригад № 9 и № 10: класс строки s.
// 1 — идентификатор, 2 — целое число, 3 — произвольная строка.

#include "Classify.h"

namespace
{
    bool IsLetter(wchar_t ch)
    {
        if ((ch >= L'A' && ch <= L'Z') || (ch >= L'a' && ch <= L'z'))
            return true;
        if ((ch >= L'А' && ch <= L'я') || ch == L'Ё' || ch == L'ё')
            return true;
        return false;
    }

    bool IsDigit(wchar_t ch)
    {
        return ch >= L'0' && ch <= L'9';
    }

    bool IsInteger(const wchar_t* text)
    {
        if (*text == L'+' || *text == L'-')
            ++text;
        if (*text == L'\0')
            return false;
        while (IsDigit(*text))
            ++text;
        return *text == L'\0';
    }

    bool IsIdentifier(const wchar_t* text)
    {
        if (!IsLetter(*text) && *text != L'_')
            return false;
        for (const wchar_t* cursor = text + 1; *cursor != L'\0'; ++cursor)
        {
            if (!IsLetter(*cursor) && !IsDigit(*cursor) && *cursor != L'_')
                return false;
        }
        return true;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH)
        DisableThreadLibraryCalls(instance);
    return TRUE;
}

SPO_LR6_API int ClassifyString(const wchar_t* text)
{
    if (text == NULL || text[0] == L'\0')
        return 3;
    if (IsInteger(text))
        return 2;
    if (IsIdentifier(text))
        return 1;
    return 3;
}
