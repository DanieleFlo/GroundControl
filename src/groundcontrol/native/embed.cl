/* The steps of the model for graphics cards (S083), written once for OpenCL and Metal.

   opencl.c and metal.m put a few lines before this text, which give each language its own words for:
   KERNEL_ITEMS, BEGIN, BUFFER, SHARED, PARAMS, BARRIER, FLOAT and FLOAT4 (from the upper half of the bits).
   The formulas are adapted from ExMekh-core, whose license is in LICENSE.ds4. */

/* First places are in numbers of the buffer, and `extra` belongs to each step. */
typedef struct {
    uint rows, in, out, heads, weights, first, extra;
    float scale;
} Params;

#define SIDE 32 /* A group computes 32 rows and 32 columns. */
#define KEYS 2048
#define ITEMS 32

/* y[rows, out] = x[rows, in] * weights[out, in] transposed. Groups of 8 x 8, each item has 4 x 4 results. */
kernel void product(BUFFER const float *x, BUFFER const ushort *weights, BUFFER float *y, PARAMS KERNEL_ITEMS) {
    BEGIN
    SHARED float4 left[SIDE][SIDE / 4];
    SHARED float4 right[SIDE][SIDE / 4];
    uint column = GROUP_X * SIDE, row = GROUP_Y * SIDE, item = INSIDE_Y * 8 + INSIDE_X;
    uint line = item / 2, start = item % 2 * (SIDE / 2);
    float4 total[4];
    for (uint r = 0; r < 4; r++) total[r] = 0.0f;
    BUFFER const float *from = x + p.first + (row + line) * p.in;
    BUFFER const ushort *weight = weights + p.weights + (column + line) * p.in;
    for (uint block = 0; block < p.in; block += SIDE) {
        for (uint i = 0; i < SIDE / 2; i += 4) {
            float4 value = 0.0f;
            if (row + line < p.rows) value = *(BUFFER const float4 *)(from + block + start + i);
            left[line][(start + i) / 4] = value;
        }
        for (uint i = 0; i < SIDE / 2; i++)
            ((SHARED float *)right)[(start + i) * SIDE + line] = FLOAT(weight[block + start + i]);
        BARRIER;
        for (uint k = 0; k < SIDE; k++) {
            float4 value = right[k][INSIDE_X];
            for (uint r = 0; r < 4; r++) total[r] += ((SHARED const float *)left[INSIDE_Y * 4 + r])[k] * value;
        }
        BARRIER;
    }
    for (uint r = 0; r < 4; r++) {
        uint to = row + INSIDE_Y * 4 + r;
        if (to < p.rows) *(BUFFER float4 *)(y + to * p.out + column + INSIDE_X * 4) = total[r];
    }
}

/* y = x * scale / root mean square of x, times the weights when `extra` is one. */
kernel void normalize_rows(BUFFER const float *x, BUFFER const ushort *weights, BUFFER float *y,
                           PARAMS KERNEL_ITEMS) {
    BEGIN
    if (AT_X >= p.rows) return;
    BUFFER const float4 *from = (BUFFER const float4 *)(x + AT_X * p.in);
    BUFFER const ushort4 *weight = (BUFFER const ushort4 *)(weights + p.weights);
    BUFFER float4 *to = (BUFFER float4 *)(y + AT_X * p.in);
    float squares = 0.0f;
    for (uint i = 0; i < p.in / 4; i++) squares += dot(from[i] * p.scale, from[i] * p.scale);
    float scale = p.scale / sqrt(squares / (float)p.in + 1e-6f);
    for (uint i = 0; i < p.in / 4; i++) {
        float4 value = from[i] * scale;
        to[i] = p.extra ? value * FLOAT4(weight[i]) : value;
    }
}

/* Turns the two halves of each head by the angles of its position. `spans` has the first and the end row of
   the text of each row. */
kernel void turn_heads(BUFFER float *heads, BUFFER const float *turns, BUFFER const uint *spans,
                       PARAMS KERNEL_ITEMS) {
    BEGIN
    uint row = AT_X / p.heads;
    if (row >= p.rows) return;
    uint quarter = p.in / 8, position = row - spans[2 * row];
    BUFFER float4 *head = (BUFFER float4 *)(heads + AT_X * p.in);
    BUFFER const float4 *cosine = (BUFFER const float4 *)(turns + position * p.in / 2);
    BUFFER const float4 *sine = (BUFFER const float4 *)(turns + (KEYS + position) * p.in / 2);
    for (uint i = 0; i < quarter; i++) {
        float4 a = head[i], b = head[quarter + i];
        head[i] = a * cosine[i] - b * sine[i];
        head[quarter + i] = b * cosine[i] + a * sine[i];
    }
}

/* One group for each row and head. `heads` are those of the keys, `in` the size of a head, and `extra` the
   distance that a row can see. */
kernel void attend(BUFFER const float *queries, BUFFER const float *keys, BUFFER const float *values,
                   BUFFER float *y, BUFFER const uint *spans, PARAMS KERNEL_ITEMS) {
    BEGIN
    SHARED float scores[KEYS];
    SHARED float4 query[128];
    SHARED float parts[ITEMS];
    uint row = GROUP_X / 4, head = GROUP_X % 4, item = INSIDE_X, quarter = p.in / 4;
    uint first = spans[2 * row], end = spans[2 * row + 1];
    if (row > first + p.extra) first = row - p.extra;
    if (end > row + p.extra + 1) end = row + p.extra + 1;
    uint count = end - first, next = p.heads * quarter, start = head * p.heads / 4 * quarter;
    BUFFER const float4 *from = (BUFFER const float4 *)queries + GROUP_X * quarter;
    BUFFER const float4 *key = (BUFFER const float4 *)keys + first * next + start;
    BUFFER const float4 *value = (BUFFER const float4 *)values + first * next + start;
    for (uint i = item; i < quarter; i += ITEMS) query[i] = from[i];
    BARRIER;
    float highest = -1e30f;
    for (uint j = item; j < count; j += ITEMS) {
        float score = 0.0f;
        for (uint i = 0; i < quarter; i++) score += dot(query[i], key[j * next + i]);
        scores[j] = score;
        highest = max(highest, score);
    }
    parts[item] = highest;
    BARRIER;
    for (uint i = 0; i < ITEMS; i++) highest = max(highest, parts[i]);
    BARRIER;
    float total = 0.0f;
    for (uint j = item; j < count; j += ITEMS) {
        scores[j] = exp(scores[j] - highest);
        total += scores[j];
    }
    parts[item] = total;
    BARRIER;
    total = 0.0f;
    for (uint i = 0; i < ITEMS; i++) total += parts[i];
    for (uint i = item; i < quarter; i += ITEMS) {
        float4 sum = 0.0f;
        for (uint j = 0; j < count; j++) sum += scores[j] * value[j * next + i];
        ((BUFFER float4 *)y)[GROUP_X * quarter + i] = sum / total;
    }
}

/* x = (x + normalized z) * scale */
kernel void add_normalized(BUFFER float *x, BUFFER const float *z, BUFFER const ushort *weights,
                           PARAMS KERNEL_ITEMS) {
    BEGIN
    if (AT_X >= p.rows) return;
    BUFFER const float4 *from = (BUFFER const float4 *)(z + AT_X * p.in);
    BUFFER const ushort4 *weight = (BUFFER const ushort4 *)(weights + p.weights);
    BUFFER float4 *to = (BUFFER float4 *)(x + AT_X * p.in);
    float squares = 0.0f;
    for (uint i = 0; i < p.in / 4; i++) squares += dot(from[i], from[i]);
    float scale = 1.0f / sqrt(squares / (float)p.in + 1e-6f);
    for (uint i = 0; i < p.in / 4; i++) to[i] = (to[i] + from[i] * scale * FLOAT4(weight[i])) * p.scale;
}

/* gate = gelu(gate) * other. z * (1 + tanh(u)) / 2 is z / (1 + exp(-2u)). */
kernel void open_gate(BUFFER float *gate, BUFFER const float *other, PARAMS KERNEL_ITEMS) {
    BEGIN
    if (AT_X >= p.rows) return;
    BUFFER float4 *to = (BUFFER float4 *)(gate + AT_X * p.in);
    BUFFER const float4 *from = (BUFFER const float4 *)(other + AT_X * p.in);
    for (uint i = 0; i < p.in / 4; i++) {
        float4 z = to[i], u = 0.7978845608028654f * (z + 0.044715f * z * z * z), most = 80.0f;
        to[i] = z / (1.0f + exp(min(-2.0f * u, most))) * from[i];
    }
}

/* Adds up the rows of each text. `spans` has the first row of each text and its end. */
kernel void add_rows(BUFFER const float *x, BUFFER const uint *spans, BUFFER float *y, PARAMS KERNEL_ITEMS) {
    BEGIN
    uint text = AT_X / (p.in / 4), column = AT_X % (p.in / 4);
    if (text >= p.rows) return;
    float4 sum = 0.0f;
    for (uint row = spans[2 * text]; row < spans[2 * text + 1]; row++)
        sum += ((BUFFER const float4 *)x)[row * (p.in / 4) + column];
    ((BUFFER float4 *)y)[AT_X] = sum;
}
