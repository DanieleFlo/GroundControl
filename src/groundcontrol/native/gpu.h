/* What gpu.c asks from a graphics interface. opencl.c and metal.m answer (S083). */

#ifndef GROUNDCONTROL_GPU_H
#define GROUNDCONTROL_GPU_H

#include "platform.h"

/* The kernels of embed.cl, in the order of KERNEL_NAMES. */
enum { PRODUCT, NORMALIZE, TURN, ATTEND, ADD_NORMALIZED, OPEN_GATE, ADD_ROWS, KERNELS };
#define KERNEL_NAMES \
    {"product", "normalize_rows", "turn_heads", "attend", "add_normalized", "open_gate", "add_rows"}
#define GROUP_SIZES {{8, 8}, {1, 1}, {1, 1}, {32, 1}, {1, 1}, {1, 1}, {1, 1}}
enum { MOST_BUFFERS = 5 };

typedef struct {
    u32 rows, in, out, heads, weights, first, extra;
    float scale;
} Params;

/* Functions that return a number return 0 when all went well. */
typedef struct {
    /* `any` also accepts a card that shares the memory of the processor, which is usually slower than it. */
    void *(*open)(const char *source, int any);
    void *(*make_buffer)(void *device, u64 bytes);
    int (*write)(void *device, void *buffer, u64 offset, const void *from, u64 bytes);
    /* Work runs in the order in which it is given. `buffers` ends with a zero. */
    int (*run)(void *device, u32 kernel, void *const *buffers, const Params *params, u32 groups_x, u32 groups_y);
    int (*read)(void *device, void *buffer, void *to, u64 bytes); /* Waits for all the work before it. */
    void (*free_buffer)(void *device, void *buffer);
    void (*close)(void *device);
} Interface;

extern const Interface graphics;

#endif
