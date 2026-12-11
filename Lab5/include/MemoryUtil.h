// Общие функции лабораторной работы № 5.
// Вывод в консоль Windows и чтение счетчиков виртуальной памяти.

#pragma once

#define WINVER 0x0601
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <psapi.h>

#include <cstdarg>
#include <cstdio>
#include <string>

#pragma comment(lib, "psapi.lib")

// В консоли пишем Unicode, при перенаправлении вывода — UTF-8.
inline void Print(const std::wstring& text)
{
    HANDLE handle = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD written = 0;
    if (GetFileType(handle) == FILE_TYPE_CHAR)
    {
        WriteConsoleW(handle, text.c_str(), static_cast<DWORD>(text.size()), &written, NULL);
        return;
    }

    if (text.empty())
        return;

    int bytes = WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()),
        NULL, 0, NULL, NULL);
    if (bytes <= 0)
        return;

    std::string utf8(static_cast<size_t>(bytes), '\0');
    WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()),
        utf8.data(), bytes, NULL, NULL);
    fwrite(utf8.data(), 1, utf8.size(), stdout);
    fflush(stdout);
}

inline void Printf(const wchar_t* format, ...)
{
    wchar_t buffer[4096];
    va_list args;
    va_start(args, format);
    int count = vswprintf(buffer, sizeof(buffer) / sizeof(buffer[0]), format, args);
    va_end(args);
    if (count < 0)
        buffer[(sizeof(buffer) / sizeof(buffer[0])) - 1] = L'\0';
    Print(buffer);
}

inline const wchar_t* StateName(DWORD state)
{
    switch (state)
    {
    case MEM_COMMIT: return L"MEM_COMMIT";
    case MEM_RESERVE: return L"MEM_RESERVE";
    case MEM_FREE: return L"MEM_FREE";
    default: return L"UNKNOWN";
    }
}

inline const wchar_t* TypeName(DWORD type)
{
    switch (type)
    {
    case MEM_IMAGE: return L"MEM_IMAGE";
    case MEM_MAPPED: return L"MEM_MAPPED";
    case MEM_PRIVATE: return L"MEM_PRIVATE";
    default: return L"-";
    }
}

inline std::wstring ProtectName(DWORD protect)
{
    if (protect == 0)
        return L"-";

    DWORD base = protect & 0xFF;
    const wchar_t* name = NULL;
    switch (base)
    {
    case PAGE_NOACCESS: name = L"PAGE_NOACCESS"; break;
    case PAGE_READONLY: name = L"PAGE_READONLY"; break;
    case PAGE_READWRITE: name = L"PAGE_READWRITE"; break;
    case PAGE_WRITECOPY: name = L"PAGE_WRITECOPY"; break;
    case PAGE_EXECUTE: name = L"PAGE_EXECUTE"; break;
    case PAGE_EXECUTE_READ: name = L"PAGE_EXECUTE_READ"; break;
    case PAGE_EXECUTE_READWRITE: name = L"PAGE_EXECUTE_READWRITE"; break;
    case PAGE_EXECUTE_WRITECOPY: name = L"PAGE_EXECUTE_WRITECOPY"; break;
    default: break;
    }

    std::wstring text = name != NULL ? name : L"0";
    if (name == NULL)
    {
        wchar_t hex[32];
        swprintf(hex, 32, L"0x%08lX", protect);
        text = hex;
    }
    if (protect & PAGE_GUARD)
        text += L"|PAGE_GUARD";
    if (protect & PAGE_NOCACHE)
        text += L"|PAGE_NOCACHE";
    if (protect & PAGE_WRITECOMBINE)
        text += L"|PAGE_WRITECOMBINE";
    return text;
}

// Счетчики, которые Монитор ресурсов показывает в разделе «Память»:
// рабочий набор, частная память и выделенная процессу память (commit).
struct MemorySnapshot
{
    unsigned long long availVirtual;
    unsigned long long workingSet;
    unsigned long long privateBytes;
    unsigned long long commitCharge;
    unsigned long long freeCount;
    unsigned long long freeBytes;
    unsigned long long reservedCount;
    unsigned long long reservedBytes;
    unsigned long long commitCount;
    unsigned long long commitRegionBytes;
};

inline bool ReadSnapshot(MemorySnapshot& snapshot)
{
    ZeroMemory(&snapshot, sizeof(snapshot));

    MEMORYSTATUSEX status;
    status.dwLength = sizeof(status);
    if (!GlobalMemoryStatusEx(&status))
        return false;
    snapshot.availVirtual = status.ullAvailVirtual;

    PROCESS_MEMORY_COUNTERS_EX counters;
    ZeroMemory(&counters, sizeof(counters));
    counters.cb = sizeof(counters);
    if (!GetProcessMemoryInfo(GetCurrentProcess(),
            reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters), sizeof(counters)))
        return false;
    snapshot.workingSet = counters.WorkingSetSize;
    snapshot.privateBytes = counters.PrivateUsage;
    snapshot.commitCharge = counters.PagefileUsage;

    SYSTEM_INFO info;
    GetSystemInfo(&info);
    unsigned char* address = static_cast<unsigned char*>(info.lpMinimumApplicationAddress);
    unsigned char* maxAddress = static_cast<unsigned char*>(info.lpMaximumApplicationAddress);

    while (address <= maxAddress)
    {
        MEMORY_BASIC_INFORMATION region;
        if (VirtualQuery(address, &region, sizeof(region)) != sizeof(region) || region.RegionSize == 0)
            break;

        if (region.State == MEM_FREE)
        {
            snapshot.freeCount++;
            snapshot.freeBytes += region.RegionSize;
        }
        else if (region.State == MEM_RESERVE)
        {
            snapshot.reservedCount++;
            snapshot.reservedBytes += region.RegionSize;
        }
        else if (region.State == MEM_COMMIT)
        {
            snapshot.commitCount++;
            snapshot.commitRegionBytes += region.RegionSize;
        }

        ULONG_PTR base = reinterpret_cast<ULONG_PTR>(region.BaseAddress);
        if (region.RegionSize > static_cast<SIZE_T>(~static_cast<ULONG_PTR>(0) - base))
            break;
        unsigned char* next = reinterpret_cast<unsigned char*>(base + region.RegionSize);
        if (next <= address)
            break;
        address = next;
    }
    return true;
}

inline void PrintSnapshot(const wchar_t* title, const MemorySnapshot& snapshot)
{
    Printf(L"--- %ls ---\n", title);
    Printf(L"Доступная виртуальная память, байт: %llu\n", snapshot.availVirtual);
    Printf(L"Рабочий набор, байт: %llu\n", snapshot.workingSet);
    Printf(L"Частная память, байт: %llu\n", snapshot.privateBytes);
    Printf(L"Выделенная память (commit), байт: %llu\n", snapshot.commitCharge);
    Printf(L"Количество зарезервированных регионов: %llu\n", snapshot.reservedCount);
    Printf(L"Общий объем зарезервированных регионов, байт: %llu\n", snapshot.reservedBytes);
}

inline void PrintRegion(const MEMORY_BASIC_INFORMATION& region)
{
    std::wstring protect = ProtectName(region.State == MEM_RESERVE ? region.AllocationProtect : region.Protect);
    Printf(L"Фрагмент: адрес=%016llX; размер=%llu; состояние=%ls; защита=%ls; тип=%ls\n",
        static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(region.BaseAddress)),
        static_cast<unsigned long long>(region.RegionSize),
        StateName(region.State),
        protect.c_str(),
        region.State == MEM_FREE ? L"-" : TypeName(region.Type));
}

// Печатает все фрагменты одного выделения VirtualAlloc.
inline void PrintAllocation(void* base)
{
    unsigned char* address = static_cast<unsigned char*>(base);
    MEMORY_BASIC_INFORMATION region;
    while (VirtualQuery(address, &region, sizeof(region)) == sizeof(region)
        && region.AllocationBase == base)
    {
        PrintRegion(region);
        ULONG_PTR regionBase = reinterpret_cast<ULONG_PTR>(region.BaseAddress);
        if (region.RegionSize == 0
            || region.RegionSize > static_cast<SIZE_T>(~static_cast<ULONG_PTR>(0) - regionBase))
            break;
        address = reinterpret_cast<unsigned char*>(regionBase + region.RegionSize);
    }
}
