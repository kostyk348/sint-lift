/* sse_main.c — keeps every target function alive in a linked image. */
#include <stdio.h>
#include <stdint.h>

float f_mix(float, float, float);
double d_mix(double, double);
float f_sum(const float *, int);
double d_dot(const double *, const double *, int);
int dispatch(int);
int dispatch_sparse(int);
int dispatch_call(int, int);
long double ld_mix(long double, long double);
long double ld_sum(const long double *, int);
double w_ld_mix(double, double);
double w_ld_sum(const double *, int);
float f_to_i(float);
double i_to_d(int64_t);
float d_to_f(double);

int main(void) {
    float f[4] = {1.5f, 2.5f, -3.0f, 0.25f};
    double a[3] = {1.5, -2.0, 4.0}, b[3] = {0.5, 3.0, -1.0};
    long double l[3] = {1.5L, 2.25L, -0.75L};
    printf("%g %g %g %g %d %d %Lg %Lg %g %g %g\n",
           f_mix(1.5f, 2.5f, 0.25f), d_mix(1.5, 2.0), f_sum(f, 4),
           d_dot(a, b, 3), dispatch(3), dispatch_sparse(1000), dispatch_call(4, 7),
           ld_mix(1.5L, 2.5L), ld_sum(l, 3), f_to_i(3.75f),
           i_to_d(42), d_to_f(0.5));
    return 0;
}
