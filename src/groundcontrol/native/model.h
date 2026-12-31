/* The shape of google/embeddinggemma-2 and the order of its weights (S083). embedder.py compares them with the file. */

#ifndef GROUNDCONTROL_MODEL_H
#define GROUNDCONTROL_MODEL_H

#include "platform.h"

enum { LAYERS = 24, HIDDEN = 512, INNER = 2048, HEADS = 4, VECTOR = 768, WINDOW = 512 };
enum { LOCAL_DIM = 256, FULL_DIM = 512, FULL_EVERY = 6, MAX_TOKENS = 2048 };
#define EMBEDDING_SCALE 22.627416997969522f /* sqrt(512) */
#define PLE_SCALE 0.04419417382415922f      /* 1 / sqrt(512) */

enum { EMBEDDINGS, VECTOR_PROJECTION, LAST_NORM, PLE_PROJECTION, PLE_NORM, FIRST_LAYER };
enum {
    INPUT_NORM, AFTER_ATTENTION_NORM, BEFORE_MLP_NORM, AFTER_MLP_NORM, AFTER_PLE_NORM,
    QUERY, KEY, VALUE, OUTPUT, GATE, UP, DOWN, PLE_GATE, PLE_OUTPUT, QUERY_NORM, KEY_NORM, SCALAR,
    LAYER_WEIGHTS
};
enum { ALL_WEIGHTS = FIRST_LAYER + LAYERS * LAYER_WEIGHTS };

static inline int is_full(u32 layer) { return layer % FULL_EVERY == FULL_EVERY - 1; }

static inline float half(u16 value) {
    union { u32 bits; float number; } both = {(u32)value << 16};
    return both.number;
}

/* Cosine and sine of an angle, in double precision. */
static inline void circle(double angle, float *cosine, float *sine) {
    double quarter = (double)(i64)(angle * 0.63661977236758134308 + 0.5); /* Angles are never negative. */
    double r = angle - quarter * 1.57079632679489655800 - quarter * 6.12323399573676603587e-17;
    double square = r * r, s = 0, c = 0;
    for (int i = 9; i > 0; i--) {
        s = (1 + s) * -square / (2 * i * (2 * i + 1));
        c = (1 + c) * -square / (2 * i * (2 * i - 1));
    }
    s = r * (1 + s);
    c = 1 + c;
    switch ((u32)quarter & 3) {
    case 0: *cosine = (float)c, *sine = (float)s; break;
    case 1: *cosine = (float)-s, *sine = (float)c; break;
    case 2: *cosine = (float)-c, *sine = (float)-s; break;
    default: *cosine = (float)s, *sine = (float)-c;
    }
}

/* Fills the turns of every position. `frequencies` holds the 128 of the local layers, then the 256 of the full ones. */
static inline void fill_turns(const float *frequencies, int full, float *cosines, float *sines) {
    u32 count = (full ? FULL_DIM : LOCAL_DIM) / 2;
    for (u32 row = 0; row < MAX_TOKENS; row++)
        for (u32 i = 0; i < count; i++) {
            float angle = (float)row * frequencies[full * LOCAL_DIM / 2 + i];
            circle(angle, cosines + row * count + i, sines + row * count + i);
        }
}

/* Returns the number of tokens, or zero for a text that is empty, too long or has an unknown token. */
static inline u64 count_tokens(const u32 *tokens, const u32 *lengths, u32 texts, u32 vocabulary) {
    u64 total = 0;
    for (u32 i = 0; i < texts; i++) {
        if (!lengths[i] || lengths[i] > MAX_TOKENS) return 0;
        total += lengths[i];
    }
    for (u64 i = 0; i < total; i++)
        if (tokens[i] >= vocabulary) return 0;
    return total;
}

#endif
