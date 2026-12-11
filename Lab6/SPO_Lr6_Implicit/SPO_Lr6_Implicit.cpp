// Лабораторная работа № 6. Неявная компоновка DLL.
// Бригада № 10. Класс строки берется из SPO_Lr6_Dll.dll.

#include "Classify.h"
#include "Samples.h"

int main()
{
    PrintHeader(L"SPO_Lr6_Implicit", L"неявная компоновка");

    HMODULE module = GetModuleHandleW(L"SPO_Lr6_Dll.dll");
    if (module == NULL)
    {
        Printf(L"GetModuleHandle не нашла SPO_Lr6_Dll.dll, код %lu.\n", GetLastError());
        return 1;
    }
    PrintModule(module);
    Printf(L"\n");

    const std::vector<std::wstring> lines = CollectSamples();
    if (lines.empty())
    {
        Printf(L"Нет строк для классификации.\n");
        PauseIfConsole();
        return 1;
    }

    PrintSamples(ClassifyString, lines);
    PauseIfConsole();
    return 0;
}
