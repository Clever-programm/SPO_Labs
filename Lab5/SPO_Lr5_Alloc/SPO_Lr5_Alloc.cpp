// Лабораторная работа № 5. Выделение виртуальной памяти.
// Индивидуальное задание бригады №10, приложение 2:
// резервирование региона ВАП и передача ему физической памяти через 10 секунд.
// Размер региона вводится с клавиатуры в байтах.
// Для повторяемого запуска: SPO_Lr5_Alloc.exe <размер_в_байтах> [задержка_мс]

#include "MemoryUtil.h"

#include <conio.h>
#include <cstdlib>

namespace
{
    bool ParseUnsigned(const char* text, unsigned long long& value)
    {
        if (text == NULL || text[0] == '\0')
            return false;
        char* end = NULL;
        value = strtoull(text, &end, 10);
        return end != text && end != NULL && *end == '\0';
    }

    unsigned long long RoundUpToPage(unsigned long long size, unsigned long pageSize)
    {
        unsigned long long page = pageSize;
        return (size + page - 1) & ~(page - 1);
    }

    // Запись по одному байту в каждую переданную страницу вызывает
    // страничные исключения и включает страницы в рабочий набор.
    void TouchCommitted(void* base)
    {
        SYSTEM_INFO info;
        GetSystemInfo(&info);
        unsigned char* address = static_cast<unsigned char*>(base);
        MEMORY_BASIC_INFORMATION region;
        while (VirtualQuery(address, &region, sizeof(region)) == sizeof(region)
            && region.AllocationBase == base)
        {
            if (region.State == MEM_COMMIT)
            {
                volatile unsigned char* page = static_cast<volatile unsigned char*>(region.BaseAddress);
                for (SIZE_T offset = 0; offset < region.RegionSize; offset += info.dwPageSize)
                    page[offset] = 0x5A;
            }

            ULONG_PTR regionBase = reinterpret_cast<ULONG_PTR>(region.BaseAddress);
            if (region.RegionSize == 0
                || region.RegionSize > static_cast<SIZE_T>(~static_cast<ULONG_PTR>(0) - regionBase))
                break;
            address = reinterpret_cast<unsigned char*>(regionBase + region.RegionSize);
        }
    }

    void WaitBeforeCommit(unsigned long delayMs)
    {
        unsigned long seconds = (delayMs + 999) / 1000;
        if (seconds == 0)
        {
            Printf(L"Задержка перед передачей физической памяти не задана.\n");
            return;
        }

        Printf(L"Регион зарезервирован. Физическая память еще не передана.\n");
        for (unsigned long left = seconds; left > 0; left--)
        {
            Printf(L"До передачи физической памяти осталось %lu с\n", left);
            Sleep(1000);
        }
    }
}

int main(int argc, char* argv[])
{
    const unsigned long long kMaxSize = 512ull * 1024ull * 1024ull;
    bool interactive = argc < 2;
    unsigned long long size = 0;
    unsigned long long delayValue = 10000;

    Printf(L"Лабораторная работа №5. Резервирование региона виртуальной памяти\n");
    Printf(L"Бригада №10. Приложение SPO_Lr5_Alloc\n\n");

    if (interactive)
    {
        Printf(L"Введите размер региона в байтах: ");
#if defined(_MSC_VER)
        int read = scanf_s("%llu", &size);
#else
        int read = scanf("%llu", &size);
#endif
        if (read != 1)
        {
            Printf(L"\nОшибка ввода размера.\n");
            return 1;
        }
    }
    else if (!ParseUnsigned(argv[1], size))
    {
        Printf(L"Ошибка: размер должен быть целым числом байтов.\n");
        return 1;
    }

    if (argc >= 3)
    {
        unsigned long long parsedDelay = 0;
        if (!ParseUnsigned(argv[2], parsedDelay) || parsedDelay > 600000ull)
        {
            Printf(L"Ошибка: задержка задается в миллисекундах, не более 600000.\n");
            return 1;
        }
        delayValue = parsedDelay;
    }

    if (size == 0 || size > kMaxSize)
    {
        Printf(L"Ошибка: размер должен быть от 1 до %llu байт.\n", kMaxSize);
        return 1;
    }

    SYSTEM_INFO info;
    GetSystemInfo(&info);
    unsigned long long pageRounded = RoundUpToPage(size, info.dwPageSize);

    Printf(L"Запрошенный размер, байт: %llu\n", size);
    Printf(L"Размер, округленный вверх до границы страницы, байт: %llu\n", pageRounded);
    Printf(L"Задержка, мс: %llu\n", delayValue);

    MemorySnapshot before;
    if (!ReadSnapshot(before))
    {
        Printf(L"Ошибка чтения состояния памяти, код %lu\n", GetLastError());
        return 1;
    }
    PrintSnapshot(L"До резервирования", before);

    LPVOID base = VirtualAlloc(NULL, static_cast<SIZE_T>(size), MEM_RESERVE, PAGE_READWRITE);
    if (base == NULL)
    {
        Printf(L"Ошибка VirtualAlloc(MEM_RESERVE), код %lu\n", GetLastError());
        return 1;
    }

    unsigned long long baseAddress = static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(base));
    bool aligned = info.dwAllocationGranularity != 0
        && (baseAddress % info.dwAllocationGranularity) == 0;
    Printf(L"\nРезервирование MEM_RESERVE выполнено.\n");
    Printf(L"Базовый адрес: %016llX\n", baseAddress);
    Printf(L"Адрес кратен гранулярности %lu байт: %ls\n",
        info.dwAllocationGranularity, aligned ? L"да" : L"нет");
    Printf(L"Состав выделения после резервирования:\n");
    PrintAllocation(base);

    MemorySnapshot reserved;
    if (!ReadSnapshot(reserved))
    {
        VirtualFree(base, 0, MEM_RELEASE);
        Printf(L"Ошибка чтения состояния памяти, код %lu\n", GetLastError());
        return 1;
    }
    PrintSnapshot(L"После резервирования", reserved);

    WaitBeforeCommit(static_cast<unsigned long>(delayValue));

    LPVOID committed = VirtualAlloc(base, static_cast<SIZE_T>(size), MEM_COMMIT, PAGE_READWRITE);
    if (committed == NULL)
    {
        DWORD error = GetLastError();
        VirtualFree(base, 0, MEM_RELEASE);
        Printf(L"Ошибка VirtualAlloc(MEM_COMMIT), код %lu\n", error);
        return 1;
    }

    Printf(L"\nПередача физической памяти MEM_COMMIT выполнена.\n");
    Printf(L"Состав выделения после передачи:\n");
    PrintAllocation(base);

    MemorySnapshot afterCommit;
    if (!ReadSnapshot(afterCommit))
    {
        VirtualFree(base, 0, MEM_RELEASE);
        Printf(L"Ошибка чтения состояния памяти, код %lu\n", GetLastError());
        return 1;
    }
    PrintSnapshot(L"После передачи физической памяти", afterCommit);

    // Обращение к страницам не заменяет передачу памяти: MEM_COMMIT учитывает
    // страницы в commit charge, а в рабочий набор они попадают при первом доступе.
    TouchCommitted(base);
    Printf(L"\nВыполнена запись в каждую переданную страницу.\n");
    MemorySnapshot touched;
    if (!ReadSnapshot(touched))
    {
        VirtualFree(base, 0, MEM_RELEASE);
        Printf(L"Ошибка чтения состояния памяти, код %lu\n", GetLastError());
        return 1;
    }
    PrintSnapshot(L"После обращения к страницам", touched);

    if (!VirtualFree(base, 0, MEM_RELEASE))
    {
        Printf(L"Ошибка VirtualFree(MEM_RELEASE), код %lu\n", GetLastError());
        return 1;
    }

    Printf(L"\nРегион освобожден вызовом VirtualFree(MEM_RELEASE).\n");
    MemorySnapshot released;
    if (!ReadSnapshot(released))
    {
        Printf(L"Ошибка чтения состояния памяти, код %lu\n", GetLastError());
        return 1;
    }
    PrintSnapshot(L"После освобождения", released);

    if (interactive && GetFileType(GetStdHandle(STD_INPUT_HANDLE)) == FILE_TYPE_CHAR)
    {
        Printf(L"\nНажмите любую клавишу для выхода...");
        _getch();
    }
    return 0;
}
