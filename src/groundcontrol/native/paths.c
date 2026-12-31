/* Finds the real place of a file with one call to the system, where Python opens the file twice (S081). */

typedef __UINT16_TYPE__ u16;
typedef __UINT32_TYPE__ u32;

#ifdef _WIN32

#define EXPORT __declspec(dllexport)
#define IMPORT __declspec(dllimport)

IMPORT void *__stdcall CreateFileW(const u16 *, u32, u32, void *, u32, u32, void *);
IMPORT u32 __stdcall GetFinalPathNameByHandleW(void *, u16 *, u32, u32);
IMPORT int __stdcall CloseHandle(void *);

enum { SHARE_ALL = 7, OPEN_EXISTING = 3, ALSO_FOLDERS = 0x02000000, LONGEST_PLAIN_PATH = 259 };

/* The system answers with \\?\C:\folder\file. Returns 1 when the part after \\?\ is the whole answer,
   and 0 when Python has to resolve the path: missing files, network folders, very long paths, and names
   that end with a dot or a space, which mean something else without \\?\. */
EXPORT int gc_resolve(const u16 *path, u16 *real, u32 capacity) {
    void *file = CreateFileW(path, 0, SHARE_ALL, 0, OPEN_EXISTING, ALSO_FOLDERS, 0);
    if (file == (void *)-1) return 0;
    u32 length = GetFinalPathNameByHandleW(file, real, capacity, 0);
    CloseHandle(file);
    if (length < 7 || length >= capacity || length - 4 > LONGEST_PLAIN_PATH) return 0;
    if (real[2] != '?' || real[5] != ':' || real[6] != '\\') return 0;
    for (u32 i = 7; i < length; i++) {
        int ends_name = i + 1 == length || real[i + 1] == '\\';
        if (ends_name && (real[i] == '.' || real[i] == ' ')) return 0;
    }
    return 1;
}

#endif
