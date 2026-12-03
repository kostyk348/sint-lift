/* corpus.c — target functions for the ASM -> S-expression lifter.
 * Built with: gcc -O2 -g -fno-asynchronous-unwind-tables -c corpus.c
 * All functions are leaf arithmetic/bit-twiddling so lifting is decidable.
 */
#include <stdint.h>

int64_t add3(int64_t a, int64_t b, int64_t c) { return a + b + c; }

int64_t mul_add(int64_t a, int64_t b, int64_t c) { return a * b + c; }

int64_t clamp64(int64_t v, int64_t lo, int64_t hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

uint32_t popcount32(uint32_t x) {
    uint32_t c = 0;
    while (x) { c += x & 1u; x >>= 1; }
    return c;
}

int64_t max3(int64_t a, int64_t b, int64_t c) {
    int64_t m = a;
    if (b > m) m = b;
    if (c > m) m = c;
    return m;
}

int64_t sign_scale(int64_t x) { return (x < 0) ? -x * 2 : x * 3; }

uint32_t crc32_step(uint32_t crc, uint32_t b) {
    uint32_t c = crc ^ b;
    for (int i = 0; i < 8; i++)
        c = (c & 1u) ? (c >> 1) ^ 0xEDB88320u : (c >> 1);
    return c;
}

int32_t sum_to(int32_t n) {
    int32_t s = 0;
    for (int32_t i = 1; i <= n; i++) s += i;
    return s;
}

int64_t absdiff(int64_t a, int64_t b) {
    int64_t d = a - b;
    return d < 0 ? -d : d;
}

uint32_t rotl32(uint32_t x, uint32_t n) {
    n &= 31u;
    return n ? ((x << n) | (x >> (32u - n))) : x;
}

int64_t byteswap16(int64_t v) {
    return (int64_t)(uint16_t)(((uint16_t)v >> 8) | ((uint16_t)v << 8));
}

int32_t fib(int32_t n) {
    int32_t a = 0, b = 1;
    while (n > 0) { int32_t t = a + b; a = b; b = t; n--; }
    return a;
}

/* uses stack memory: array sum, forces rsp/rbp addressing */
int64_t sum_array(const int32_t *p, int32_t n) {
    int64_t s = 0;
    for (int32_t i = 0; i < n; i++) s += p[i];
    return s;
}

/* uses stack frame locals */
int64_t stack_math(int64_t a, int64_t b) {
    int64_t t[4];
    t[0] = a + b;
    t[1] = a - b;
    t[2] = a * b;
    t[3] = t[0] ^ t[1];
    return t[3] + t[2];
}
