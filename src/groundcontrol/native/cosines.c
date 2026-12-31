/* Compares one vector with many stored ones (S083). */

#include "platform.h"

/* Four numbers of double precision. Every processor with 64 bits can add them, two at a time. */
typedef double d4 __attribute__((vector_size(32), aligned(8)));
typedef float f4 __attribute__((vector_size(16), aligned(4)));

/* Writes the cosine of the angle between `wanted` and each vector, or zero when one of them has no length. */
EXPORT void gc_cosines(const double *wanted, const float *vectors, u32 count, u32 size,
                                      double *cosines) {
    double wanted_squares = 0;
    for (u32 i = 0; i < size; i++) wanted_squares += wanted[i] * wanted[i];
    for (u32 n = 0; n < count; n++, vectors += size) {
        d4 products = {0}, squares = {0};
        double product = 0, square = 0;
        u32 i = 0;
        for (; i + 4 <= size; i += 4) {
            d4 value = __builtin_convertvector(*(const f4 *)(vectors + i), d4);
            products += value * *(const d4 *)(wanted + i);
            squares += value * value;
        }
        for (; i < size; i++) {
            product += vectors[i] * wanted[i];
            square += (double)vectors[i] * vectors[i];
        }
        for (u32 j = 0; j < 4; j++) product += products[j], square += squares[j];
        double lengths = __builtin_sqrt(wanted_squares * square);
        cosines[n] = lengths > 0 ? product / lengths : 0;
    }
}
