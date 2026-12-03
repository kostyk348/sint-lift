/* generated host stub for a lifted module */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

extern uint64_t sl_call(int i, uint64_t a, uint64_t b, uint64_t c, uint64_t d);
extern unsigned char *sl_mem_base(void);
extern unsigned sl_mem_size(void);
extern int sl_count(void);
extern const char *sl_name(int i);

static const unsigned char IMAGE[1] = {
  0x00,
};

static int index_of(const char *name) {
  for (int i = 0; i < sl_count(); i++)
    if (strcmp(sl_name(i), name) == 0) return i;
  return -1;
}

int main(int argc, char **argv) {
  const char *entry = "fib";
  memcpy(sl_mem_base(), IMAGE, sizeof IMAGE);
  int idx = index_of(entry);
  if (idx < 0) { fprintf(stderr, "no such function: %s\n", entry); return 2; }
  uint64_t a[4] = {0xaull, 0x0ull, 0x0ull, 0x0ull};
  for (int i = 0; i < 4; i++)
    if (i + 1 < argc) a[i] = strtoull(argv[i + 1], 0, 0);
  uint64_t r = sl_call(idx, a[0], a[1], a[2], a[3]);
  printf("%s(%llu, %llu, %llu, %llu) = %llu (0x%llx)\n",
         entry, (unsigned long long)a[0], (unsigned long long)a[1],
         (unsigned long long)a[2], (unsigned long long)a[3],
         (unsigned long long)r, (unsigned long long)r);
  return 0;
}
