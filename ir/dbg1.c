#include <stdio.h>
/* generated from s-expression IR by sint-lift cemit.py */
#include <stdint.h>
#include <string.h>

#define MEMSZ 0x240000u
#define STACK_TOP 0x200000ull

#ifdef _WIN32
#define SL_EXPORT __declspec(dllexport)
#else
#define SL_EXPORT __attribute__((visibility("default")))
#endif

static uint8_t MEM[MEMSZ];

#ifndef IMAGE_BASE
#define IMAGE_BASE 0ull
#endif
static inline size_t sl_off(uint64_t a) {
  return (a >= IMAGE_BASE) ? (size_t)((a - IMAGE_BASE) % MEMSZ) : (size_t)(a % MEMSZ);
}

typedef struct { int cf, zf, sf, of, pf, af, df; } FL;

static inline uint64_t msk(unsigned w) {
  return w == 8 ? ~0ull : (w == 4 ? 0xFFFFFFFFull : (w == 2 ? 0xFFFFull : 0xFFull));
}
static inline uint64_t wrd(uint64_t r, unsigned w) { return r & msk(w); }
static inline void wwr(uint64_t *r, uint64_t v, unsigned w) {
  if (w == 8) *r = v;
  else if (w == 4) *r = (uint32_t)v;          /* 32-bit write zero-extends */
  else if (w == 2) *r = (*r & ~0xFFFFull) | (v & 0xFFFF);
  else *r = (*r & ~0xFFull) | (v & 0xFF);
}
static inline unsigned __int128 ldm128(uint64_t a) {
  unsigned __int128 v; memcpy(&v, MEM + sl_off(a), 16); return v;
}
static inline void stm128(uint64_t a, unsigned __int128 v) {
  memcpy(MEM + sl_off(a), &v, 16);
}
static inline void sl_div(uint64_t hi, uint64_t lo, uint64_t d, int w, uint64_t *q, uint64_t *r) {
  if (w == 8) { unsigned __int128 n = ((unsigned __int128)hi << 64) | lo;
                *q = (uint64_t)(n / d); *r = (uint64_t)(n % d); }
  else { uint64_t n = ((uint64_t)(hi & 0xFFFFFFFFu) << 32) | (lo & 0xFFFFFFFFu);
         *q = (uint32_t)(n / d); *r = (uint32_t)(n % d); }
}
static inline void sl_idiv(int64_t hi, int64_t lo, int64_t d, int w, uint64_t *q, uint64_t *r) {
  if (w == 8) { __int128 n = ((__int128)hi << 64) | (uint64_t)lo;
                *q = (uint64_t)(n / d); *r = (uint64_t)(n % d); }
  else { int64_t n = ((int64_t)(int32_t)hi << 32) | (uint32_t)lo;
         *q = (uint32_t)(n / (int64_t)(int32_t)d); *r = (uint32_t)(n % (int64_t)(int32_t)d); }
}
static inline void sl_xmm_write(unsigned __int128 *x, uint64_t v, unsigned size) {
  unsigned __int128 m = (size == 8) ? (unsigned __int128)0xFFFFFFFFFFFFFFFFull
                                    : (unsigned __int128)0xFFFFFFFFull;
  *x = (*x & ~m) | ((unsigned __int128)v & m);
}
static inline uint64_t ldm(uint64_t a, unsigned w) {
  uint64_t v = 0; memcpy(&v, MEM + sl_off(a), w); return v;
}
static inline void stm(uint64_t a, uint64_t v, unsigned w) {
  memcpy(MEM + sl_off(a), &v, w);
}

static inline uint64_t alu(int op, uint64_t a, uint64_t b, unsigned w, FL *f) {
  uint64_t m = msk(w); int bits = (int)w * 8;
  uint64_t sign = 1ull << (bits - 1);
  uint64_t r;
  a &= m; b &= m;
  switch (op) {
    case 0: { unsigned __int128 t = (unsigned __int128)a + b;
              r = (uint64_t)t & m; f->cf = (t >> bits) != 0;
              f->of = ((a ^ r) & (b ^ r) & sign) != 0;
              f->af = ((a ^ b ^ r) & 0x10) != 0; break; }
    case 1: { r = (a - b) & m; f->cf = a < b;
              f->of = ((a ^ b) & (a ^ r) & sign) != 0;
              f->af = ((a ^ b ^ r) & 0x10) != 0; break; }
    case 2: r = a & b; f->cf = f->of = 0; break;
    case 3: r = a | b; f->cf = f->of = 0; break;
    default: r = a ^ b; f->cf = f->of = 0; break;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & sign) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline uint64_t alu_carry(int op, uint64_t a, uint64_t b, int cin, unsigned w, FL *f) {
  uint64_t m = msk(w); int bits = (int)w * 8;
  uint64_t sign = 1ull << (bits - 1);
  a &= m; b &= m;
  uint64_t r;
  if (op == 0) {                       /* adc */
    unsigned __int128 t = (unsigned __int128)a + b + (unsigned)cin;
    r = (uint64_t)t & m;
    f->cf = (t >> bits) != 0;
    f->of = ((a ^ r) & (b ^ r) & sign) != 0;
    f->af = ((a ^ b ^ r) & 0x10) != 0;
  } else {                             /* sbb */
    unsigned __int128 t = (unsigned __int128)a - b - (unsigned)cin;
    r = (uint64_t)t & m;
    f->cf = ((unsigned __int128)a < (unsigned __int128)b + (unsigned)cin);
    f->of = ((a ^ b) & (a ^ r) & sign) != 0;
    f->af = ((a ^ b ^ r) & 0x10) != 0;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & sign) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline uint64_t shf(int op, uint64_t a, uint64_t cnt, unsigned w, FL *f) {
  int bits = (int)w * 8; uint64_t m = msk(w);
  cnt &= 0x3F;
  a &= m;
  if (op < 3 && cnt == 0) return a;
  if (op >= 3) { cnt %= (unsigned)bits; if (!cnt) return a; }
  uint64_t r;
  switch (op) {
    case 0: r = (a << cnt) & m; f->cf = (cnt <= (unsigned)bits) ? ((a >> (bits - cnt)) & 1) : 0; break;
    case 1: r = a >> cnt; f->cf = (a >> (cnt - 1)) & 1; break;
    case 2: { int64_t sa = (int64_t)(a << (64 - bits)) >> (64 - bits);
              r = ((uint64_t)sa >> cnt) & m; f->cf = (sa >> (cnt - 1)) & 1; break; }
    case 3: r = ((a << cnt) | (a >> (bits - cnt))) & m; f->cf = r & 1; break;
    default: r = ((a >> cnt) | (a << (bits - cnt))) & m; f->cf = (r >> (bits - 1)) & 1; break;
  }
  f->zf = (r & m) == 0;
  f->sf = (r & (1ull << (bits - 1))) != 0;
  f->pf = __builtin_parity(r & 0xFF) ? 0 : 1;
  return r;
}

static inline int cc(int c, const FL *f) {
  switch (c) {
    case 0: return f->zf;   case 1: return !f->zf;
    case 2: return f->sf;   case 3: return !f->sf;
    case 4: return f->of;   case 5: return !f->of;
    case 6: return f->pf;   case 7: return !f->pf;
    case 8: return !f->cf && !f->zf;
    case 9: return !f->cf;  case 10: return f->cf;
    case 11: return f->cf || f->zf;
    case 12: return !f->zf && f->sf == f->of;
    case 13: return f->sf == f->of;
    case 14: return f->sf != f->of;
    default: return f->zf || f->sf != f->of;
  }
}

#define ALU_ADD 0
#define ALU_SUB 1
#define ALU_AND 2
#define ALU_OR  3
#define ALU_XOR 4

uint64_t f_sub_140001B28(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
uint64_t f_sub_140001B28(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rax, (0x5a4dull), 4);
  { uint64_t _a = ldm((0x140000000ull), 2), _b = wrd(rax, 2); (void)alu(ALU_SUB, _a, _b, 2, &F); }
  if (cc(1, &F)) goto b14; else goto b1;
b1: ;
  wwr(&rcx, ((int64_t)(ldm((0x14000003cull), 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rdx, (0x140000000ull), 8);
  { uint64_t _a = wrd(rcx, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  { uint64_t _a = ldm((rcx), 4), _b = (0x4550ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b14; else goto b2;
b2: ;
  wwr(&rax, (0x20bull), 4);
  { uint64_t _a = ldm((rcx + +24), 2), _b = wrd(rax, 2); (void)alu(ALU_SUB, _a, _b, 2, &F); }
  if (cc(1, &F)) goto b14; else goto b3;
b3: ;
  { uint64_t _a = wrd(r8, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&r8, _r, 8); }
  wwr(&rdx, ldm((rcx + +20), 2), 4);
  { uint64_t _a = wrd(rdx, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rdx, _r, 8); }
  { uint64_t _a = wrd(rdx, 8), _b = wrd(rcx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rdx, _r, 8); }
  wwr(&rax, ldm((rcx + +6), 2), 4);
  wwr(&rcx, (rax + rax*4), 8);
  wwr(&r9, (rdx + rcx*8), 8);
  goto b4;
b4: ; printf("[b4] rdx=%#llx r9=%#llx r8=%#llx\n", (unsigned long long)rdx, (unsigned long long)r9, (unsigned long long)r8);
  stm((rsp), wrd(rdx, 8), 8);
  { uint64_t _a = wrd(rdx, 8), _b = wrd(r9, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b8; else goto b5;
b5: ; printf("[b5] va=%#llx size=%#llx\n", (unsigned long long)ldm(rdx+12,4), (unsigned long long)ldm(rdx+8,4));
  wwr(&rcx, ldm((rdx + +12), 4), 4);
  { uint64_t _a = wrd(r8, 8), _b = wrd(rcx, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(10, &F)) goto b7; else goto b6;
b6: ;
  wwr(&rax, ldm((rdx + +8), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rcx, 4);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _a = wrd(r8, 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(10, &F)) goto b9; else goto b7;
b7: ;
  { uint64_t _a = wrd(rdx, 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rdx, _r, 8); }
  goto b4;
b8: ;
  { uint64_t _a = wrd(rdx, 4), _b = wrd(rdx, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rdx, _r, 4); }
  goto b9;
b9: ;
  { uint64_t _a = wrd(rdx, 8), _b = wrd(rdx, 8); (void)alu(ALU_AND, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b11; else goto b10;
b10: ;
  { uint64_t _a = wrd(rax, 1), _b = wrd(rax, 1);
    uint64_t _r = alu(ALU_XOR, _a, _b, 1, &F);
    wwr(&rax, _r, 1); }
  goto b16;
b11: ;
  { uint64_t _a = ldm((rdx + +36), 4), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(13, &F)) goto b13; else goto b12;
b12: ;
  { uint64_t _a = wrd(rax, 1), _b = wrd(rax, 1);
    uint64_t _r = alu(ALU_XOR, _a, _b, 1, &F);
    wwr(&rax, _r, 1); }
  goto b16;
b13: ;
  wwr(&rax, (0x1ull), 1);
  goto b16;
b14: ;
  { uint64_t _a = wrd(rax, 1), _b = wrd(rax, 1);
    uint64_t _r = alu(ALU_XOR, _a, _b, 1, &F);
    wwr(&rax, _r, 1); }
  goto b16;
b15: ;
  { uint64_t _a = wrd(rax, 1), _b = wrd(rax, 1);
    uint64_t _r = alu(ALU_XOR, _a, _b, 1, &F);
    wwr(&rax, _r, 1); }
  goto b16;
b16: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  return rax;
}
unsigned char *sl_mem_base(void) { return MEM; }
