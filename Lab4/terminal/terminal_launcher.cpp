#include <windows.h>
#include <cstdio>
#include <string>

struct Scenario {
    const wchar_t* executable;
    const wchar_t* arguments;
    const wchar_t* title;
};

int wmain()
{
    wchar_t modulePath[MAX_PATH];
    GetModuleFileNameW(NULL, modulePath, MAX_PATH);
    std::wstring path(modulePath);
    const size_t slash = path.find_last_of(L"\\/");
    const std::wstring directory = path.substr(0, slash + 1);
    const std::wstring name = path.substr(slash + 1);

    Scenario scenario{};
    if (name == L"mutex_sync.exe")
        scenario = {L"SPO_Lr4_Mutex.exe", L"1 1", L"Lab4 - Mutex - synchronization ON"};
    else if (name == L"mutex_no_sync.exe")
        scenario = {L"SPO_Lr4_Mutex.exe", L"0 1", L"Lab4 - Mutex - synchronization OFF"};
    else if (name == L"event_sync.exe")
        scenario = {L"SPO_Lr4_Event.exe", L"1 1", L"Lab4 - Manual-reset events - synchronization ON"};
    else if (name == L"event_no_sync.exe")
        scenario = {L"SPO_Lr4_Event.exe", L"0 1", L"Lab4 - Manual-reset events - synchronization OFF"};
    else if (name == L"deadlock.exe")
        scenario = {L"SPO_Lr4_Deadlock.exe", L"", L"Lab4 - Deadlock - manual-reset events"};
    else
        return 1;

    SetConsoleTitleW(scenario.title);
    HANDLE console = GetStdHandle(STD_OUTPUT_HANDLE);
    CONSOLE_SCREEN_BUFFER_INFO info{};
    if (GetConsoleScreenBufferInfo(console, &info))
    {
        SMALL_RECT initial = {0, 0, 80, 20};
        SetConsoleWindowInfo(console, TRUE, &initial);
        COORD size = {105, 34};
        SetConsoleScreenBufferSize(console, size);
        SMALL_RECT window = {0, 0, 104, 33};
        SetConsoleWindowInfo(console, TRUE, &window);
    }

    const std::wstring target = directory + L"..\\x64\\Release\\" + scenario.executable;
    std::wstring command = L"\"" + target + L"\"";
    if (*scenario.arguments)
        command += L" " + std::wstring(scenario.arguments);

    printf_s("Command: %ls %ls\n\n", scenario.executable, scenario.arguments);
    fflush(stdout);

    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process{};
    BOOL created = CreateProcessW(NULL, command.data(), NULL, NULL, TRUE,
                                  0, NULL, NULL, &startup, &process);
    if (!created)
    {
        printf_s("CreateProcess failed; error=%lu\n", GetLastError());
        Sleep(180000);
        return 1;
    }

    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD exitCode = 0;
    GetExitCodeProcess(process.hProcess, &exitCode);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    printf_s("\nExit code: %lu\n", exitCode);
    printf_s("Process finished. The window will close automatically.\n");
    fflush(stdout);
    Sleep(180000);
    return 0;
}
