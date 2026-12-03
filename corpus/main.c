/* main.c — links corpus.c into a real PE with imports, so the map has
 * sections, symbols, imports and strings to show. */
#include <stdio.h>
#include <stdint.h>

int64_t add3(int64_t, int64_t, int64_t);
int64_t stack_math(int64_t, int64_t);
uint32_t crc32_step(uint32_t, uint32_t);
int32_t fib(int32_t);

int main(void) {
    printf("add3=%lld stack_math=%lld crc=%u fib=%d\n",
           (long long)add3(1, 2, 3),
           (long long)stack_math(7, 5),
           crc32_step(0xFFFFFFFFu, 0x31u),
           fib(10));
    return 0;
}
