// Лабораторная работа № 5. Выделение виртуальной памяти.
// Индивидуальное задание бригады №10, приложение 1:
// гранулярность, диапазон адресов ВАП, общий объем физической памяти,
// количество и общий объем зарезервированных регионов процесса.

#include "MemoryUtil.h"

#include <conio.h>

namespace
{
    const int kSampleLimit = 15;

    void PrintReservedSamples()
    {
        SYSTEM_INFO info;
        GetSystemInfo(&info);

        unsigned char* address = static_cast<unsigned char*>(info.lpMinimumApplicationAddress);
        unsigned char* maxAddress = static_cast<unsigned char*>(info.lpMaximumApplicationAddress);
        int shown = 0;
        unsigned long long total = 0;

        Printf(L"\nЗарезервированные регионы (адрес, размер, начальная защита):\n");
        while (address <= maxAddress)
        {
            MEMORY_BASIC_INFORMATION region;
            if (VirtualQuery(address, &region, sizeof(region)) != sizeof(region) || region.RegionSize == 0)
                break;

            if (region.State == MEM_RESERVE)
            {
                total++;
                if (shown < kSampleLimit)
                {
                    Printf(L"Регион: адрес=%016llX; размер=%llu; защита=%ls\n",
                        static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(region.BaseAddress)),
                        static_cast<unsigned long long>(region.RegionSize),
                        ProtectName(region.AllocationProtect).c_str());
                    shown++;
                }
            }

            ULONG_PTR base = reinterpret_cast<ULONG_PTR>(region.BaseAddress);
            if (region.RegionSize > static_cast<SIZE_T>(~static_cast<ULONG_PTR>(0) - base))
                break;
            unsigned char* next = reinterpret_cast<unsigned char*>(base + region.RegionSize);
            if (next <= address)
                break;
            address = next;
        }

        if (total > static_cast<unsigned long long>(shown))
            Printf(L"Показаны первые %d из %llu зарезервированных регионов.\n", shown, total);
        else
            Printf(L"Показаны все зарезервированные регионы: %llu.\n", total);
    }
}

int main()
{
    SYSTEM_INFO info;
    GetSystemInfo(&info);

    MEMORYSTATUSEX memory;
    memory.dwLength = sizeof(memory);
    if (!GlobalMemoryStatusEx(&memory))
    {
        Printf(L"Ошибка GlobalMemoryStatusEx, код %lu\n", GetLastError());
        return 1;
    }

    MemorySnapshot snapshot;
    if (!ReadSnapshot(snapshot))
    {
        Printf(L"Ошибка чтения состояния виртуальной памяти, код %lu\n", GetLastError());
        return 1;
    }

    unsigned long long minAddress =
        static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(info.lpMinimumApplicationAddress));
    unsigned long long maxAddress =
        static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(info.lpMaximumApplicationAddress));

    Printf(L"Лабораторная работа №5. Параметры виртуальной памяти\n");
    Printf(L"Бригада №10. Приложение SPO_Lr5_Info\n\n");
    Printf(L"Гранулярность выделения, байт: %lu\n", info.dwAllocationGranularity);
    Printf(L"Размер страницы, байт: %lu\n", info.dwPageSize);
    Printf(L"Минимальный адрес ВАП: %016llX\n", minAddress);
    Printf(L"Максимальный адрес ВАП: %016llX\n", maxAddress);
    Printf(L"Размер диапазона адресов ВАП, байт: %llu\n", maxAddress - minAddress + 1);
    Printf(L"Общий объем физической памяти, байт: %llu\n", memory.ullTotalPhys);
    Printf(L"Количество зарезервированных регионов: %llu\n", snapshot.reservedCount);
    Printf(L"Общий объем зарезервированных регионов, байт: %llu\n", snapshot.reservedBytes);
    Printf(L"Состояние MEM_FREE: количество=%llu; объем=%llu\n", snapshot.freeCount, snapshot.freeBytes);
    Printf(L"Состояние MEM_RESERVE: количество=%llu; объем=%llu\n",
        snapshot.reservedCount, snapshot.reservedBytes);
    Printf(L"Состояние MEM_COMMIT: количество=%llu; объем=%llu\n",
        snapshot.commitCount, snapshot.commitRegionBytes);

    PrintReservedSamples();
    if (GetFileType(GetStdHandle(STD_INPUT_HANDLE)) == FILE_TYPE_CHAR)
    {
        Printf(L"\nНажмите любую клавишу для выхода...");
        _getch();
    }
    return 0;
}
