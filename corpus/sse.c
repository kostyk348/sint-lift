/* sse.c — targets for SSE arithmetic, x87 (long double) and jump tables. */
#include <stdint.h>

float f_mix(float a, float b, float c) { return (a * b + c) / (a + 1.0f); }

double d_mix(double a, double b) { return a * b - a / b; }

float f_sum(const float *p, int n) {
    float s = 0.0f;
    for (int i = 0; i < n; i++) s += p[i];
    return s;
}

double d_dot(const double *a, const double *b, int n) {
    double s = 0.0;
    for (int i = 0; i < n; i++) s += a[i] * b[i];
    return s;
}

/* forces a jump table */
int dispatch(int x) {
    switch (x) {
        case 0: return 11;
        case 1: return 23;
        case 2: return 37;
        case 3: return 41;
        case 4: return 59;
        case 5: return 61;
        case 6: return 73;
        case 7: return 89;
        case 8: return 97;
        case 9: return 101;
        default: return -1;
    }
}

/* sparse switch: usually a compare chain, sometimes a table */
int dispatch_sparse(int x) {
    switch (x) {
        case 1: return 5;
        case 100: return 7;
        case 1000: return 11;
        case 10000: return 13;
        default: return 0;
    }
}

long double ld_mix(long double a, long double b) { return a * b + a / b; }

long double ld_sum(const long double *p, int n) {
    long double s = 0.0L;
    for (int i = 0; i < n; i++) s += p[i];
    return s;
}

float f_to_i(float x) { return (float)(int)x; }
double i_to_d(int64_t x) { return (double)x; }
float d_to_f(double x) { return (float)x; }

/* double-in/double-out wrappers so the x87 path can be tested over the ABI */
double w_ld_mix(double a, double b) { return (double)ld_mix((long double)a, (long double)b); }

double w_ld_sum(const double *p, int n) {
    volatile long double s = 0.0L;
    for (int i = 0; i < n; i++) s += (long double)p[i];
    return (double)s;
}

/* each arm calls a distinct function: forces a real jump table */
__attribute__((noinline)) static int h0(int x) { return x + 1; }
__attribute__((noinline)) static int h1(int x) { return x * 2; }
__attribute__((noinline)) static int h2(int x) { return x - 3; }
__attribute__((noinline)) static int h3(int x) { return x ^ 4; }
__attribute__((noinline)) static int h4(int x) { return x | 5; }
__attribute__((noinline)) static int h5(int x) { return x & 6; }
__attribute__((noinline)) static int h6(int x) { return x << 1; }
__attribute__((noinline)) static int h7(int x) { return x >> 1; }
__attribute__((noinline)) static int h8(int x) { return -x; }
__attribute__((noinline)) static int h9(int x) { return ~x; }

int dispatch_call(int x, int y) {
    switch (x) {
        case 0: return h0(y);
        case 1: return h1(y);
        case 2: return h2(y);
        case 3: return h3(y);
        case 4: return h4(y);
        case 5: return h5(y);
        case 6: return h6(y);
        case 7: return h7(y);
        case 8: return h8(y);
        case 9: return h9(y);
        default: return -1;
    }
}
