/* Describes the files of a folder tree with one digest (S081).

   The digest is a sum of one hash for each file, so the order of the files does not matter and nothing
   is sorted. The idea comes from the digest that Redis computes for a data set. No code was taken.

   There are no C headers here, because the compiler of the Lean toolchain has none. */

typedef __UINT16_TYPE__ u16;
typedef __UINT32_TYPE__ u32;
typedef __UINT64_TYPE__ u64;

static u64 mix(u64 h) {
    h ^= h >> 30;
    h *= 0xbf58476d1ce4e5b9ull;
    h ^= h >> 27;
    h *= 0x94d049bb133111ebull;
    return h ^ (h >> 31);
}

static u64 hash_text(u64 h, const u16 *text) {
    for (; *text; text++) {
        h = (h ^ *text) * 0x100000001b3ull;
        h = (h << 23) | (h >> 41);
    }
    return mix(h);
}

#ifdef _WIN32

#define EXPORT __declspec(dllexport)
#define IMPORT __declspec(dllimport)

typedef struct {
    u32 attributes, created[2], read[2], written[2], size_high, size_low, reserved[2];
    u16 name[260], short_name[14];
} Entry;

IMPORT void *__stdcall FindFirstFileExW(const u16 *, int, Entry *, int, void *, u32);
IMPORT int __stdcall FindNextFileW(void *, Entry *);
IMPORT int __stdcall FindClose(void *);
IMPORT u32 __stdcall GetLastError(void);

enum { FOLDER = 0x10, LINK = 0x400, MAX_NAME = 260, BASIC_INFO = 1, LARGE_FETCH = 2 };
enum { FILE_NOT_FOUND = 2, PATH_NOT_FOUND = 3, NO_MORE_FILES = 18 };

typedef struct {
    u16 *path;      /* The folder that is read now. */
    u32 capacity;   /* Characters that fit in path. */
    u32 root;       /* Length of the part that does not enter the digest. */
    const u16 *end; /* Lower case end of the names to describe. */
    int deep, hidden;
    u64 *digest;    /* Two sums and the number of files. */
} Scan;

static int is_name(const u16 *name, const char *expected) {
    while (*expected && *name == (u16)*expected) name++, expected++;
    return !*name && !*expected;
}

static int ends_with(const u16 *name, const u16 *end) {
    u32 name_length = 0, end_length = 0;
    while (name[name_length]) name_length++;
    while (end[end_length]) end_length++;
    if (end_length > name_length) return 0;
    for (name += name_length - end_length; *name; name++, end++) {
        u16 letter = *name >= 'A' && *name <= 'Z' ? *name + 32 : *name;
        if (letter != *end) return 0;
    }
    return 1;
}

/* Returns 0, or 1 when Python has to read the tree instead. */
static int scan(Scan *s, u32 length) {
    Entry entry;
    if (length + MAX_NAME + 3 > s->capacity) return 1;
    s->path[length] = 0;
    u64 folder = hash_text(14695981039346656037ull, s->path + s->root);
    s->path[length] = '\\';
    s->path[length + 1] = '*';
    s->path[length + 2] = 0;
    void *found = FindFirstFileExW(s->path, BASIC_INFO, &entry, 0, 0, LARGE_FETCH);
    if (found == (void *)-1) {
        u32 error = GetLastError();
        return error != FILE_NOT_FOUND && error != PATH_NOT_FOUND;
    }
    int failed = 0;
    do {
        if (is_name(entry.name, ".") || is_name(entry.name, "..")) continue;
        if (entry.attributes & LINK) {
            failed = 1; /* Only Python follows links. */
        } else if (!(entry.attributes & FOLDER)) {
            if (!ends_with(entry.name, s->end)) continue;
            u64 file = hash_text(folder, entry.name);
            file = mix(file ^ ((u64)entry.written[1] << 32 | entry.written[0]));
            file = mix(file ^ ((u64)entry.size_high << 32 | entry.size_low));
            s->digest[0] += file;
            s->digest[1] += mix(file ^ 0x9e3779b97f4a7c15ull);
            s->digest[2]++;
        } else if (s->deep && !is_name(entry.name, "__pycache__") && (s->hidden || entry.name[0] != '.')) {
            u32 end = length + 1;
            for (u32 i = 0; entry.name[i]; i++) s->path[end++] = entry.name[i];
            failed = scan(s, end);
        }
    } while (!failed && FindNextFileW(found, &entry));
    failed = failed || GetLastError() != NO_MORE_FILES;
    FindClose(found);
    return failed;
}

/* The caller owns path, which starts with the folder to read, and digest, which holds three numbers. */
EXPORT int gc_scan(u16 *path, u32 capacity, const u16 *end, int deep, int hidden, u64 *digest) {
    u32 length = 0;
    while (path[length]) length++;
    Scan s = {path, capacity, length, end, deep, hidden, digest};
    return scan(&s, length);
}

int __stdcall DllMainCRTStartup(void *library, u32 reason, void *reserved) {
    (void)library, (void)reason, (void)reserved;
    return 1;
}

#endif
