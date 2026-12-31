/* The text part of google/embeddinggemma-2 on a graphics card (S083).

   The order of the steps is adapted from ds4_embedding_gemma2.c of ExMekh-core. The license of that code is
   in LICENSE.ds4 next to this file. */

#include "gpu.h"
#include "model.h"

enum { GROUP_TOKENS = 4096, GROUP_TEXTS = 256 };

enum {
    WEIGHTS, EMBEDDED, X, Y, Z, PLE, QUERIES, KEYS, VALUES, ATTENDED, GATES, UPS, LOCAL_TURNS, FULL_TURNS, SPANS,
    TEXT_SPANS, VECTORS, BUFFERS
};

typedef struct {
    u64 bytes, file_bytes;
    const u8 *file;
    void *device;
    void *buffers[BUFFERS];
    const u16 *embeddings;
    u32 vocabulary, rows, texts;
    int failed;
    float scalars[LAYERS];
    u32 places[ALL_WEIGHTS]; /* In the buffer of the weights. */
    float host[GROUP_TOKENS * HIDDEN];
    u32 spans[2 * GROUP_TOKENS], text_spans[2 * GROUP_TEXTS];
} Card;

static u32 weight_size(u32 index) {
    if (index == VECTOR_PROJECTION) return VECTOR * HIDDEN;
    if (index == PLE_PROJECTION) return LAYERS * HIDDEN * HIDDEN;
    if (index < FIRST_LAYER) return index == EMBEDDINGS ? 0 : HIDDEN; /* The embeddings stay in the file. */
    u32 layer = (index - FIRST_LAYER) / LAYER_WEIGHTS;
    u32 dim = is_full(layer) ? FULL_DIM : LOCAL_DIM, key_heads = is_full(layer) ? 1 : 2;
    switch ((index - FIRST_LAYER) % LAYER_WEIGHTS) {
    case QUERY: case OUTPUT: return HEADS * dim * HIDDEN;
    case KEY: case VALUE: return key_heads * dim * HIDDEN;
    case GATE: case UP: case DOWN: return INNER * HIDDEN;
    case PLE_GATE: case PLE_OUTPUT: return HIDDEN * HIDDEN;
    case QUERY_NORM: case KEY_NORM: return dim;
    case SCALAR: return 1;
    default: return HIDDEN;
    }
}

static void run(Card *c, u32 kernel, u32 groups_x, u32 groups_y, Params params, const u32 *used, u32 count) {
    void *buffers[MOST_BUFFERS + 1] = {0};
    for (u32 i = 0; i < count; i++) buffers[i] = c->buffers[used[i]];
    if (!c->failed) c->failed = graphics.run(c->device, kernel, buffers, &params, groups_x, groups_y);
}
#define USED(...) (const u32[]){__VA_ARGS__}, sizeof((const u32[]){__VA_ARGS__}) / sizeof(u32)

static void product(Card *c, u32 weights, u32 x, u32 in, u32 y, u32 out, u32 rows) {
    Params p = {.rows = rows, .in = in, .out = out, .weights = weights};
    run(c, PRODUCT, out / 32, (rows + 31) / 32, p, USED(x, WEIGHTS, y));
}

/* Normalizes `rows` rows of `width` numbers in y. A weight of zero means none. */
static void normalize(Card *c, u32 x, u32 weight, u32 y, u32 rows, u32 width, float scale) {
    Params p = {.rows = rows, .in = width, .scale = scale, .extra = weight != 0};
    if (weight) p.weights = c->places[weight];
    run(c, NORMALIZE, rows, 1, p, USED(x, WEIGHTS, y));
}

static void add_normalized(Card *c, u32 weight, float scale) {
    Params p = {.rows = c->rows, .in = HIDDEN, .weights = c->places[weight], .scale = scale};
    run(c, ADD_NORMALIZED, c->rows, 1, p, USED(X, Z, WEIGHTS));
}

static void open_gate(Card *c, u32 gate, u32 other, u32 width) {
    run(c, OPEN_GATE, c->rows, 1, (Params){.rows = c->rows, .in = width}, USED(gate, other));
}

static void turn(Card *c, u32 buffer, u32 heads, u32 dim) {
    Params p = {.rows = c->rows, .in = dim, .heads = heads};
    run(c, TURN, c->rows * heads, 1, p, USED(buffer, dim == LOCAL_DIM ? LOCAL_TURNS : FULL_TURNS, SPANS));
}

static void run_layer(Card *c, u32 index, float scalar) {
    u32 first = FIRST_LAYER + index * LAYER_WEIGHTS, rows = c->rows;
    const u32 *place = c->places + first;
    u32 dim = is_full(index) ? FULL_DIM : LOCAL_DIM, key_heads = is_full(index) ? 1 : 2;

    normalize(c, X, first + INPUT_NORM, Y, rows, HIDDEN, 1);
    product(c, place[QUERY], Y, HIDDEN, QUERIES, HEADS * dim, rows);
    product(c, place[KEY], Y, HIDDEN, KEYS, key_heads * dim, rows);
    product(c, place[VALUE], Y, HIDDEN, VALUES, key_heads * dim, rows);
    normalize(c, QUERIES, first + QUERY_NORM, QUERIES, rows * HEADS, dim, 1);
    normalize(c, KEYS, first + KEY_NORM, KEYS, rows * key_heads, dim, 1);
    normalize(c, VALUES, 0, VALUES, rows * key_heads, dim, 1);
    turn(c, QUERIES, HEADS, dim);
    turn(c, KEYS, key_heads, dim);
    Params p = {.rows = rows, .in = dim, .heads = key_heads, .extra = is_full(index) ? MAX_TOKENS : WINDOW};
    run(c, ATTEND, rows * HEADS, 1, p, USED(QUERIES, KEYS, VALUES, ATTENDED, SPANS));
    product(c, place[OUTPUT], ATTENDED, HEADS * dim, Z, HIDDEN, rows);
    add_normalized(c, first + AFTER_ATTENTION_NORM, 1);

    normalize(c, X, first + BEFORE_MLP_NORM, Y, rows, HIDDEN, 1);
    product(c, place[GATE], Y, HIDDEN, GATES, INNER, rows);
    product(c, place[UP], Y, HIDDEN, UPS, INNER, rows);
    open_gate(c, GATES, UPS, INNER);
    product(c, place[DOWN], GATES, INNER, Z, HIDDEN, rows);
    add_normalized(c, first + AFTER_MLP_NORM, 1);

    product(c, place[PLE_GATE], X, HIDDEN, Y, HIDDEN, rows);
    product(c, c->places[PLE_PROJECTION] + index * HIDDEN * HIDDEN, EMBEDDED, HIDDEN, PLE, HIDDEN, rows);
    normalize(c, PLE, PLE_NORM, PLE, rows, HIDDEN, PLE_SCALE);
    open_gate(c, Y, PLE, HIDDEN);
    product(c, place[PLE_OUTPUT], Y, HIDDEN, Z, HIDDEN, rows);
    add_normalized(c, first + AFTER_PLE_NORM, scalar);
}

static void send(Card *c, u32 buffer, u64 offset, const void *from, u64 bytes) {
    if (!c->failed) c->failed = graphics.write(c->device, c->buffers[buffer], offset, from, bytes);
}

/* Reads the embeddings of as many texts as fit together. Returns how many. */
static u32 send_group(Card *c, const u32 *tokens, const u32 *lengths, u32 texts) {
    c->rows = c->texts = 0;
    while (c->texts < texts && c->texts < GROUP_TEXTS && c->rows + lengths[c->texts] <= GROUP_TOKENS) {
        u32 first = c->rows, end = first + lengths[c->texts];
        for (; c->rows < end; c->rows++) {
            const u16 *weights = c->embeddings + (u64)tokens[c->rows] * HIDDEN;
            for (u32 i = 0; i < HIDDEN; i++) c->host[c->rows * HIDDEN + i] = half(weights[i]) * EMBEDDING_SCALE;
            c->spans[2 * c->rows] = first;
            c->spans[2 * c->rows + 1] = end;
        }
        c->text_spans[2 * c->texts] = first;
        c->text_spans[2 * c->texts++ + 1] = end;
    }
    u64 bytes = (u64)c->rows * HIDDEN * sizeof(float);
    send(c, EMBEDDED, 0, c->host, bytes);
    send(c, X, 0, c->host, bytes);
    send(c, SPANS, 0, c->spans, (u64)c->rows * 2 * sizeof(u32));
    send(c, TEXT_SPANS, 0, c->text_spans, (u64)c->texts * 2 * sizeof(u32));
    return c->texts;
}

/* The mean of the projected tokens is the projection of their mean, and its length does not matter. */
static void read_vectors(Card *c, float *vectors) {
    normalize(c, X, LAST_NORM, Y, c->rows, HIDDEN, 1);
    Params p = {.rows = c->texts, .in = HIDDEN};
    run(c, ADD_ROWS, c->texts * HIDDEN / 4, 1, p, USED(Y, TEXT_SPANS, Z));
    product(c, c->places[VECTOR_PROJECTION], Z, HIDDEN, VECTORS, VECTOR, c->texts);
    u64 bytes = (u64)c->texts * VECTOR * sizeof(float);
    if (!c->failed) c->failed = graphics.read(c->device, c->buffers[VECTORS], vectors, bytes);
    for (u32 text = 0; text < c->texts && !c->failed; text++, vectors += VECTOR) {
        double squares = 0;
        for (u32 i = 0; i < VECTOR; i++) squares += (double)vectors[i] * vectors[i];
        if (!(squares > 0 && squares < 1e30)) c->failed = 1;
        float length = (float)__builtin_sqrt(squares);
        for (u32 i = 0; i < VECTOR; i++) vectors[i] /= length;
    }
}

EXPORT void gc_gpu_close(Card *c) {
    for (u32 i = 0; i < BUFFERS; i++)
        if (c->buffers[i]) graphics.free_buffer(c->device, c->buffers[i]);
    if (c->device) graphics.close(c->device);
    if (c->file) unmap_file(c->file, c->file_bytes);
    give_memory(c, c->bytes);
}

static int make_buffers(Card *c, u64 weights) {
    const u64 rows = GROUP_TOKENS, numbers[BUFFERS] = {
        [WEIGHTS] = (weights + 1) / 2, [EMBEDDED] = rows * HIDDEN, [X] = rows * HIDDEN, [Y] = rows * HIDDEN,
        [Z] = rows * HIDDEN, [PLE] = rows * HIDDEN, [QUERIES] = rows * INNER, [KEYS] = rows * HIDDEN,
        [VALUES] = rows * HIDDEN, [ATTENDED] = rows * INNER, [GATES] = rows * INNER, [UPS] = rows * INNER,
        [LOCAL_TURNS] = MAX_TOKENS * LOCAL_DIM, [FULL_TURNS] = MAX_TOKENS * FULL_DIM, [SPANS] = rows * 2,
        [TEXT_SPANS] = GROUP_TEXTS * 2, [VECTORS] = GROUP_TEXTS * VECTOR,
    };
    for (u32 i = 0; i < BUFFERS; i++)
        if (!(c->buffers[i] = graphics.make_buffer(c->device, numbers[i] * 4))) return 1;
    return 0;
}

/* `source` is the text of embed.cl. The other arguments are those of gc_embed_open. Returns 0 when no
   graphics card can do the work. */
EXPORT Card *gc_gpu_open(const path_char *path, const u64 *places, u32 vocabulary, const float *frequencies,
                         const char *source, int any) {
    Card *c = take_memory(sizeof(Card));
    if (!c) return 0;
    c->bytes = sizeof(Card);
    c->vocabulary = vocabulary;
    u64 total = 0;
    for (u32 i = 0; i < ALL_WEIGHTS; i++) {
        c->places[i] = (u32)total;
        total += (weight_size(i) + 3) / 4 * 4;
    }
    c->device = graphics.open(source, any);
    c->file = c->device ? map_file(path, &c->file_bytes) : 0;
    if (!c->file || make_buffers(c, total)) {
        gc_gpu_close(c);
        return 0;
    }
    c->embeddings = (const u16 *)(c->file + places[EMBEDDINGS]);
    for (u32 i = 1; i < ALL_WEIGHTS; i++)
        send(c, WEIGHTS, (u64)c->places[i] * 2, c->file + places[i], (u64)weight_size(i) * 2);
    for (int full = 0; full < 2; full++) {
        u32 count = MAX_TOKENS * (full ? FULL_DIM : LOCAL_DIM) / 2;
        fill_turns(frequencies, full, c->host, c->host + count);
        send(c, full ? FULL_TURNS : LOCAL_TURNS, 0, c->host, (u64)count * 2 * sizeof(float));
    }
    for (u32 i = 0; i < LAYERS; i++)
        c->scalars[i] = half(*(const u16 *)(c->file + places[FIRST_LAYER + i * LAYER_WEIGHTS + SCALAR]));
    if (c->failed) {
        gc_gpu_close(c);
        return 0;
    }
    return c;
}

/* As gc_embed_run. Returns 2 when the graphics card has failed. */
EXPORT int gc_gpu_run(Card *c, const u32 *tokens, const u32 *lengths, u32 texts, float *vectors) {
    if (!count_tokens(tokens, lengths, texts, c->vocabulary)) return 1;
    while (texts && !c->failed) {
        u32 group = send_group(c, tokens, lengths, texts);
        for (u32 i = 0; i < LAYERS; i++) run_layer(c, i, c->scalars[i]);
        read_vectors(c, vectors);
        tokens += c->rows;
        lengths += group;
        vectors += (u64)group * VECTOR;
        texts -= group;
    }
    return c->failed ? 2 : 0;
}
