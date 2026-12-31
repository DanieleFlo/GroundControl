/* Graphics cards of Apple computers through Metal (S083). The use of the interface follows
   ds4_numeric_metal.m of ExMekh-core, whose license is in LICENSE.ds4. Memory is released by hand. */

#ifdef __APPLE__

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>

#include "gpu.h"

enum { STEPS_AT_ONCE = 64 }; /* The card starts while the next steps are still being written. */

/* What each language calls differently. See embed.cl. */
static const char words[] =
    "#include <metal_stdlib>\n"
    "using namespace metal;\n"
    "#define BUFFER device\n"
    "#define SHARED threadgroup\n"
    "#define PARAMS constant Params &p\n"
    "#define KERNEL_ITEMS , uint2 at [[thread_position_in_grid]], uint2 group [[threadgroup_position_in_grid]], "
    "uint2 inside [[thread_position_in_threadgroup]]\n"
    "#define BEGIN (void)at; (void)group; (void)inside;\n"
    "#define AT_X at.x\n"
    "#define GROUP_X group.x\n"
    "#define GROUP_Y group.y\n"
    "#define INSIDE_X inside.x\n"
    "#define INSIDE_Y inside.y\n"
    "#define BARRIER threadgroup_barrier(mem_flags::mem_threadgroup)\n"
    "#define FLOAT(half_bits) as_type<float>(uint(half_bits) << 16)\n"
    "#define FLOAT4(half_bits) as_type<float4>(uint4(half_bits) << 16)\n";

typedef struct {
    id<MTLDevice> card;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> kernels[KERNELS];
    id<MTLCommandBuffer> commands; /* The steps that are not sent yet, or nil. */
    id<MTLComputeCommandEncoder> encoder;
    id<MTLCommandBuffer> sent;
    u32 steps;
} Device;

/* Sends the steps that wait, if there are any. */
static void send_steps(Device *d) {
    if (!d->commands) return;
    [d->encoder endEncoding];
    [d->commands commit];
    [d->encoder release];
    [d->sent release];
    d->sent = d->commands;
    d->commands = nil;
    d->encoder = nil;
    d->steps = 0;
}

static void close_device(void *device) {
    Device *d = device;
    send_steps(d);
    [d->sent waitUntilCompleted];
    [d->sent release];
    for (u32 i = 0; i < KERNELS; i++) [d->kernels[i] release];
    [d->queue release];
    [d->card release];
    give_memory(d, sizeof *d);
}

static int prepare(Device *d, const char *source) {
    static const char *const names[] = KERNEL_NAMES;
    NSError *error = nil;
    d->queue = [d->card newCommandQueue];
    NSString *text = [NSString stringWithFormat:@"%s%s", words, source];
    id<MTLLibrary> library = [d->card newLibraryWithSource:text options:nil error:&error];
    for (u32 i = 0; i < KERNELS && library; i++) {
        id<MTLFunction> function = [library newFunctionWithName:[NSString stringWithUTF8String:names[i]]];
        if (function) d->kernels[i] = [d->card newComputePipelineStateWithFunction:function error:&error];
        [function release];
        if (!d->kernels[i]) break;
    }
    [library release];
    return !d->queue || !d->kernels[KERNELS - 1];
}

static void *open_device(const char *source, int any) {
    (void)any; /* The card of an Apple computer always shares its memory, and it is fast. */
    Device *d = take_memory(sizeof *d);
    if (!d) return 0;
    @autoreleasepool {
        d->card = MTLCreateSystemDefaultDevice();
        if (d->card && !prepare(d, source)) return d;
        close_device(d);
        return 0;
    }
}

static void *make_buffer(void *device, u64 bytes) {
    return (void *)[((Device *)device)->card newBufferWithLength:bytes options:MTLResourceStorageModeShared];
}

/* gpu.c writes only before the first step and after a read, when the card does not use the memory. */
static int write_buffer(void *device, void *buffer, u64 offset, const void *from, u64 bytes) {
    (void)device;
    memcpy((u8 *)[(id<MTLBuffer>)buffer contents] + offset, from, bytes);
    return 0;
}

static int read_buffer(void *device, void *buffer, void *to, u64 bytes) {
    Device *d = device;
    send_steps(d);
    [d->sent waitUntilCompleted];
    if (d->sent && d->sent.status != MTLCommandBufferStatusCompleted) return 1;
    memcpy(to, [(id<MTLBuffer>)buffer contents], bytes);
    return 0;
}

static int run_kernel(void *device, u32 kernel, void *const *buffers, const Params *params, u32 groups_x,
                      u32 groups_y) {
    static const u32 sizes[][2] = GROUP_SIZES;
    Device *d = device;
    @autoreleasepool {
        if (!d->commands) {
            if (d->sent.status == MTLCommandBufferStatusError) return 1;
            d->commands = [[d->queue commandBuffer] retain];
            d->encoder = [[d->commands computeCommandEncoder] retain];
            if (!d->encoder) return 1;
        }
        [d->encoder setComputePipelineState:d->kernels[kernel]];
        u32 argument = 0;
        for (; buffers[argument]; argument++)
            [d->encoder setBuffer:(id<MTLBuffer>)buffers[argument] offset:0 atIndex:argument];
        [d->encoder setBytes:params length:sizeof *params atIndex:argument];
        u32 width = sizes[kernel][0];
        if (width == 1) { /* Rows that work alone fill whole groups. The kernels skip the rows after the last. */
            width = (u32)d->kernels[kernel].threadExecutionWidth;
            groups_x = (groups_x + width - 1) / width;
        }
        [d->encoder dispatchThreadgroups:MTLSizeMake(groups_x, groups_y, 1)
                   threadsPerThreadgroup:MTLSizeMake(width, sizes[kernel][1], 1)];
        if (++d->steps == STEPS_AT_ONCE) send_steps(d);
    }
    return 0;
}

static void free_buffer(void *device, void *buffer) {
    Device *d = device;
    send_steps(d);
    [d->sent waitUntilCompleted];
    [(id<MTLBuffer>)buffer release];
}

const Interface graphics = {
    open_device, make_buffer, write_buffer, run_kernel, read_buffer, free_buffer, close_device,
};

#endif
