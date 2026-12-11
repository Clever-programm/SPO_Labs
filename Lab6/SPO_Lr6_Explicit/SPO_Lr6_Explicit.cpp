// Лабораторная работа № 6. Явная компоновка DLL.
// Бригада № 10. Библиотека загружается LoadLibrary, функция — GetProcAddress.

#include "Samples.h"

int main()
{
    PrintHeader(L"SPO_Lr6_Explicit", L"явная компоновка");

    HMODULE module = LoadLibraryW(L"SPO_Lr6_Dll.dll");
    if (module == NULL)
    {
        Printf(L"LoadLibrary(\"SPO_Lr6_Dll.dll\") не выполнилась, код ошибки %lu.\n", GetLastError());
        PauseIfConsole();
        return 1;
    }

    Printf(L"LoadLibrary выполнилась успешно.\n");
    PrintModule(module);

    ClassifyFn function = reinterpret_cast<ClassifyFn>(GetProcAddress(module, "ClassifyString"));
    if (function == NULL)
    {
        Printf(L"GetProcAddress(\"ClassifyString\") не выполнилась, код ошибки %lu.\n", GetLastError());
        FreeLibrary(module);
        PauseIfConsole();
        return 1;
    }
    Printf(L"GetProcAddress(\"ClassifyString\") выполнилась успешно.\n\n");

    const std::vector<std::wstring> lines = CollectSamples();
    if (lines.empty())
    {
        Printf(L"Нет строк для классификации.\n");
        FreeLibrary(module);
        PauseIfConsole();
        return 1;
    }

    PrintSamples(function, lines);
    if (FreeLibrary(module))
        Printf(L"FreeLibrary выполнилась успешно.\n");
    else
        Printf(L"FreeLibrary не выполнилась, код ошибки %lu.\n", GetLastError());

    PauseIfConsole();
    return 0;
}
