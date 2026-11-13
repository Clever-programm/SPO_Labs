// Лабораторная работа № 4. Средства синхронизации потоков.
// Бригада № 10: тупик двух потоков на событиях с ручным сбросом.

#include <windows.h>
#include <cstdio>

DWORD Tid1, Tid2;
HANDLE hResource1, hResource2;

void Acquire(HANDLE hResource)
{
    WaitForSingleObject(hResource, INFINITE);
    ResetEvent(hResource);
}

void Release(HANDLE hResource)
{
    SetEvent(hResource);
}

DWORD WINAPI ThreadProc1(LPVOID lpParameter)
{
    Acquire(hResource1);
    printf_s("Thread 1 acquired resource 1\n");
    Sleep(100);
    printf_s("Thread 1 waits for resource 2\n");
    Acquire(hResource2);

    // Эти строки не будут достигнуты при тупике.
    Release(hResource2);
    Release(hResource1);
    return 0;
}

DWORD WINAPI ThreadProc2(LPVOID lpParameter)
{
    Acquire(hResource2);
    printf_s("Thread 2 acquired resource 2\n");
    Sleep(100);
    printf_s("Thread 2 waits for resource 1\n");
    Acquire(hResource1);

    // Эти строки не будут достигнуты при тупике.
    Release(hResource1);
    Release(hResource2);
    return 0;
}

int main()
{
    // Каждый ресурс представлен событием с ручным сбросом.
    // Сигнальное состояние означает, что ресурс свободен.
    hResource1 = CreateEvent(NULL, TRUE, TRUE, NULL);
    hResource2 = CreateEvent(NULL, TRUE, TRUE, NULL);
    HANDLE hT1 = CreateThread(NULL, 0, &ThreadProc1, NULL, 0, &Tid1);
    HANDLE hT2 = CreateThread(NULL, 0, &ThreadProc2, NULL, 0, &Tid2);
    if (hResource1 == NULL || hResource2 == NULL || hT1 == NULL || hT2 == NULL)
    {
        printf_s("Create failed; error=%lu\n", GetLastError());
        return 1;
    }

    HANDLE threads[2] = { hT1, hT2 };
    DWORD result = WaitForMultipleObjects(2, threads, TRUE, 1000);
    if (result == WAIT_TIMEOUT)
        printf_s("Over time\n");
    else
        printf_s("Threads completed; error=%lu\n", GetLastError());

    // Выход из main завершает только тестовый процесс и оба его потока.
    CloseHandle(hT1);
    CloseHandle(hT2);
    CloseHandle(hResource1);
    CloseHandle(hResource2);
    return result == WAIT_TIMEOUT ? 2 : 0;
}
