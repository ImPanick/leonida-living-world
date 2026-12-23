// Original minimal host fixture types. No Windows or game implementation.
#pragma once
#include <cstdint>
#define __declspec(x)
#define APIENTRY
#define WINAPI
using HMODULE=void*;
using HWND=void*;
using HANDLE=void*;
using LPVOID=void*;
using DWORD=std::uint32_t;
using WORD=std::uint16_t;
using BYTE=std::uint8_t;
using BOOL=int;
using UINT=unsigned;
using SHORT=short;
using WPARAM=std::uintptr_t;
using LPARAM=std::intptr_t;
#define DLL_PROCESS_ATTACH 1
#define DLL_PROCESS_DETACH 0
#define VK_CONTROL 17
#define VK_PRIOR 33
#define VK_NEXT 34
#define VK_END 35
#define VK_HOME 36
BOOL DisableThreadLibraryCalls(HMODULE);
SHORT GetAsyncKeyState(int);
std::uint64_t GetTickCount64();
