/* driver for the IR->C path: calls sl_call() from the generated module. */
#include <stdint.h>
#include <stdio.h>
#include "vectors.h"

uint64_t sl_call(int i, uint64_t a, uint64_t b, uint64_t c, uint64_t d);
void sl_mem_reset(void);
unsigned char *sl_mem_base(void);

#define PTR_BASE 0x10000

int main(void) {
  for (int f = 0; f < NF; f++) {
    for (int v = 0; v < NV; v++) {
      uint64_t a[4] = {0, 0, 0, 0};
      for (int i = 0; i < NARGS[f]; i++) a[i] = VECS[f][v][i];
      sl_mem_reset();
      int pa = PTR_ARG[f];
      if (pa >= 0) {
        int n = (int)(uint32_t)a[PTR_LEN[f]];
        uint32_t seed = (uint32_t)a[pa];
        int32_t *p = (int32_t *)(sl_mem_base() + PTR_BASE);
        for (int i = 0; i < n && i < 16000; i++)
          p[i] = (int32_t)((uint32_t)i * 2654435761u + seed) ^ (int32_t)(seed << 7);
        (void)p;
        a[pa] = PTR_BASE;   /* addresses passed to lifted code are MEM offsets */
      }
      uint64_t r = sl_call(f, a[0], a[1], a[2], a[3]);
      printf("%d %d 0x%016llx\n", f, v, (unsigned long long)r);
    }
  }
  return 0;
}
