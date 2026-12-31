/* Graphics cards of any maker through OpenCL, which comes with their drivers (S083). Nothing is linked: without
   OpenCL the processor does the work. */

#ifndef __APPLE__

#include "gpu.h"

enum { GPU = 4, READ_WRITE = 1 };
enum { UNITS = 0x1002, CLOCK = 0x100C, MEMORY = 0x101F, SHARED_MEMORY = 0x1035 };
enum { MOST_PLATFORMS = 8, MOST_DEVICES = 8 };
#define ENOUGH_MEMORY 2000000000ull

/* What each language calls differently. See embed.cl. */
static const char words[] =
    "#define BUFFER global\n"
    "#define SHARED local\n"
    "#define PARAMS const Params p\n"
    "#define KERNEL_ITEMS\n"
    "#define BEGIN\n"
    "#define AT_X (uint)get_global_id(0)\n"
    "#define GROUP_X (uint)get_group_id(0)\n"
    "#define GROUP_Y (uint)get_group_id(1)\n"
    "#define INSIDE_X (uint)get_local_id(0)\n"
    "#define INSIDE_Y (uint)get_local_id(1)\n"
    "#define BARRIER barrier(CLK_LOCAL_MEM_FENCE)\n"
    "#define FLOAT(half) as_float((uint)(half) << 16)\n"
    "#define FLOAT4(half) as_float4(convert_uint4(half) << 16)\n";

/* The functions that are used, with their types. */
#define FUNCTIONS(F) \
    F(i32, clGetPlatformIDs, u32, void **, u32 *) \
    F(i32, clGetDeviceIDs, void *, u64, u32, void **, u32 *) \
    F(i32, clGetDeviceInfo, void *, u32, u64, void *, u64 *) \
    F(void *, clCreateContext, const i64 *, u32, void *const *, void *, void *, i32 *) \
    F(void *, clCreateCommandQueue, void *, void *, u64, i32 *) \
    F(void *, clCreateProgramWithSource, void *, u32, const char **, const u64 *, i32 *) \
    F(i32, clBuildProgram, void *, u32, void *const *, const char *, void *, void *) \
    F(void *, clCreateKernel, void *, const char *, i32 *) \
    F(void *, clCreateBuffer, void *, u64, u64, void *, i32 *) \
    F(i32, clSetKernelArg, void *, u32, u64, const void *) \
    F(i32, clEnqueueNDRangeKernel, void *, void *, u32, const u64 *, const u64 *, const u64 *, u32, void *, void *) \
    F(i32, clEnqueueWriteBuffer, void *, void *, u32, u64, u64, const void *, u32, void *, void *) \
    F(i32, clEnqueueReadBuffer, void *, void *, u32, u64, u64, void *, u32, void *, void *) \
    F(i32, clReleaseMemObject, void *) \
    F(i32, clReleaseKernel, void *) \
    F(i32, clReleaseProgram, void *) \
    F(i32, clReleaseCommandQueue, void *) \
    F(i32, clReleaseContext, void *)

#define DECLARE(result, name, ...) static result (*name)(__VA_ARGS__);
FUNCTIONS(DECLARE)

typedef struct {
    void *id, *context, *queue, *program;
    void *kernels[KERNELS];
} Device;

static int find_functions(void) {
    void *library = open_opencl();
    if (!library) return 0;
#define FIND(result, name, ...) \
    if (!(name = (result(*)(__VA_ARGS__))find_function(library, #name))) return 0;
    FUNCTIONS(FIND)
    return 1;
}

static u64 fact(void *device, u32 name) {
    u64 value = 0; /* Shorter answers fill the lower bytes. */
    return clGetDeviceInfo(device, name, sizeof value, &value, 0) ? 0 : value;
}

/* The card that can compute the most. */
static void *best_device(int any) {
    void *platforms[MOST_PLATFORMS], *devices[MOST_DEVICES], *best = 0;
    u32 platform_count = 0;
    u64 most = 0;
    if (clGetPlatformIDs(MOST_PLATFORMS, platforms, &platform_count)) return 0;
    for (u32 i = 0; i < platform_count && i < MOST_PLATFORMS; i++) {
        u32 count = 0;
        if (clGetDeviceIDs(platforms[i], GPU, MOST_DEVICES, devices, &count)) continue;
        for (u32 j = 0; j < count && j < MOST_DEVICES; j++) {
            u64 power = fact(devices[j], UNITS) * fact(devices[j], CLOCK);
            int shared = fact(devices[j], SHARED_MEMORY) != 0;
            if (shared != any || fact(devices[j], MEMORY) < ENOUGH_MEMORY || power <= most) continue;
            most = power;
            best = devices[j];
        }
    }
    return best;
}

static void close_device(void *device) {
    Device *d = device;
    for (u32 i = 0; i < KERNELS; i++)
        if (d->kernels[i]) clReleaseKernel(d->kernels[i]);
    if (d->program) clReleaseProgram(d->program);
    if (d->queue) clReleaseCommandQueue(d->queue);
    if (d->context) clReleaseContext(d->context);
    give_memory(d, sizeof *d);
}

static int prepare(Device *d, const char *source) {
    static const char *const names[] = KERNEL_NAMES;
    const char *texts[] = {words, source};
    i32 error = 0;
    if (!(d->context = clCreateContext(0, 1, &d->id, 0, 0, &error))) return 1;
    if (!(d->queue = clCreateCommandQueue(d->context, d->id, 0, &error))) return 1;
    if (!(d->program = clCreateProgramWithSource(d->context, 2, texts, 0, &error))) return 1;
    if (clBuildProgram(d->program, 1, &d->id, "-cl-mad-enable", 0, 0)) return 1;
    for (u32 i = 0; i < KERNELS; i++)
        if (!(d->kernels[i] = clCreateKernel(d->program, names[i], &error))) return 1;
    return 0;
}

static void *open_device(const char *source, int any) {
    void *id = find_functions() ? best_device(any) : 0;
    Device *d = id ? take_memory(sizeof *d) : 0;
    if (!d) return 0;
    d->id = id;
    if (prepare(d, source)) {
        close_device(d);
        return 0;
    }
    return d;
}

static void *make_buffer(void *device, u64 bytes) {
    i32 error = 0;
    return clCreateBuffer(((Device *)device)->context, READ_WRITE, bytes, 0, &error);
}

static int write_buffer(void *device, void *buffer, u64 offset, const void *from, u64 bytes) {
    return clEnqueueWriteBuffer(((Device *)device)->queue, buffer, 1, offset, bytes, from, 0, 0, 0) != 0;
}

static int read_buffer(void *device, void *buffer, void *to, u64 bytes) {
    return clEnqueueReadBuffer(((Device *)device)->queue, buffer, 1, 0, bytes, to, 0, 0, 0) != 0;
}

static int run_kernel(void *device, u32 kernel, void *const *buffers, const Params *params, u32 groups_x,
                      u32 groups_y) {
    static const u64 sizes[][2] = GROUP_SIZES;
    Device *d = device;
    void *work = d->kernels[kernel];
    u32 argument = 0;
    for (; buffers[argument]; argument++)
        if (clSetKernelArg(work, argument, sizeof(void *), &buffers[argument])) return 1;
    if (clSetKernelArg(work, argument, sizeof *params, params)) return 1;
    u64 global[] = {groups_x * sizes[kernel][0], groups_y * sizes[kernel][1]};
    /* The driver chooses the groups of the kernels that do not talk inside them. */
    return clEnqueueNDRangeKernel(d->queue, work, 2, 0, global, sizes[kernel][0] > 1 ? sizes[kernel] : 0, 0, 0, 0) != 0;
}

static void free_buffer(void *device, void *buffer) {
    (void)device;
    clReleaseMemObject(buffer);
}

const Interface graphics = {
    open_device, make_buffer, write_buffer, run_kernel, read_buffer, free_buffer, close_device,
};

#endif
