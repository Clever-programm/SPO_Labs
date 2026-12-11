// Общий разбор списка строк и печать результата классификации.

#pragma once

#include "ClassText.h"
#include "Console.h"

#include <conio.h>
#include <string>
#include <vector>

inline std::wstring Utf8ToWide(const std::string& utf8)
{
    if (utf8.empty())
        return L"";

    int count = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
        utf8.data(), static_cast<int>(utf8.size()), NULL, 0);
    if (count <= 0)
    {
        count = MultiByteToWideChar(CP_UTF8, 0,
            utf8.data(), static_cast<int>(utf8.size()), NULL, 0);
    }
    if (count <= 0)
        return L"";

    std::wstring wide(static_cast<size_t>(count), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()),
        wide.data(), count);
    return wide;
}

inline std::vector<std::wstring> SplitLines(const std::wstring& text)
{
    std::vector<std::wstring> lines;
    std::wstring line;
    for (wchar_t ch : text)
    {
        if (ch == L'\r')
            continue;
        if (ch == L'\n')
        {
            lines.push_back(line);
            line.clear();
            continue;
        }
        line.push_back(ch);
    }
    if (!line.empty())
        lines.push_back(line);
    return lines;
}

inline bool ReadUtf8File(const std::wstring& path, std::vector<std::wstring>& lines)
{
    HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, NULL,
        OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE)
        return false;

    std::string bytes;
    char buffer[4096];
    DWORD read = 0;
    while (ReadFile(file, buffer, sizeof(buffer), &read, NULL) && read > 0)
        bytes.append(buffer, buffer + read);
    CloseHandle(file);

    if (bytes.size() >= 3 &&
        static_cast<unsigned char>(bytes[0]) == 0xEF &&
        static_cast<unsigned char>(bytes[1]) == 0xBB &&
        static_cast<unsigned char>(bytes[2]) == 0xBF)
    {
        bytes.erase(0, 3);
    }

    lines = SplitLines(Utf8ToWide(bytes));
    return true;
}

inline std::vector<std::wstring> ReadConsoleLines()
{
    std::vector<std::wstring> lines;
    HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
    if (GetFileType(input) == FILE_TYPE_CHAR)
    {
        Printf(L"Введите строки. Пустая строка завершает ввод.\n");
        for (;;)
        {
            wchar_t buffer[1024];
            DWORD read = 0;
            if (!ReadConsoleW(input, buffer, 1023, &read, NULL))
                break;
            std::wstring line(buffer, buffer + read);
            while (!line.empty() && (line.back() == L'\n' || line.back() == L'\r'))
                line.pop_back();
            if (line.empty())
                break;
            lines.push_back(line);
        }
        return lines;
    }

    std::string bytes;
    char buffer[4096];
    size_t read = 0;
    while ((read = fread(buffer, 1, sizeof(buffer), stdin)) > 0)
        bytes.append(buffer, buffer + read);
    return SplitLines(Utf8ToWide(bytes));
}

inline std::vector<std::wstring> CollectSamples()
{
    int argc = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    std::vector<std::wstring> lines;

    if (argc >= 2 && argv[1][0] == L'@')
    {
        if (!ReadUtf8File(argv[1] + 1, lines))
            Printf(L"Не удалось прочитать файл %ls, код %lu\n", argv[1] + 1, GetLastError());
    }
    else if (argc >= 2)
    {
        for (int i = 1; i < argc; ++i)
            lines.emplace_back(argv[i]);
    }
    else
    {
        lines = ReadConsoleLines();
    }

    if (argv != NULL)
        LocalFree(argv);
    return lines;
}

inline void PrintHeader(const wchar_t* app, const wchar_t* mode)
{
    Printf(L"Лабораторная работа №6. Динамически загружаемые библиотеки\n");
    Printf(L"Бригада №10. Приложение %ls\n", app);
    Printf(L"Способ подключения: %ls\n", mode);
}

inline void PrintModule(HMODULE module)
{
    wchar_t path[MAX_PATH];
    DWORD length = GetModuleFileNameW(module, path, MAX_PATH);
    const wchar_t* name = L"SPO_Lr6_Dll.dll";
    if (length > 0)
    {
        name = path;
        for (const wchar_t* cursor = path; *cursor != L'\0'; ++cursor)
        {
            if (*cursor == L'\\' || *cursor == L'/')
                name = cursor + 1;
        }
    }
    Printf(L"Файл DLL: %ls\n", name);
    Printf(L"Базовый адрес: %016llX\n",
        static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(module)));
}

inline void PrintSamples(ClassifyFn function, const std::vector<std::wstring>& lines)
{
    Printf(L"Правило: 1 — идентификатор; 2 — целое число; 3 — произвольная строка.\n\n");
    for (const std::wstring& line : lines)
    {
        const wchar_t* shown = line.empty() ? L"(пустая строка)" : line.c_str();
        int code = function(line.c_str());
        Printf(L"«%ls» — класс %d, %ls\n", shown, code, ClassTitle(code));
    }
    Printf(L"\nПроверено строк: %d\n", static_cast<int>(lines.size()));
}

inline void PauseIfConsole()
{
    if (GetFileType(GetStdHandle(STD_INPUT_HANDLE)) == FILE_TYPE_CHAR)
    {
        Printf(L"\nНажмите любую клавишу для выхода...");
        _getch();
    }
}
