/* The text part of google/embeddinggemma-2 on the processor (S083).

   The order of the steps and their formulas are adapted from ds4_embedding_gemma2.c and ds4_numeric.c of
   ExMekh-core, https://github.com/DanieleFlo/ExMekh-core. The license of that code is in LICENSE.ds4 next
   to this file. The products of matrices, the threads and the vector instructions are written for this file.

   The weights stay in the mapped file as bfloat16. Each product expands the few that it needs, so opening
   the model costs nothing and its memory is shared. Texts are never padded: the rows of several texts are
   joined for every step but the attention. */

#include "model.h"

#if defined(__x86_64__) || defined(__aarch64__)

enum { GROUP_TOKENS = 512, GROUP_TEXTS = 64, MAX_THREADS = 64 };
#define EPSILON 1e-6f

/* A panel holds 16 columns, which are two vectors. DEPTH numbers of each column fit in the first cache. */
enum { PANEL = 16, DEPTH = 512, KERNEL_ROWS = 6, ROW_BLOCK = 16, TILE = 24 };
enum { MAX_TILES = MAX_TOKENS / TILE + GROUP_TEXTS, SPINS = 4000 };

typedef float v8 __attribute__((vector_size(32)));
typedef float v8u __attribute__((vector_size(32), aligned(4)));
typedef i32 i32x8 __attribute__((vector_size(32)));
typedef u32 u32x8 __attribute__((vector_size(32)));
typedef u16 u16x8 __attribute__((vector_size(16)));
typedef u16 u16x8u __attribute__((vector_size(16), aligned(2)));

typedef struct Engine Engine;
typedef void (*Work)(Engine *, u32 task, u32 worker);

/* y[rows, out] = x[rows, in] * weights[out, in] transposed */
typedef struct {
    const u16 *weights;
    const float *x;
    float *y;
    u32 in, out;
} Product;

typedef struct {
    u32 text, row, rows;
} Tile;

typedef struct {
    Engine *engine;
    u32 index;
} Worker;

struct Engine {
    u64 bytes, file_bytes;
    const u8 *file; /* The mapped file of the weights. */
    const u16 *weights[ALL_WEIGHTS];
    u32 vocabulary;
    /* Work in progress. The ticket holds a generation, the number of tasks and the next one. */
    u64 ticket;
    u32 done, sleeping, stop, threads;
    Work work;
    Monitor monitor;
    Thread handles[MAX_THREADS];
    Worker workers[MAX_THREADS];
    /* The texts that are computed together. */
    u32 rows, texts, tiles;
    u32 first[GROUP_TEXTS + 1];
    Tile tile[MAX_TILES];
    /* The layer that is computed now. */
    const u16 *const *layer;
    u32 dim, key_heads, products;
    Product product[3];
    const float *cosine, *sine;
    /* Activations of each token. */
    float *embedded, *x, *y, *z, *ple, *query, *key, *value, *attended, *gate, *up;
    float *key_panels, *value_panels;
    float *turns[2][2]; /* Cosines and sines for the local and the full layers. */
    float *scratch;     /* One part for each thread. */
};

enum { SCRATCH = PANEL * DEPTH + TILE * (MAX_TOKENS + PANEL) };

#ifdef _WIN32
/* The compiler may call these two for loops and structures. */
__attribute__((no_builtin("memset"))) void *memset(void *to, int value, u64 size) {
    for (u64 i = 0; i < size; i++) ((volatile u8 *)to)[i] = (u8)value;
    return to;
}

__attribute__((no_builtin("memcpy"))) void *memcpy(void *to, const void *from, u64 size) {
    for (u64 i = 0; i < size; i++) ((volatile u8 *)to)[i] = ((const u8 *)from)[i];
    return to;
}
#endif

/* ---- Threads ---- */

#define NEXT(ticket) ((u32)(ticket) & 0xfffff)
#define COUNT(ticket) ((u32)((ticket) >> 20) & 0xfffff)
#define GENERATION(ticket) ((ticket) >> 40)

/* Takes tasks until none is left. A task taken with success proves that the work has not changed, so a
   thread that wakes late does no harm and nobody waits for it. */
static void take_tasks(Engine *e, u32 worker) {
    u64 ticket = __atomic_load_n(&e->ticket, __ATOMIC_ACQUIRE);
    while (NEXT(ticket) < COUNT(ticket)) {
        Work work = __atomic_load_n(&e->work, __ATOMIC_RELAXED);
        if (!__atomic_compare_exchange_n(&e->ticket, &ticket, ticket + 1, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
            continue;
        work(e, NEXT(ticket), worker);
        __atomic_fetch_add(&e->done, 1, __ATOMIC_RELEASE);
        ticket = __atomic_load_n(&e->ticket, __ATOMIC_ACQUIRE);
    }
}

static int is_idle(Engine *e, u64 generation) {
    return GENERATION(__atomic_load_n(&e->ticket, __ATOMIC_SEQ_CST)) == generation
        && !__atomic_load_n(&e->stop, __ATOMIC_ACQUIRE);
}

static THREAD worker_main(void *argument) {
    Worker *worker = argument;
    Engine *e = worker->engine;
    u64 generation = 0;
    while (!__atomic_load_n(&e->stop, __ATOMIC_ACQUIRE)) {
        for (u32 i = 0; i < SPINS && is_idle(e, generation); i++) relax();
        if (is_idle(e, generation)) {
            lock(&e->monitor);
            __atomic_fetch_add(&e->sleeping, 1, __ATOMIC_SEQ_CST);
            while (is_idle(e, generation)) wait_change(&e->monitor);
            __atomic_fetch_sub(&e->sleeping, 1, __ATOMIC_SEQ_CST);
            unlock(&e->monitor);
        }
        generation = GENERATION(__atomic_load_n(&e->ticket, __ATOMIC_ACQUIRE));
        take_tasks(e, worker->index);
    }
    return 0;
}

static void wake_all(Engine *e) {
    if (!__atomic_load_n(&e->sleeping, __ATOMIC_SEQ_CST)) return;
    lock(&e->monitor);
    unlock(&e->monitor);
    tell_change(&e->monitor);
}

/* Runs every task of one step and returns when all are done. */
static void run(Engine *e, Work work, u32 tasks) {
    u64 generation = GENERATION(e->ticket) + 1;
    e->done = 0;
    __atomic_store_n(&e->work, work, __ATOMIC_RELAXED);
    __atomic_store_n(&e->ticket, generation << 40 | (u64)tasks << 20, __ATOMIC_SEQ_CST);
    wake_all(e);
    take_tasks(e, 0);
    while (__atomic_load_n(&e->done, __ATOMIC_ACQUIRE) != tasks) relax();
}

/* ---- Numbers ---- */

/* Products and sums are written apart. The option -ffp-contract=fast joins them in one instruction. */
#if defined(__x86_64__) && defined(__clang__)
#pragma clang attribute push(__attribute__((target("avx2,fma"))), apply_to = function)
#elif defined(__x86_64__)
#pragma GCC push_options
#pragma GCC target("avx2,fma")
#endif
#ifdef __clang__
#define UNROLL _Pragma("clang loop unroll(full)")
#else
#define UNROLL _Pragma("GCC unroll 16")
#endif
#define INLINE static inline __attribute__((always_inline))

INLINE v8 load(const float *from) { return *(const v8u *)from; }
INLINE void store(float *to, v8 value) { *(v8u *)to = value; }
INLINE v8 all(float value) { return (v8){value, value, value, value, value, value, value, value}; }
INLINE v8 fma8(v8 a, v8 b, v8 c) { return a * b + c; }
INLINE v8 widen(u16x8 half) { return (v8)(__builtin_convertvector(half, u32x8) << 16); }
INLINE v8 load_half(const u16 *from) { return widen(*(const u16x8u *)from); }

INLINE v8 larger(v8 a, v8 b) {
    i32x8 first = a > b;
    return (v8)((first & (i32x8)a) | (~first & (i32x8)b));
}
INLINE v8 smaller(v8 a, v8 b) { return -larger(-a, -b); }

INLINE float sum(v8 value) {
    float total = 0;
    for (u32 i = 0; i < 8; i++) total += value[i];
    return total;
}

/* The method of the Cephes library: a power of two times a polynomial. */
INLINE v8 exp8(v8 x) {
    x = larger(smaller(x, all(88.0f)), all(-87.3f));
    v8 n = x * all(1.44269504088896341f) + all(12582912.0f); /* The addition rounds to a whole number. */
    n -= all(12582912.0f);
    v8 r = fma8(n, all(-0.693359375f), x);
    r = fma8(n, all(2.12194440e-4f), r);
    v8 p = all(1.9875691500e-4f);
    p = fma8(p, r, all(1.3981999507e-3f));
    p = fma8(p, r, all(8.3334519073e-3f));
    p = fma8(p, r, all(4.1665795894e-2f));
    p = fma8(p, r, all(1.6666665459e-1f));
    p = fma8(p, r, all(5.0000001201e-1f));
    p = fma8(p * r, r, r) + all(1.0f);
    return p * (v8)((__builtin_convertvector(n, i32x8) + 127) << 23);
}

/* z * (1 + tanh(u)) / 2 is z / (1 + exp(-2u)). */
INLINE v8 gelu(v8 z) {
    v8 u = all(0.7978845608028654f) * fma8(all(0.044715f) * z * z, z, z);
    return z / (all(1.0f) + exp8(all(-2.0f) * u));
}

/* to = from * scale / root mean square of from. Without weights the scale is one. */
INLINE void normalize(float *to, const float *from, const u16 *weights, u32 width, float factor) {
    v8 squares = all(0), more = all(0);
    for (u32 i = 0; i < width; i += 16) {
        v8 a = load(from + i) * all(factor), b = load(from + i + 8) * all(factor);
        squares = fma8(a, a, squares);
        more = fma8(b, b, more);
    }
    float root = __builtin_sqrtf(sum(squares + more) / (float)width + EPSILON);
    v8 scale = all(factor / root);
    for (u32 i = 0; i < width; i += 8) {
        v8 value = load(from + i) * scale;
        store(to + i, weights ? value * load_half(weights + i) : value);
    }
}

/* ---- Products of matrices ---- */

INLINE void kernel_rows(u32 rows, const float *x, u64 next_x, const float *panel, u32 depth, float *y,
                        u64 next_y, int add) {
    v8 low[KERNEL_ROWS], high[KERNEL_ROWS];
    UNROLL for (u32 r = 0; r < rows; r++) {
        low[r] = add ? load(y + r * next_y) : all(0);
        high[r] = add ? load(y + r * next_y + 8) : all(0);
    }
    for (u32 i = 0; i < depth; i++) {
        v8 a = load(panel + i * PANEL), b = load(panel + i * PANEL + 8);
        UNROLL for (u32 r = 0; r < rows; r++) {
            v8 value = all(x[r * next_x + i]);
            low[r] = fma8(value, a, low[r]);
            high[r] = fma8(value, b, high[r]);
        }
    }
    UNROLL for (u32 r = 0; r < rows; r++) {
        store(y + r * next_y, low[r]);
        store(y + r * next_y + 8, high[r]);
    }
}

/* Adds x[rows, depth] * panel[depth, 16] to 16 columns of y, or writes it there. */
static void multiply(u32 rows, const float *x, u64 next_x, const float *panel, u32 depth, float *y, u64 next_y,
                     int add) {
    for (; rows >= 6; rows -= 6, x += 6 * next_x, y += 6 * next_y)
        kernel_rows(6, x, next_x, panel, depth, y, next_y, add);
    switch (rows) {
    case 5: kernel_rows(5, x, next_x, panel, depth, y, next_y, add); break;
    case 4: kernel_rows(4, x, next_x, panel, depth, y, next_y, add); break;
    case 3: kernel_rows(3, x, next_x, panel, depth, y, next_y, add); break;
    case 2: kernel_rows(2, x, next_x, panel, depth, y, next_y, add); break;
    case 1: kernel_rows(1, x, next_x, panel, depth, y, next_y, add); break;
    }
}

#define LOW_PAIRS(a, b) __builtin_shufflevector(a, b, 0, 8, 1, 9, 2, 10, 3, 11)
#define HIGH_PAIRS(a, b) __builtin_shufflevector(a, b, 4, 12, 5, 13, 6, 14, 7, 15)

/* Writes 8 rows of weights as 8 columns of a panel. */
INLINE void turn_block(const u16 *from, u64 next, float *panel) {
    u16x8 r[8], s[8];
    UNROLL for (u32 i = 0; i < 8; i++) r[i] = *(const u16x8u *)(from + i * next);
    UNROLL for (u32 step = 0; step < 3; step++) {
        UNROLL for (u32 i = 0; i < 4; i++) {
            s[2 * i] = LOW_PAIRS(r[i], r[i + 4]);
            s[2 * i + 1] = HIGH_PAIRS(r[i], r[i + 4]);
        }
        UNROLL for (u32 i = 0; i < 8; i++) r[i] = s[i];
    }
    UNROLL for (u32 i = 0; i < 8; i++) store(panel + i * PANEL, widen(r[i]));
}

static void product_panel(const Product *p, u32 panel, u32 rows, float *scratch) {
    const u16 *weights = p->weights + (u64)panel * PANEL * p->in;
    for (u32 start = 0; start < p->in; start += DEPTH) {
        for (u32 i = 0; i < DEPTH; i += 8) {
            turn_block(weights + start + i, p->in, scratch + i * PANEL);
            turn_block(weights + 8 * (u64)p->in + start + i, p->in, scratch + i * PANEL + 8);
        }
        multiply(rows, p->x + start, p->in, scratch, DEPTH, p->y + panel * PANEL, p->out, start > 0);
    }
}

static float *scratch_of(Engine *e, u32 worker) { return e->scratch + (u64)worker * SCRATCH; }

/* One panel for each task: the cores have different speeds, and larger tasks would make the fast ones wait. */
static void product_task(Engine *e, u32 task, u32 worker) {
    const Product *p = e->product;
    while (task >= p->out / PANEL) task -= p++->out / PANEL;
    product_panel(p, task, e->rows, scratch_of(e, worker));
}

static void add_product(Engine *e, const u16 *weights, const float *x, u32 in, float *y, u32 out) {
    e->product[e->products++] = (Product){weights, x, y, in, out};
}

static void run_products(Engine *e) {
    u32 tasks = 0;
    for (u32 i = 0; i < e->products; i++) tasks += e->product[i].out / PANEL;
    run(e, product_task, tasks);
    e->products = 0;
}

/* ---- Attention ---- */

/* Turns the two halves of a head by the angles of its position. */
INLINE void turn(float *head, const float *cosine, const float *sine, u32 dim) {
    for (u32 i = 0; i < dim / 2; i += 8) {
        v8 a = load(head + i), b = load(head + dim / 2 + i), c = load(cosine + i), s = load(sine + i);
        store(head + i, a * c - b * s);
        store(head + dim / 2 + i, b * c + a * s);
    }
}

/* Writes the keys as rows of 16 columns and the values as columns, ready to be multiplied. */
static void panel_task(Engine *e, u32 task, u32 worker) {
    (void)worker;
    u32 text = task / e->key_heads, head = task % e->key_heads, dim = e->dim;
    u32 first = e->first[text], rows = e->first[text + 1] - first;
    u64 next = (u64)e->key_heads * dim;
    const float *key = e->key + first * next + head * dim, *value = e->value + first * next + head * dim;
    float *keys = e->key_panels + (first + (u64)text * PANEL) * next + (u64)head * (rows + PANEL) * dim;
    float *values = e->value_panels + first * next + (u64)head * rows * dim;
    for (u32 row = 0; row < rows; row += PANEL)
        for (u32 column = 0; column < PANEL; column++) {
            float *to = keys + (u64)row * dim + column;
            const float *from = key + (row + column) * next;
            for (u32 i = 0; i < dim; i++) to[i * PANEL] = row + column < rows ? from[i] : 0;
        }
    for (u32 row = 0; row < rows; row++)
        for (u32 i = 0; i < dim; i += PANEL) {
            float *to = values + (u64)i * rows + row * PANEL;
            store(to, load(value + row * next + i));
            store(to + 8, load(value + row * next + i + 8));
        }
}

/* Makes the scores from start to end positive with sum one, and the others zero. */
INLINE void softmax(float *score, u32 start, u32 end, u32 width) {
    float highest = score[start], total = 0;
    for (u32 i = 0; i < width; i++)
        if (i < start || i >= end) score[i] = -1e30f;
    v8 most = all(highest), sums = all(0);
    for (u32 i = 0; i < width; i += 8) most = larger(most, load(score + i));
    for (u32 i = 0; i < 8; i++) highest = most[i] > highest ? most[i] : highest;
    for (u32 i = 0; i < width; i += 8) {
        v8 value = load(score + i), chance = exp8(value - all(highest));
        chance = (v8)((i32x8)chance & (value > all(-1e29f)));
        store(score + i, chance);
        sums += chance;
    }
    total = sum(sums);
    for (u32 i = 0; i < width; i += 8) store(score + i, load(score + i) / all(total));
}

static void attention_task(Engine *e, u32 task, u32 worker) {
    const Tile *tile = &e->tile[task / HEADS];
    u32 head = task % HEADS, key_head = head * e->key_heads / HEADS, dim = e->dim;
    u32 first = e->first[tile->text], tokens = e->first[tile->text + 1] - first;
    u32 width = (tokens + PANEL - 1) / PANEL * PANEL;
    u64 next = (u64)HEADS * dim, next_key = (u64)e->key_heads * dim, start = (first + tile->row) * next + head * dim;
    const float *keys = e->key_panels + (first + (u64)tile->text * PANEL) * next_key
        + (u64)key_head * (tokens + PANEL) * dim;
    const float *values = e->value_panels + first * next_key + (u64)key_head * tokens * dim;
    float *scores = scratch_of(e, worker) + PANEL * DEPTH;
    for (u32 i = 0; i < width; i += PANEL)
        multiply(tile->rows, e->query + start, next, keys + (u64)i * dim, dim, scores + i, width, 0);
    int local = dim == LOCAL_DIM;
    for (u32 r = 0; r < tile->rows; r++) {
        u32 row = tile->row + r;
        u32 from = local && row > WINDOW ? row - WINDOW : 0;
        u32 to = local && row + WINDOW + 1 < tokens ? row + WINDOW + 1 : tokens;
        softmax(scores + (u64)r * width, from, to, width);
    }
    for (u32 i = 0; i < dim; i += PANEL)
        multiply(tile->rows, scores, width, values + (u64)i * tokens, tokens, e->attended + start + i, next, 0);
}

/* ---- Steps on blocks of rows ---- */

#define EACH_ROW(row) \
    for (u32 row = task * ROW_BLOCK; row < (task + 1) * ROW_BLOCK && row < e->rows; row++)

static void run_rows(Engine *e, Work work) { run(e, work, (e->rows + ROW_BLOCK - 1) / ROW_BLOCK); }

static void before_attention(Engine *e, u32 task, u32 worker) {
    (void)worker;
    EACH_ROW(row) normalize(e->y + row * HIDDEN, e->x + row * HIDDEN, e->layer[INPUT_NORM], HIDDEN, 1);
}

static u32 text_of(const Engine *e, u32 row) {
    u32 text = 0;
    while (e->first[text + 1] <= row) text++;
    return text;
}

static void turn_heads(Engine *e, u32 task, u32 worker) {
    (void)worker;
    u32 dim = e->dim;
    EACH_ROW(row) {
        u32 position = row - e->first[text_of(e, row)];
        const float *cosine = e->cosine + position * dim / 2, *sine = e->sine + position * dim / 2;
        for (u32 head = 0; head < HEADS; head++) {
            float *query = e->query + ((u64)row * HEADS + head) * dim;
            normalize(query, query, e->layer[QUERY_NORM], dim, 1);
            turn(query, cosine, sine, dim);
        }
        for (u32 head = 0; head < e->key_heads; head++) {
            u64 at = ((u64)row * e->key_heads + head) * dim;
            normalize(e->key + at, e->key + at, e->layer[KEY_NORM], dim, 1);
            turn(e->key + at, cosine, sine, dim);
            normalize(e->value + at, e->value + at, 0, dim, 1);
        }
    }
}

/* x = (x + normalized z) * scale */
INLINE void add_normalized(float *x, float *z, const u16 *weights, float scale) {
    normalize(z, z, weights, HIDDEN, 1);
    for (u32 i = 0; i < HIDDEN; i += 8) store(x + i, (load(x + i) + load(z + i)) * all(scale));
}

static void after_attention(Engine *e, u32 task, u32 worker) {
    (void)worker;
    EACH_ROW(row) {
        float *x = e->x + row * HIDDEN;
        add_normalized(x, e->z + row * HIDDEN, e->layer[AFTER_ATTENTION_NORM], 1);
        normalize(e->y + row * HIDDEN, x, e->layer[BEFORE_MLP_NORM], HIDDEN, 1);
    }
}

static void inside_mlp(Engine *e, u32 task, u32 worker) {
    (void)worker;
    EACH_ROW(row) {
        float *gate = e->gate + row * INNER;
        const float *up = e->up + row * INNER;
        for (u32 i = 0; i < INNER; i += 8) store(gate + i, gelu(load(gate + i)) * load(up + i));
    }
}

static void after_mlp(Engine *e, u32 task, u32 worker) {
    (void)worker;
    EACH_ROW(row) add_normalized(e->x + row * HIDDEN, e->z + row * HIDDEN, e->layer[AFTER_MLP_NORM], 1);
}

/* The part of the embedding that belongs to this layer opens or closes the gate of each number. */
static void inside_ple(Engine *e, u32 task, u32 worker) {
    (void)worker;
    EACH_ROW(row) {
        float *ple = e->ple + row * HIDDEN, *y = e->y + row * HIDDEN;
        normalize(ple, ple, e->weights[PLE_NORM], HIDDEN, PLE_SCALE);
        for (u32 i = 0; i < HIDDEN; i += 8) store(y + i, gelu(load(y + i)) * load(ple + i));
    }
}

static void after_ple(Engine *e, u32 task, u32 worker) {
    (void)worker;
    float scale = half(*e->layer[SCALAR]);
    EACH_ROW(row) add_normalized(e->x + row * HIDDEN, e->z + row * HIDDEN, e->layer[AFTER_PLE_NORM], scale);
}

static void run_layer(Engine *e, u32 index) {
    int full = is_full(index);
    const u16 *const *w = e->layer = e->weights + FIRST_LAYER + index * LAYER_WEIGHTS;
    e->dim = full ? FULL_DIM : LOCAL_DIM;
    e->key_heads = full ? 1 : 2;
    e->cosine = e->turns[full][0];
    e->sine = e->turns[full][1];

    run_rows(e, before_attention);
    add_product(e, w[QUERY], e->y, HIDDEN, e->query, HEADS * e->dim);
    add_product(e, w[KEY], e->y, HIDDEN, e->key, e->key_heads * e->dim);
    add_product(e, w[VALUE], e->y, HIDDEN, e->value, e->key_heads * e->dim);
    run_products(e);
    run_rows(e, turn_heads);
    run(e, panel_task, e->texts * e->key_heads);
    run(e, attention_task, e->tiles * HEADS);
    add_product(e, w[OUTPUT], e->attended, HEADS * e->dim, e->z, HIDDEN);
    run_products(e);
    run_rows(e, after_attention);

    add_product(e, w[GATE], e->y, HIDDEN, e->gate, INNER);
    add_product(e, w[UP], e->y, HIDDEN, e->up, INNER);
    run_products(e);
    run_rows(e, inside_mlp);
    add_product(e, w[DOWN], e->gate, INNER, e->z, HIDDEN);
    run_products(e);
    run_rows(e, after_mlp);

    add_product(e, w[PLE_GATE], e->x, HIDDEN, e->y, HIDDEN);
    add_product(e, e->weights[PLE_PROJECTION] + (u64)index * HIDDEN * HIDDEN, e->embedded, HIDDEN, e->ple, HIDDEN);
    run_products(e);
    run_rows(e, inside_ple);
    add_product(e, w[PLE_OUTPUT], e->y, HIDDEN, e->z, HIDDEN);
    run_products(e);
    run_rows(e, after_ple);
}

/* ---- Texts ---- */

static void look_up(Engine *e, const u32 *tokens) {
    for (u32 row = 0; row < e->rows; row++) {
        const u16 *weights = e->weights[EMBEDDINGS] + (u64)tokens[row] * HIDDEN;
        for (u32 i = 0; i < HIDDEN; i += 8) {
            v8 value = load_half(weights + i) * all(EMBEDDING_SCALE);
            store(e->embedded + (u64)row * HIDDEN + i, value);
            store(e->x + (u64)row * HIDDEN + i, value);
        }
    }
}

/* The mean of the projected tokens is the projection of their mean. */
static void write_vector(Engine *e, u32 text, float *vector) {
    float *mean = e->y;
    for (u32 i = 0; i < HIDDEN; i++) mean[i] = 0;
    for (u32 row = e->first[text]; row < e->first[text + 1]; row++) {
        normalize(e->z, e->x + (u64)row * HIDDEN, e->weights[LAST_NORM], HIDDEN, 1);
        for (u32 i = 0; i < HIDDEN; i += 8) store(mean + i, load(mean + i) + load(e->z + i));
    }
    float squares = 0;
    for (u32 i = 0; i < VECTOR; i++) {
        const u16 *weights = e->weights[VECTOR_PROJECTION] + (u64)i * HIDDEN;
        v8 total = all(0);
        for (u32 j = 0; j < HIDDEN; j += 8) total = fma8(load(mean + j), load_half(weights + j), total);
        vector[i] = sum(total);
        squares += vector[i] * vector[i];
    }
    float length = __builtin_sqrtf(squares);
    for (u32 i = 0; i < VECTOR; i++) vector[i] /= length;
}

/* Puts as many texts together as the caches like. Returns how many. */
static u32 choose_group(Engine *e, const u32 *lengths, u32 texts) {
    e->rows = e->texts = e->tiles = 0;
    while (e->texts < texts && e->texts < GROUP_TEXTS) {
        u32 length = lengths[e->texts];
        if (e->texts && e->rows + length > GROUP_TOKENS) break;
        for (u32 row = 0; row < length; row += TILE)
            e->tile[e->tiles++] = (Tile){e->texts, row, length - row < TILE ? length - row : TILE};
        e->first[e->texts++] = e->rows;
        e->rows += length;
    }
    e->first[e->texts] = e->rows;
    return e->texts;
}

#if defined(__x86_64__) && defined(__clang__)
#pragma clang attribute pop
#elif defined(__x86_64__)
#pragma GCC pop_options
#endif

#ifdef __x86_64__

static void cpuid(u32 leaf, u32 *a, u32 *b, u32 *c) {
    u32 d;
    __asm__("cpuid" : "=a"(*a), "=b"(*b), "=c"(*c), "=d"(d) : "a"(leaf), "c"(0));
}

/* The processor and the system must know the 256-bit vectors. */
static int has_vectors(void) {
    u32 a, b, c, low, high;
    cpuid(0, &a, &b, &c);
    if (a < 7) return 0;
    cpuid(1, &a, &b, &c);
    u32 needed = 1u << 12 | 1u << 27 | 1u << 28; /* FMA, XGETBV and AVX */
    if ((c & needed) != needed) return 0;
    __asm__("xgetbv" : "=a"(low), "=d"(high) : "c"(0));
    if ((low & 6) != 6) return 0;
    cpuid(7, &a, &b, &c);
    return b >> 5 & 1;
}
#else
static int has_vectors(void) { return 1; }
#endif

EXPORT void gc_embed_close(Engine *e) {
    __atomic_store_n(&e->stop, 1, __ATOMIC_SEQ_CST);
    lock(&e->monitor);
    unlock(&e->monitor);
    tell_change(&e->monitor);
    for (u32 i = 1; i < e->threads; i++) join_thread(e->handles[i]);
    unmap_file(e->file, e->file_bytes);
    give_memory(e, e->bytes);
}

/* `places` holds the first byte of every weight in the file, which the caller has checked. `frequencies` holds
   the 128 of the local layers and then the 256 of the full ones. Returns 0 when this computer cannot do it. */
EXPORT Engine *gc_embed_open(const path_char *path, const u64 *places, u32 vocabulary, const float *frequencies,
                             u32 threads) {
    if (!has_vectors()) return 0;
    threads = threads < 1 ? 1 : threads > MAX_THREADS ? MAX_THREADS : threads;
    u64 rows = MAX_TOKENS, numbers[] = {
        rows * HIDDEN, rows * HIDDEN, rows * HIDDEN, rows * HIDDEN, rows * HIDDEN, rows * INNER, rows * HIDDEN,
        rows * HIDDEN, rows * INNER, rows * INNER, rows * INNER, (rows + GROUP_TEXTS * PANEL) * HIDDEN,
        rows * HIDDEN, rows * LOCAL_DIM / 2, rows * LOCAL_DIM / 2, rows * FULL_DIM / 2, rows * FULL_DIM / 2,
        (u64)threads * SCRATCH,
    };
    u64 head = (sizeof(Engine) + 63) / 64 * 64, total = head;
    for (u32 i = 0; i < sizeof numbers / sizeof *numbers; i++) total += numbers[i] * sizeof(float);
    Engine *e = take_memory(total);
    if (!e) return 0;
    e->bytes = total;
    e->file = map_file(path, &e->file_bytes);
    if (!e->file) {
        give_memory(e, total);
        return 0;
    }
    start_monitor(&e->monitor);
    e->vocabulary = vocabulary;
    float **parts[] = {
        &e->embedded, &e->x, &e->y, &e->z, &e->ple, &e->query, &e->key, &e->value, &e->attended, &e->gate, &e->up,
        &e->key_panels, &e->value_panels, &e->turns[0][0], &e->turns[0][1], &e->turns[1][0], &e->turns[1][1],
        &e->scratch,
    };
    float *part = (float *)((u8 *)e + head);
    for (u32 i = 0; i < sizeof parts / sizeof *parts; i++) {
        *parts[i] = part;
        part += numbers[i];
    }
    for (u32 i = 0; i < ALL_WEIGHTS; i++) e->weights[i] = (const u16 *)(e->file + places[i]);
    for (int full = 0; full < 2; full++) fill_turns(frequencies, full, e->turns[full][0], e->turns[full][1]);
    e->threads = 1;
    for (u32 i = 1; i < threads; i++) {
        e->workers[i] = (Worker){e, i};
        if (!start_thread(&e->handles[i], worker_main, &e->workers[i])) break;
        e->threads++;
    }
    return e;
}

/* Writes one normalized vector of 768 numbers for each text. Returns 0, or 1 for a text that is empty, too
   long or has an unknown token. One call at a time. */
EXPORT int gc_embed_run(Engine *e, const u32 *tokens, const u32 *lengths, u32 texts, float *vectors) {
    if (!count_tokens(tokens, lengths, texts, e->vocabulary)) return 1;
    while (texts) {
        u32 group = choose_group(e, lengths, texts);
        look_up(e, tokens);
        for (u32 i = 0; i < LAYERS; i++) run_layer(e, i);
        for (u32 i = 0; i < group; i++) write_vector(e, i, vectors + (u64)i * VECTOR);
        tokens += e->rows;
        lengths += group;
        vectors += (u64)group * VECTOR;
        texts -= group;
    }
    return 0;
}

#endif
