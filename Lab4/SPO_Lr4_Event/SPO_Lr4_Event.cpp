// Лабораторная работа № 4. Средства синхронизации потоков.
// Бригада № 10: события с ручным сбросом.

#include <windows.h>
#include <cstdio>
#include <cstdlib>

int global = 100;
DWORD Tid1, Tid2;
HANDLE hT1, hT2;
HANDLE hTurn1, hTurn2;
bool syncEnabled = true;
bool sleepEnabled = true;

DWORD WINAPI ThreadProc1(LPVOID lpParameter)
{
    int i, j;
    for (j = 1; j <= 12; j++)
    {
        if (syncEnabled)
        {
            WaitForSingleObject(hTurn1, INFINITE);
            ResetEvent(hTurn1);
        }
        // Начало критического участка
        i = global;
        i++;
        if (sleepEnabled)
            Sleep(1);
        global = i;
        // Конец критического участка
        printf_s("1 th; %d; %d\n", i, j);
        if (syncEnabled)
            SetEvent(hTurn2);
    }
    return 0;
}

DWORD WINAPI ThreadProc2(LPVOID lpParameter)
{
    int i, j;
    for (j = 1; j <= 12; j++)
    {
        if (syncEnabled)
        {
            WaitForSingleObject(hTurn2, INFINITE);
            ResetEvent(hTurn2);
        }
        // Начало критического участка
        i = global;
        i++;
        if (sleepEnabled)
            Sleep(1);
        global = i;
        // Конец критического участка
        printf_s("2 th; %d; %d\n", i, j);
        if (syncEnabled)
            SetEvent(hTurn1);
    }
    return 0;
}

int main(int argc, char* argv[])
{
    // Аргументы: 1/0 — синхронизация, 1/0 — задержка Sleep(1).
    syncEnabled = argc > 1 ? atoi(argv[1]) != 0 : true;
    sleepEnabled = argc > 2 ? atoi(argv[2]) != 0 : true;
    printf_s("MODE=manual-reset event; sync=%d; sleep=%d\n", syncEnabled, sleepEnabled);

    HANDLE msh[2];
    // Первый поток может войти первым; второй ждет своего события.
    hTurn1 = CreateEvent(NULL, TRUE, TRUE, NULL);
    hTurn2 = CreateEvent(NULL, TRUE, FALSE, NULL);
    hT1 = CreateThread(NULL, 0, &ThreadProc1, NULL, 0, &Tid1);
    hT2 = CreateThread(NULL, 0, &ThreadProc2, NULL, 0, &Tid2);
    if (hTurn1 == NULL || hTurn2 == NULL || hT1 == NULL || hT2 == NULL)
    {
        printf_s("Create failed; error=%lu\n", GetLastError());
        return 1;
    }
    msh[0] = hT1;
    msh[1] = hT2;

    DWORD result = WaitForMultipleObjects(2, msh, TRUE, 1000);
    if (result == WAIT_TIMEOUT)
        printf_s("Over time\n");
    printf_s("global=%d\n", global);

    CloseHandle(hT1);
    CloseHandle(hT2);
    CloseHandle(hTurn1);
    CloseHandle(hTurn2);
    return result == WAIT_TIMEOUT ? 2 : 0;
}
