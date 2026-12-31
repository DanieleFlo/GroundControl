/* What the model needs from the system: memory, files, threads and libraries (S083).

   For Windows everything is declared here, because the compiler of the Lean toolchain has no headers for it. */

#ifndef GROUNDCONTROL_PLATFORM_H
#define GROUNDCONTROL_PLATFORM_H

typedef __INT32_TYPE__ i32;
typedef __INT64_TYPE__ i64;
typedef __UINT8_TYPE__ u8;
typedef __UINT16_TYPE__ u16;
typedef __UINT32_TYPE__ u32;
typedef __UINT64_TYPE__ u64;

/* Tells the processor that a thread is waiting in a loop. */
static inline void relax(void) {
#ifdef __x86_64__
    __builtin_ia32_pause();
#else
    __asm__("yield");
#endif
}

#ifdef _WIN32

#define EXPORT __declspec(dllexport)
#define IMPORT __declspec(dllimport)
#define THREAD u32 __stdcall

typedef u16 path_char; /* The letters of a path, as wchar_t of Python. */
typedef void *Thread;
typedef struct {
    void *lock, *changed;
} Monitor;

IMPORT void *__stdcall VirtualAlloc(void *, u64, u32, u32);
IMPORT int __stdcall VirtualFree(void *, u64, u32);
IMPORT void *__stdcall CreateThread(void *, u64, u32(__stdcall *)(void *), void *, u32, u32 *);
IMPORT u32 __stdcall WaitForSingleObject(void *, u32);
IMPORT int __stdcall CloseHandle(void *);
IMPORT void *__stdcall CreateFileW(const u16 *, u32, u32, void *, u32, u32, void *);
IMPORT void *__stdcall CreateFileMappingW(void *, void *, u32, u32, u32, const u16 *);
IMPORT void *__stdcall MapViewOfFile(void *, u32, u32, u32, u64);
IMPORT int __stdcall UnmapViewOfFile(const void *);
IMPORT void __stdcall AcquireSRWLockExclusive(void **);
IMPORT void __stdcall ReleaseSRWLockExclusive(void **);
IMPORT int __stdcall SleepConditionVariableSRW(void **, void **, u32, u32);
IMPORT void __stdcall WakeAllConditionVariable(void **);
IMPORT void *__stdcall LoadLibraryExW(const u16 *, void *, u32);
IMPORT void *__stdcall GetProcAddress(void *, const char *);

/* The system gives real memory, filled with zeros, only to the pages that are used. */
static inline void *take_memory(u64 size) { return VirtualAlloc(0, size, 0x3000, 4); }
static inline void give_memory(void *memory, u64 size) {
    (void)size;
    VirtualFree(memory, 0, 0x8000);
}

/* Shows a file as memory. The system reads a page when it is needed and shares it with other programs. */
static inline const u8 *map_file(const path_char *path, u64 *size) {
    void *file = CreateFileW(path, 0x80000000u, 1, 0, 3, 0, 0); /* Read only, and it must exist. */
    if (file == (void *)-1) return 0;
    void *mapping = CreateFileMappingW(file, 0, 2, 0, 0, 0);
    const u8 *bytes = mapping ? MapViewOfFile(mapping, 4, 0, 0, 0) : 0;
    if (mapping) CloseHandle(mapping);
    CloseHandle(file);
    *size = 0; /* Not needed here to end the mapping. */
    return bytes;
}
static inline void unmap_file(const u8 *bytes, u64 size) {
    (void)size;
    UnmapViewOfFile(bytes);
}

static inline int start_thread(Thread *thread, u32(__stdcall *work)(void *), void *argument) {
    *thread = CreateThread(0, 0, work, argument, 0, 0);
    return *thread != 0;
}
static inline void join_thread(Thread thread) {
    WaitForSingleObject(thread, 0xffffffffu);
    CloseHandle(thread);
}

/* Memory filled with zeros is a valid monitor. */
static inline void start_monitor(Monitor *m) { (void)m; }
static inline void lock(Monitor *m) { AcquireSRWLockExclusive(&m->lock); }
static inline void unlock(Monitor *m) { ReleaseSRWLockExclusive(&m->lock); }
static inline void wait_change(Monitor *m) { SleepConditionVariableSRW(&m->changed, &m->lock, 0xffffffffu, 0); }
static inline void tell_change(Monitor *m) { WakeAllConditionVariable(&m->changed); }

/* Only the folder of the system is searched. */
static inline void *open_opencl(void) {
    static const u16 name[] = {'O', 'p', 'e', 'n', 'C', 'L', '.', 'd', 'l', 'l', 0};
    return LoadLibraryExW(name, 0, 0x800);
}
static inline void *find_function(void *library, const char *name) { return GetProcAddress(library, name); }

#else

#include <dlfcn.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <wchar.h>

#define EXPORT __attribute__((visibility("default")))
#define THREAD void *

typedef wchar_t path_char;
typedef pthread_t Thread;
typedef struct {
    pthread_mutex_t lock;
    pthread_cond_t changed;
} Monitor;

static inline void *take_memory(u64 size) {
    void *memory = mmap(0, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    return memory == MAP_FAILED ? 0 : memory;
}
static inline void give_memory(void *memory, u64 size) { munmap(memory, size); }

static inline const u8 *map_file(const path_char *path, u64 *size) {
    char name[4096];
    u64 length = 0;
    /* UTF-8, whatever the language of the program is. */
    for (; *path && length < sizeof name - 4; path++) {
        u32 letter = (u32)*path;
        if (letter >= 0xdc80 && letter <= 0xdcff) name[length++] = (char)letter; /* A byte that Python kept. */
        else if (letter < 0x80) name[length++] = (char)letter;
        else {
            int more = letter < 0x800 ? 1 : letter < 0x10000 ? 2 : 3;
            name[length++] = (char)((0xf00 >> more & 0xf0) | letter >> 6 * more);
            while (more--) name[length++] = (char)(0x80 | (letter >> 6 * more & 0x3f));
        }
    }
    name[length] = 0;
    if (*path) return 0;
    int file = open(name, O_RDONLY | O_CLOEXEC);
    if (file < 0) return 0;
    struct stat facts;
    void *bytes = MAP_FAILED;
    if (!fstat(file, &facts)) {
        *size = (u64)facts.st_size;
        bytes = mmap(0, *size, PROT_READ, MAP_SHARED, file, 0);
    }
    close(file);
    return bytes == MAP_FAILED ? 0 : bytes;
}
static inline void unmap_file(const u8 *bytes, u64 size) { munmap((void *)bytes, size); }

static inline int start_thread(Thread *thread, void *(*work)(void *), void *argument) {
    return !pthread_create(thread, 0, work, argument);
}
static inline void join_thread(Thread thread) { pthread_join(thread, 0); }

static inline void start_monitor(Monitor *m) {
    pthread_mutex_init(&m->lock, 0);
    pthread_cond_init(&m->changed, 0);
}
static inline void lock(Monitor *m) { pthread_mutex_lock(&m->lock); }
static inline void unlock(Monitor *m) { pthread_mutex_unlock(&m->lock); }
static inline void wait_change(Monitor *m) { pthread_cond_wait(&m->changed, &m->lock); }
static inline void tell_change(Monitor *m) { pthread_cond_broadcast(&m->changed); }

static inline void *open_opencl(void) { return dlopen("libOpenCL.so.1", RTLD_NOW | RTLD_LOCAL); }
static inline void *find_function(void *library, const char *name) { return dlsym(library, name); }

#endif
#endif
