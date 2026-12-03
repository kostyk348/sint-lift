#define IMAGE_BASE 0x140000000ull
/* generated from s-expression IR by sint-lift cemit.py */
#include <stdint.h>
#include <string.h>
#include <math.h>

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
static inline float f32_of(unsigned __int128 v) {
  float f; uint32_t b = (uint32_t)v; memcpy(&f, &b, 4); return f;
}
static inline double f64_of(unsigned __int128 v) {
  double d; uint64_t b = (uint64_t)v; memcpy(&d, &b, 8); return d;
}
static inline void f32_set(unsigned __int128 *v, float f) {
  uint32_t b; memcpy(&b, &f, 4);
  *v = (*v & ~(unsigned __int128)0xFFFFFFFFu) | b;
}
static inline void f64_set(unsigned __int128 *v, double d) {
  uint64_t b; memcpy(&b, &d, 8);
  *v = (*v & ~(unsigned __int128)0xFFFFFFFFFFFFFFFFull) | b;
}
static inline float ldf32(uint64_t a) {
  float f; memcpy(&f, MEM + sl_off(a), 4); return f;
}
static inline double ldf64(uint64_t a) {
  double d; memcpy(&d, MEM + sl_off(a), 8); return d;
}
#define ST0     (ST[TOP - 1])
#define STN(i)  (ST[TOP - 1 - (i)])
#define FPUSH(v) (ST[TOP++] = (v))
#define FPOP()   (ST[--TOP])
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


static uint64_t f___mingw_invalidParameterHandler(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_safe_flush(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_WinMainCRTStartup(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__l_startw(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__l_endw(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_mainCRTStartup(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__l_start(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__l_end(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_check_managed_app(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_duplicate_ppstrings(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_atexit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__weak___register_frame_info_hmod_libgcc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__weak___deregister_frame_info_hmod_libgcc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h0(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h1(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h2(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h3(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h4(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h5(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h6(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h7(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h8(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_h9(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_f_mix(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_d_mix(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_f_sum(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_d_dot(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_dispatch(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_dispatch_sparse(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_ld_mix(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_ld_sum(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_f_to_i(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_i_to_d(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_d_to_f(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_w_ld_mix(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_w_ld_sum(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_dispatch_call(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___main(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__setargv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___tlregdtor(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___dyn_tls_dtor(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__matherr(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___report_error(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___write_memory(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_do_pseudo_reloc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__pei386_runtime_relocator(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___mingw_setusermatherr(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__ValidateImageBase(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__FindPESection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__FindPESectionByName(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___mingw_GetSectionForAddress(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___mingw_GetSectionCount(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__FindPESectionExec(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__GetPEImageBase(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__IsNonwritableInCurrentImage(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___mingw_enum_import_library_names(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f____chkstk_ms(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_vfprintf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_printf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_fprintf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___local_stdio_printf_options(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p___initenv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__amsg_exit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___getmainargs(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_strlen(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_strncmp(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___acrt_iob_func(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p__commode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p__fmode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___stdio_common_vfprintf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_fflush(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_setvbuf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p___argc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p___argv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__cexit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__configure_narrow_argv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__crt_atexit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__exit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__initialize_narrow_environment(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___set_app_type(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__initterm(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__initterm_e(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__set_invalid_parameter_handler(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_abort(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_exit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_signal(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___C_specific_handler(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_memcpy(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___setusermatherr(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__configthreadlocale(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f__set_new_mode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_calloc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_free(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_malloc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___p__environ(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_VirtualQuery(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_VirtualProtect(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_TlsGetValue(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_Sleep(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_SetUnhandledExceptionFilter(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_LoadLibraryA(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_LeaveCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_InitializeCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_GetProcAddress(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_GetModuleHandleA(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_GetLastError(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_FreeLibrary(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_EnterCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_DeleteCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_main(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_register_frame_ctor(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___tmainCRTStartup(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___do_global_ctors(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___mingw_TLScallback(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_mark_section_writable(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f_restore_modified_sections(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_strlen(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_strncmp(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___acrt_iob_func(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___p__commode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___p__fmode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___stdio_common_vfprintf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_fflush(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_setvbuf(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___p___argc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___p___argv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__cexit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__configure_narrow_argv(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__crt_atexit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__exit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__initialize_narrow_environment(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___set_app_type(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__initterm(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__initterm_e(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__set_invalid_parameter_handler(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_abort(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_exit(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_signal(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___C_specific_handler(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_memcpy(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___setusermatherr(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__configthreadlocale(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp__set_new_mode(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_calloc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_free(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_malloc(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp___p__environ(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_VirtualQuery(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_VirtualProtect(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_TlsGetValue(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_Sleep(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_SetUnhandledExceptionFilter(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_LoadLibraryA(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_LeaveCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_InitializeCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_GetProcAddress(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_GetModuleHandleA(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_GetLastError(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_FreeLibrary(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___imp_EnterCriticalSection(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___IAT_start__(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t f___gcc_register_frame(uint64_t, uint64_t, uint64_t, uint64_t);

/* external: __tmainCRTStartup (stub returns 0) */
static uint64_t f___tmainCRTStartup(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __do_global_ctors (stub returns 0) */
static uint64_t f___do_global_ctors(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __mingw_TLScallback (stub returns 0) */
static uint64_t f___mingw_TLScallback(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: mark_section_writable (stub returns 0) */
static uint64_t f_mark_section_writable(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: restore_modified_sections (stub returns 0) */
static uint64_t f_restore_modified_sections(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_strlen (stub returns 0) */
static uint64_t f___imp_strlen(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_strncmp (stub returns 0) */
static uint64_t f___imp_strncmp(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___acrt_iob_func (stub returns 0) */
static uint64_t f___imp___acrt_iob_func(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___p__commode (stub returns 0) */
static uint64_t f___imp___p__commode(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___p__fmode (stub returns 0) */
static uint64_t f___imp___p__fmode(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___stdio_common_vfprintf (stub returns 0) */
static uint64_t f___imp___stdio_common_vfprintf(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_fflush (stub returns 0) */
static uint64_t f___imp_fflush(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_setvbuf (stub returns 0) */
static uint64_t f___imp_setvbuf(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___p___argc (stub returns 0) */
static uint64_t f___imp___p___argc(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___p___argv (stub returns 0) */
static uint64_t f___imp___p___argv(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__cexit (stub returns 0) */
static uint64_t f___imp__cexit(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__configure_narrow_argv (stub returns 0) */
static uint64_t f___imp__configure_narrow_argv(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__crt_atexit (stub returns 0) */
static uint64_t f___imp__crt_atexit(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__exit (stub returns 0) */
static uint64_t f___imp__exit(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__initialize_narrow_environment (stub returns 0) */
static uint64_t f___imp__initialize_narrow_environment(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___set_app_type (stub returns 0) */
static uint64_t f___imp___set_app_type(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__initterm (stub returns 0) */
static uint64_t f___imp__initterm(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__initterm_e (stub returns 0) */
static uint64_t f___imp__initterm_e(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__set_invalid_parameter_handler (stub returns 0) */
static uint64_t f___imp__set_invalid_parameter_handler(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_abort (stub returns 0) */
static uint64_t f___imp_abort(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_exit (stub returns 0) */
static uint64_t f___imp_exit(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_signal (stub returns 0) */
static uint64_t f___imp_signal(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___C_specific_handler (stub returns 0) */
static uint64_t f___imp___C_specific_handler(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_memcpy (stub returns 0) */
static uint64_t f___imp_memcpy(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___setusermatherr (stub returns 0) */
static uint64_t f___imp___setusermatherr(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__configthreadlocale (stub returns 0) */
static uint64_t f___imp__configthreadlocale(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp__set_new_mode (stub returns 0) */
static uint64_t f___imp__set_new_mode(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_calloc (stub returns 0) */
static uint64_t f___imp_calloc(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_free (stub returns 0) */
static uint64_t f___imp_free(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_malloc (stub returns 0) */
static uint64_t f___imp_malloc(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp___p__environ (stub returns 0) */
static uint64_t f___imp___p__environ(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_VirtualQuery (stub returns 0) */
static uint64_t f___imp_VirtualQuery(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_VirtualProtect (stub returns 0) */
static uint64_t f___imp_VirtualProtect(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_TlsGetValue (stub returns 0) */
static uint64_t f___imp_TlsGetValue(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_Sleep (stub returns 0) */
static uint64_t f___imp_Sleep(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_SetUnhandledExceptionFilter (stub returns 0) */
static uint64_t f___imp_SetUnhandledExceptionFilter(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_LoadLibraryA (stub returns 0) */
static uint64_t f___imp_LoadLibraryA(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_LeaveCriticalSection (stub returns 0) */
static uint64_t f___imp_LeaveCriticalSection(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_InitializeCriticalSection (stub returns 0) */
static uint64_t f___imp_InitializeCriticalSection(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_GetProcAddress (stub returns 0) */
static uint64_t f___imp_GetProcAddress(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_GetModuleHandleA (stub returns 0) */
static uint64_t f___imp_GetModuleHandleA(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_GetLastError (stub returns 0) */
static uint64_t f___imp_GetLastError(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_FreeLibrary (stub returns 0) */
static uint64_t f___imp_FreeLibrary(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __imp_EnterCriticalSection (stub returns 0) */
static uint64_t f___imp_EnterCriticalSection(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __IAT_start__ (stub returns 0) */
static uint64_t f___IAT_start__(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }
/* external: __gcc_register_frame (stub returns 0) */
static uint64_t f___gcc_register_frame(uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  (void)a; (void)b; (void)c; (void)d; return 0; }

static uint64_t f___mingw_invalidParameterHandler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___mingw_invalidParameterHandler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  stm((rbp + +32), wrd(r8, 8), 8);
  stm((rbp + +40), wrd(r9, 4), 4);
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_safe_flush(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_safe_flush(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rcx, (0x0ull), 4);
  rax = f_fflush(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_WinMainCRTStartup(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_WinMainCRTStartup(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + -4), (0xffull), 4);
  return rax;
}

static uint64_t f__l_startw(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__l_startw(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, ldm((0x1400054e0ull), 8), 8);
  stm((rax), (0x1ull), 4);
  rax = f___tmainCRTStartup(rcx, rdx, r8, r9);
  stm((rbp + -4), wrd(rax, 4), 4);
  return rax;
}

static uint64_t f__l_endw(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__l_endw(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_mainCRTStartup(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_mainCRTStartup(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + -4), (0xffull), 4);
  return rax;
}

static uint64_t f__l_start(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__l_start(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, ldm((0x1400054e0ull), 8), 8);
  stm((rax), (0x0ull), 4);
  rax = f___tmainCRTStartup(rcx, rdx, r8, r9);
  stm((rbp + -4), wrd(rax, 4), 4);
  return rax;
}

static uint64_t f__l_end(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__l_end(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_check_managed_app(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_check_managed_app(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, ldm((0x1400054f0ull), 8), 8);
  stm((rax), (0x1ull), 4);
  wwr(&rax, ldm((0x140005500ull), 8), 8);
  stm((rax), (0x1ull), 4);
  wwr(&rax, ldm((0x140005510ull), 8), 8);
  stm((rax), (0x1ull), 4);
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax), 2), 4);
  { uint64_t _a = wrd(rax, 2), _b = (0x5a4dull); (void)alu(ALU_SUB, _a, _b, 2, &F); }
  if (cc(0, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x4550ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b4: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -24), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x10bull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b7; else goto b5;
b5: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x20bull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b10; else goto b6;
b6: ;
  goto b13;
b7: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +92), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0xeull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b9; else goto b8;
b8: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b9: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +208), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  wwr(&rax, cc(1, &F), 1);
  wwr(&rax, wrd(rax, 1), 4);
  goto b14;
b10: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  stm((rbp + -32), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +108), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0xeull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b12; else goto b11;
b11: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b12: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +224), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  wwr(&rax, cc(1, &F), 1);
  wwr(&rax, wrd(rax, 1), 4);
  goto b14;
b13: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b14: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_duplicate_ppstrings(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_duplicate_ppstrings(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x48ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rbp, (rsp + +64), 8);
  stm((rbp + +32), wrd(rcx, 4), 4);
  stm((rbp + +40), wrd(rdx, 8), 8);
  wwr(&rax, ldm((rbp + +32), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  { uint64_t _a = wrd(rax, 8), _c = (0x3ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_malloc(rcx, rdx, r8, r9);
  stm((rbp + -16), wrd(rax, 8), 8);
  { uint64_t _a = ldm((rbp + -16), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x1ull), 4);
  goto b8;
b2: ;
  wwr(&rax, ldm((rbp + +40), 8), 8);
  wwr(&rax, ldm((rax), 8), 8);
  stm((rbp + -24), wrd(rax, 8), 8);
  stm((rbp + -4), (0x0ull), 4);
  goto b6;
b3: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rdx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  wwr(&rax, ldm((rax), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_strlen(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 8), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rdx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rbx, (rdx + rax*1), 8);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_malloc(rcx, rdx, r8, r9);
  stm((rbx), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rdx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  wwr(&rax, ldm((rax), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rax, 8); (void)alu(ALU_AND, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b5; else goto b4;
b4: ;
  wwr(&rax, (0x1ull), 4);
  goto b8;
b5: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rdx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  wwr(&rdx, ldm((rax), 8), 8);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rcx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rcx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  wwr(&rax, ldm((rax), 8), 8);
  wwr(&rcx, ldm((rbp + -32), 8), 8);
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_memcpy(rcx, rdx, r8, r9);
  { uint64_t _a = ldm((rbp + -4), 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    stm((rbp + -4), _r, 4); }
  goto b6;
b6: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = ldm((rbp + +32), 4); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(14, &F)) goto b3; else goto b7;
b7: ;
  wwr(&rax, ldm((rbp + -4), 4), 4);
  rax = (uint64_t)(int64_t)(int32_t)(uint32_t)rax;
  wwr(&rdx, (rax*8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rax), (0x0ull), 8);
  wwr(&rax, ldm((rbp + +40), 8), 8);
  wwr(&rdx, ldm((rbp + -16), 8), 8);
  stm((rax), wrd(rdx, 8), 8);
  wwr(&rax, (0x0ull), 4);
  goto b8;
b8: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x48ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbx, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_atexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_atexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__crt_atexit(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__weak___register_frame_info_hmod_libgcc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__weak___register_frame_info_hmod_libgcc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  return rax;
}

static uint64_t f__weak___deregister_frame_info_hmod_libgcc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__weak___deregister_frame_info_hmod_libgcc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h0(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h0(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, (rcx + +1), 4);
  return rax;
}

static uint64_t f_h1(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h1(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, (rcx + rcx*1), 4);
  return rax;
}

static uint64_t f_h2(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h2(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, (rcx + -3), 4);
  return rax;
}

static uint64_t f_h3(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h3(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x4ull);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h4(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h4(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x5ull);
    uint64_t _r = alu(ALU_OR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h5(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h5(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x6ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h6(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h6(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, (rcx + rcx*1), 4);
  return rax;
}

static uint64_t f_h7(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h7(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4), _c = (0x1ull);
    uint64_t _r = shf(2, _a, _c, 4, &F);
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h8(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h8(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4), _r = (0 - _a) & msk(4);
    F.cf = _a != 0; F.of = _a == (1ull << (32 - 1));
    F.zf = _r == 0; F.sf = (_r & (1ull << (32 - 1))) != 0;
    wwr(&rax, _r, 4); }
  return rax;
}

static uint64_t f_h9(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_h9(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 4), 4);
  { uint64_t _a = wrd(rax, 4); wwr(&rax, (~_a) & msk(4), 4); }
  return rax;
}

static uint64_t f_f_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_f_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  f32_set(&xmm1, (float)((f32_of(xmm1) * f32_of(xmm0))));
  f32_set(&xmm0, (float)((f32_of(xmm0) + ldf32((0x140005148ull)))));
  f32_set(&xmm1, (float)((f32_of(xmm1) + f32_of(xmm2))));
  f32_set(&xmm1, (float)((f32_of(xmm1) / f32_of(xmm0))));
xmm0 = (unsigned __int128)(xmm1);
  return rax;
}

static uint64_t f_d_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_d_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
xmm2 = (unsigned __int128)(xmm0);
  f64_set(&xmm2, (double)((f32_of(xmm2) / f32_of(xmm1))));
  f64_set(&xmm0, (double)((f32_of(xmm0) * f32_of(xmm1))));
  f64_set(&xmm0, (double)((f32_of(xmm0) - f32_of(xmm2))));
  return rax;
}

static uint64_t f_f_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_f_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rdx, 4), _b = wrd(rdx, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(15, &F)) goto b5; else goto b1;
b1: ;
  wwr(&rdx, wrd(rdx, 4), 4);
xmm0 = (unsigned __int128)((xmm0 ^ xmm0));
  wwr(&rax, (rcx + rdx*4), 8);
  { uint64_t _a = wrd(rdx, 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rdx, _r, 4); }
  if (cc(0, &F)) goto b3; else goto b2;
b2: ;
  f32_set(&xmm0, (float)((f32_of(xmm0) + ldf32((rcx)))));
  { uint64_t _a = wrd(rcx, 8), _b = (0x4ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  { uint64_t _a = wrd(rcx, 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b6; else goto b3;
b3: ;
  f32_set(&xmm0, (float)((f32_of(xmm0) + ldf32((rcx)))));
  { uint64_t _a = wrd(rcx, 8), _b = (0x8ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  f32_set(&xmm0, (float)((f32_of(xmm0) + ldf32((rcx + -4)))));
  { uint64_t _a = wrd(rcx, 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b3; else goto b4;
b4: ;
  return rax;
b5: ;
xmm0 = (unsigned __int128)((xmm0 ^ xmm0));
  return rax;
b6: ;
  return rax;
}

static uint64_t f_d_dot(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_d_dot(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(r8, 4), _b = wrd(r8, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(15, &F)) goto b4; else goto b1;
b1: ;
  wwr(&r8, wrd(r8, 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
xmm1 = (unsigned __int128)((xmm1 ^ xmm1));
  { uint64_t _a = wrd(r8, 8), _c = (0x3ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&r8, _r, 8); }
  goto b2;
b2: ;
  sl_xmm_write(&xmm0, ldm((rcx + rax*1), 8), 8);
  f64_set(&xmm0, (double)((f32_of(xmm0) * ldf64((rdx + rax*1)))));
  { uint64_t _a = wrd(rax, 8), _b = (0x8ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  f64_set(&xmm1, (double)((f32_of(xmm1) + f32_of(xmm0))));
  { uint64_t _a = wrd(r8, 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b2; else goto b3;
b3: ;
xmm0 = (unsigned __int128)(xmm1);
  return rax;
b4: ;
xmm1 = (unsigned __int128)((xmm1 ^ xmm1));
xmm0 = (unsigned __int128)(xmm1);
  return rax;
}

static uint64_t f_dispatch(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_dispatch(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rcx, 4), _b = (0x9ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rcx, wrd(rcx, 4), 4);
  wwr(&rax, (0x140005120ull), 8);
  wwr(&rax, ldm((rax + rcx*4), 4), 4);
  return rax;
b2: ;
  wwr(&rax, (0xffffffffull), 4);
  return rax;
}

static uint64_t f_dispatch_sparse(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_dispatch_sparse(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rcx, 4), _b = (0x3e8ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b5; else goto b1;
b1: ;
  if (cc(12, &F)) goto b4; else goto b2;
b2: ;
  wwr(&rax, (0x5ull), 4);
  { uint64_t _a = wrd(rcx, 4), _b = (0x1ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b6; else goto b3;
b3: ;
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  wwr(&rdx, (0x7ull), 4);
  { uint64_t _a = wrd(rcx, 4), _b = (0x64ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) { wwr(&rax, wrd(rdx, 4), 4); }
  return rax;
b4: ;
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  wwr(&rdx, (0xdull), 4);
  { uint64_t _a = wrd(rcx, 4), _b = (0x2710ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) { wwr(&rax, wrd(rdx, 4), 4); }
  return rax;
b5: ;
  wwr(&rax, (0xbull), 4);
  goto b6;
b6: ;
  return rax;
}

static uint64_t f_ld_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_ld_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { long double _v; memcpy(&_v, MEM + sl_off((rdx)), 10); FPUSH(_v); }
  wwr(&rax, wrd(rcx, 8), 8);
  { long double _v; memcpy(&_v, MEM + sl_off((r8)), 10); FPUSH(_v); }
  FPUSH(STN(1));
  ST0 = (ST0 * STN(1));
  { long double _t = ST0; ST0 = STN(2); STN(2) = _t; }
  { long double _r = (ST0 / STN(1)); FPOP(); if (1 >= 1) STN(1 - 1) = _r; else ST0 = _r; }
  { long double _r = (STN(1) + ST0); FPOP(); if (1 >= 1) STN(1 - 1) = _r; else ST0 = _r; }
  { long double _v = FPOP(); memcpy(MEM + sl_off((rcx)), &_v, 10); }
  return rax;
}

static uint64_t f_ld_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_ld_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, wrd(rcx, 8), 8);
  { uint64_t _a = wrd(r8, 4), _b = wrd(r8, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(15, &F)) goto b4; else goto b1;
b1: ;
  wwr(&r8, wrd(r8, 4), 4);
  FPUSH(0.0L);
  { uint64_t _a = wrd(r8, 8), _c = (0x4ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&r8, _r, 8); }
  { uint64_t _a = wrd(r8, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&r8, _r, 8); }
  goto b2;
b2: ;
  { long double _v; memcpy(&_v, MEM + sl_off((rdx)), 10); FPUSH(_v); }
  { uint64_t _a = wrd(rdx, 8), _b = (0x10ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rdx, _r, 8); }
  { long double _r = (STN(1) + ST0); FPOP(); if (1 >= 1) STN(1 - 1) = _r; else ST0 = _r; }
  { uint64_t _a = wrd(rdx, 8), _b = wrd(r8, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b2; else goto b3;
b3: ;
  { long double _v = FPOP(); memcpy(MEM + sl_off((rax)), &_v, 10); }
  return rax;
b4: ;
  FPUSH(0.0L);
  { long double _v = FPOP(); memcpy(MEM + sl_off((rax)), &_v, 10); }
  return rax;
}

static uint64_t f_f_to_i(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_f_to_i(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&rax, (uint64_t)(int64_t)(f32_of(xmm0)), 4);
xmm0 = (unsigned __int128)((xmm0 ^ xmm0));
  f32_set(&xmm0, (float)(int32_t)(wrd(rax, 4)));
  return rax;
}

static uint64_t f_i_to_d(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_i_to_d(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
xmm0 = (unsigned __int128)((xmm0 ^ xmm0));
  f64_set(&xmm0, (double)(int64_t)(wrd(rcx, 8)));
  return rax;
}

static uint64_t f_d_to_f(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_d_to_f(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  f64_set(&xmm0, (double)(f32_of(xmm0)));
  return rax;
}

static uint64_t f_w_ld_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_w_ld_mix(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rsp + +8), wrd(xmm0, 8), 8);
  FPUSH((long double)ldf64((rsp + +8)));
  stm((rsp + +8), wrd(xmm1, 8), 8);
  FPUSH((long double)ldf64((rsp + +8)));
  FPUSH(STN(0));
  ST0 = (ST0 * STN(2));
  { long double _t = ST0; ST0 = STN(2); STN(2) = _t; }
  { long double _r = (ST0 / STN(1)); FPOP(); if (1 >= 1) STN(1 - 1) = _r; else ST0 = _r; }
  { long double _r = (STN(1) + ST0); FPOP(); if (1 >= 1) STN(1 - 1) = _r; else ST0 = _r; }
  { long double _v = FPOP(); unsigned __int128 _x = 0; f64_set(&_x, (double)_v); stm((rsp + +8), (uint64_t)_x, 8); }
  sl_xmm_write(&xmm0, ldm((rsp + +8), 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  return rax;
}

static uint64_t f_w_ld_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_w_ld_sum(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rsp + +16), (0x0ull), 8);
  stm((rsp + +24), (0x0ull), 4);
  { uint64_t _a = wrd(rdx, 4), _b = wrd(rdx, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(15, &F)) goto b3; else goto b1;
b1: ;
  wwr(&rdx, wrd(rdx, 4), 4);
  wwr(&rax, (rcx + rdx*8), 8);
  goto b2;
b2: ;
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +16)), 10); FPUSH(_v); }
  ST0 = (ST0 + STN(0));
  { uint64_t _a = wrd(rcx, 8), _b = (0x8ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +16)), &_v, 10); }
  { uint64_t _a = wrd(rcx, 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b2; else goto b3;
b3: ;
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +16)), 10); FPUSH(_v); }
  { long double _v = FPOP(); unsigned __int128 _x = 0; f64_set(&_x, (double)_v); stm((rsp + +8), (uint64_t)_x, 8); }
  sl_xmm_write(&xmm0, ldm((rsp + +8), 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  return rax;
}

static uint64_t f_dispatch_call(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_dispatch_call(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  wwr(&r8, wrd(rdx, 4), 4);
  { uint64_t _a = wrd(rcx, 4), _b = (0x9ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b21; else goto b1;
b1: ;
  wwr(&rcx, wrd(rcx, 4), 4);
  wwr(&rdx, (0x1400050e0ull), 8);
  wwr(&rax, ((int64_t)(ldm((rdx + rcx*4), 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rcx, wrd(r8, 4), 4);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  switch (rax) {
    case 0x140001aa0ull: goto b6;
    case 0x140001aa8ull: goto b8;
    case 0x140001ab0ull: goto b10;
    case 0x140001ab8ull: goto b12;
    case 0x140001ac0ull: goto b14;
    case 0x140001ac8ull: goto b16;
    case 0x140001ad0ull: goto b18;
    case 0x140001ad8ull: goto b20;
    case 0x140001a90ull: goto b2;
    case 0x140001a98ull: goto b4;
    default: __builtin_trap();
  }
b2: ;
  rax = f_h8(rcx, rdx, r8, r9);
  return rax;
b3: ;
  goto b4;
b4: ;
  rax = f_h9(rcx, rdx, r8, r9);
  return rax;
b5: ;
  goto b6;
b6: ;
  rax = f_h0(rcx, rdx, r8, r9);
  return rax;
b7: ;
  goto b8;
b8: ;
  rax = f_h1(rcx, rdx, r8, r9);
  return rax;
b9: ;
  goto b10;
b10: ;
  rax = f_h2(rcx, rdx, r8, r9);
  return rax;
b11: ;
  goto b12;
b12: ;
  rax = f_h3(rcx, rdx, r8, r9);
  return rax;
b13: ;
  goto b14;
b14: ;
  rax = f_h4(rcx, rdx, r8, r9);
  return rax;
b15: ;
  goto b16;
b16: ;
  rax = f_h5(rcx, rdx, r8, r9);
  return rax;
b17: ;
  goto b18;
b18: ;
  rax = f_h6(rcx, rdx, r8, r9);
  return rax;
b19: ;
  goto b20;
b20: ;
  rax = f_h7(rcx, rdx, r8, r9);
  return rax;
b21: ;
  wwr(&rax, (0xffffffffull), 4);
  return rax;
}

static uint64_t f___main(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___main(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, ldm((0x140009080ull), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  stm((0x140009080ull), (0x1ull), 4);
  rax = f___do_global_ctors(rcx, rdx, r8, r9);
  goto b2;
b2: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__setargv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__setargv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  wwr(&rax, (0x0ull), 4);
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___tlregdtor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___tlregdtor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  stm((rbp + +16), wrd(rcx, 8), 8);
  { uint64_t _a = ldm((rbp + +16), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b3;
b2: ;
  wwr(&rax, (0x0ull), 4);
  goto b3;
b3: ;
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___dyn_tls_dtor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___dyn_tls_dtor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 4), 4);
  stm((rbp + +32), wrd(r8, 8), 8);
  { uint64_t _a = ldm((rbp + +24), 4), _b = (0x3ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b2; else goto b1;
b1: ;
  { uint64_t _a = ldm((rbp + +24), 4), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b3; else goto b2;
b2: ;
  wwr(&rcx, ldm((rbp + +32), 8), 8);
  wwr(&rdx, ldm((rbp + +24), 4), 4);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___mingw_TLScallback(rcx, rdx, r8, r9);
  goto b4;
b3: ;
  goto b4;
b4: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__matherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__matherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x88ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rbp, (rsp + +80), 8);
stm128((rbp), (unsigned __int128)(xmm6));
stm128((rbp + +16), (unsigned __int128)(xmm7));
stm128((rbp + +32), (unsigned __int128)(xmm8));
  stm((rbp + +80), wrd(rcx, 8), 8);
  wwr(&rax, ldm((rbp + +80), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x6ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b14; else goto b1;
b1: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x6ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(12, &F)) goto b17; else goto b2;
b2: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x5ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b15; else goto b3;
b3: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x5ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(12, &F)) goto b17; else goto b4;
b4: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x4ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b16; else goto b5;
b5: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x4ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(12, &F)) goto b17; else goto b6;
b6: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x3ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b13; else goto b7;
b7: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x3ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(12, &F)) goto b17; else goto b8;
b8: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x1ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b11; else goto b9;
b9: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x2ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b12; else goto b10;
b10: ;
  goto b17;
b11: ;
  wwr(&rax, (0x1400051a0ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b12: ;
  wwr(&rax, (0x1400051bfull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b13: ;
  wwr(&rax, (0x1400051e0ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b14: ;
  wwr(&rax, (0x140005200ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b15: ;
  wwr(&rax, (0x140005228ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b16: ;
  wwr(&rax, (0x140005250ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b17: ;
  wwr(&rax, (0x140005286ull), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b18;
b18: ;
  wwr(&rax, ldm((rbp + +80), 8), 8);
  sl_xmm_write(&xmm8, ldm((rax + +32), 8), 8);
  wwr(&rax, ldm((rbp + +80), 8), 8);
  sl_xmm_write(&xmm7, ldm((rax + +24), 8), 8);
  wwr(&rax, ldm((rbp + +80), 8), 8);
  sl_xmm_write(&xmm6, ldm((rax + +16), 8), 8);
  wwr(&rax, ldm((rbp + +80), 8), 8);
  wwr(&rbx, ldm((rax + +8), 8), 8);
  wwr(&rcx, (0x2ull), 4);
  rax = f___acrt_iob_func(rcx, rdx, r8, r9);
  wwr(&rcx, wrd(rax, 8), 8);
  wwr(&rdx, ldm((rbp + -8), 8), 8);
  wwr(&rax, (0x140005298ull), 8);
  stm((rsp + +48), wrd(xmm8, 8), 8);
  stm((rsp + +40), wrd(xmm7, 8), 8);
  stm((rsp + +32), wrd(xmm6, 8), 8);
  wwr(&r9, wrd(rbx, 8), 8);
  wwr(&r8, wrd(rdx, 8), 8);
  wwr(&rdx, wrd(rax, 8), 8);
  rax = f_fprintf(rcx, rdx, r8, r9);
  wwr(&rax, (0x0ull), 4);
xmm6 = (unsigned __int128)(ldm128((rbp)));
xmm7 = (unsigned __int128)(ldm128((rbp + +16)));
xmm8 = (unsigned __int128)(ldm128((rbp + +32)));
  { uint64_t _a = wrd(rsp, 8), _b = (0x88ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbx, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___report_error(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___report_error(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x38ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rbp, (rsp + +48), 8);
  stm((rbp + +32), wrd(rcx, 8), 8);
  stm((rbp + +40), wrd(rdx, 8), 8);
  stm((rbp + +48), wrd(r8, 8), 8);
  stm((rbp + +56), wrd(r9, 8), 8);
  wwr(&rax, (rbp + +40), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rcx, (0x2ull), 4);
  rax = f___acrt_iob_func(rcx, rdx, r8, r9);
  wwr(&rcx, wrd(rax, 8), 8);
  wwr(&rax, (0x1400052d0ull), 8);
  wwr(&rdx, wrd(rax, 8), 8);
  rax = f_fprintf(rcx, rdx, r8, r9);
  wwr(&rbx, ldm((rbp + -8), 8), 8);
  wwr(&rcx, (0x2ull), 4);
  rax = f___acrt_iob_func(rcx, rdx, r8, r9);
  wwr(&rcx, wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  wwr(&r8, wrd(rbx, 8), 8);
  wwr(&rdx, wrd(rax, 8), 8);
  rax = f_vfprintf(rcx, rdx, r8, r9);
  rax = f_abort(rcx, rdx, r8, r9);
  return rax;
}

static uint64_t f___write_memory(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___write_memory(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  stm((rbp + +32), wrd(r8, 8), 8);
  { uint64_t _a = ldm((rbp + +32), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_mark_section_writable(rcx, rdx, r8, r9);
  wwr(&rcx, ldm((rbp + +32), 8), 8);
  wwr(&rdx, ldm((rbp + +24), 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_memcpy(rcx, rdx, r8, r9);
  goto b3;
b2: ;
  goto b3;
b3: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_do_pseudo_reloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_do_pseudo_reloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0xffffffffffffff80ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  stm((rbp + +32), wrd(r8, 8), 8);
  wwr(&rax, ldm((rbp + +24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = ldm((rbp + +16), 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  { uint64_t _a = ldm((rbp + -32), 8), _b = (0x7ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(15, &F)) goto b51; else goto b1;
b1: ;
  { uint64_t _a = ldm((rbp + -32), 8), _b = (0xbull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(15, &F)) goto b6; else goto b2;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b6; else goto b3;
b3: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +4), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b6; else goto b4;
b4: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b6; else goto b5;
b5: ;
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0xcull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -8), _r, 8); }
  goto b6;
b6: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b8; else goto b7;
b7: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +4), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b12; else goto b8;
b8: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  stm((rbp + -24), wrd(rax, 8), 8);
  goto b10;
b9: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +4), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, ldm((rax), 4), 4);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rdx, 4);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  stm((rbp + -76), wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, (rbp + -76), 8);
  wwr(&r8, (0x4ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___write_memory(rcx, rdx, r8, r9);
  { uint64_t _a = ldm((rbp + -24), 8), _b = (0x8ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -24), _r, 8); }
  goto b10;
b10: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = ldm((rbp + +24), 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(10, &F)) goto b9; else goto b11;
b11: ;
  goto b52;
b12: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x1ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b14; else goto b13;
b13: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, (0x140005370ull), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___report_error(rcx, rdx, r8, r9);
  goto b14;
b14: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0xcull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  goto b49;
b15: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +4), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -40), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -40), 8), 8);
  wwr(&rax, ldm((rax), 8), 8);
  stm((rbp + -40), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  wwr(&rax, wrd(rax, 1), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x40ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b28; else goto b16;
b16: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x40ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b29; else goto b17;
b17: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x20ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b26; else goto b18;
b18: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x20ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b29; else goto b19;
b19: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x8ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b22; else goto b20;
b20: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x10ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b24; else goto b21;
b21: ;
  goto b29;
b22: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax), 1), 4);
  wwr(&rax, wrd(rax, 1), 4);
  stm((rbp + -72), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = wrd(rax, 4), _b = (0x80ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _a = wrd(rax, 8), _b = wrd(rax, 8); (void)alu(ALU_AND, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b30; else goto b23;
b23: ;
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0xffffffffffffff00ull);
    uint64_t _r = alu(ALU_OR, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -72), wrd(rax, 8), 8);
  goto b30;
b24: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  stm((rbp + -72), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = wrd(rax, 4), _b = (0x8000ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _a = wrd(rax, 8), _b = wrd(rax, 8); (void)alu(ALU_AND, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b31; else goto b25;
b25: ;
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0xffffffffffff0000ull);
    uint64_t _r = alu(ALU_OR, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -72), wrd(rax, 8), 8);
  goto b31;
b26: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  wwr(&rax, wrd(rax, 4), 4);
  stm((rbp + -72), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = wrd(rax, 4), _b = (0x80000000ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _a = wrd(rax, 8), _b = wrd(rax, 8); (void)alu(ALU_AND, _a, _b, 8, &F); }
  if (cc(0, &F)) goto b32; else goto b27;
b27: ;
  wwr(&rax, ldm((rbp + -72), 8), 8);
  wwr(&rdx, (0xffffffff00000000ull), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_OR, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -72), wrd(rax, 8), 8);
  goto b32;
b28: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax), 8), 8);
  stm((rbp + -72), wrd(rax, 8), 8);
  goto b33;
b29: ;
  stm((rbp + -72), (0x0ull), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  wwr(&rax, wrd(rax, 1), 4);
  wwr(&rcx, (0x1400053a8ull), 8);
  wwr(&rdx, wrd(rax, 4), 4);
  rax = f___report_error(rcx, rdx, r8, r9);
  goto b30;
b30: ;
  goto b33;
b31: ;
  goto b33;
b32: ;
  goto b33;
b33: ;
  wwr(&rcx, ldm((rbp + -72), 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  { uint64_t _a = wrd(rdx, 8), _b = wrd(rax, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rdx, _r, 8); }
  wwr(&rax, wrd(rcx, 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -72), wrd(rax, 8), 8);
  wwr(&rdx, ldm((rbp + -72), 8), 8);
  wwr(&rax, ldm((rbp + -40), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -72), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0xffull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  stm((rbp + -44), wrd(rax, 4), 4);
  { uint64_t _a = ldm((rbp + -44), 4), _b = (0x3full); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b37; else goto b34;
b34: ;
  wwr(&rax, ldm((rbp + -44), 4), 4);
  wwr(&rdx, (0x1ull), 4);
  wwr(&rcx, wrd(rax, 4), 4);
  { uint64_t _a = wrd(rdx, 8), _c = wrd(rcx, 8);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rdx, _r, 8); }
  wwr(&rax, wrd(rdx, 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0x1ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -56), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -44), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  wwr(&rdx, (0xffffffffffffffffull), 8);
  wwr(&rcx, wrd(rax, 4), 4);
  { uint64_t _a = wrd(rdx, 8), _c = wrd(rcx, 8);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rdx, _r, 8); }
  wwr(&rax, wrd(rdx, 8), 8);
  stm((rbp + -64), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = ldm((rbp + -56), 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(14, &F)) goto b36; else goto b35;
b35: ;
  wwr(&rax, ldm((rbp + -72), 8), 8);
  { uint64_t _a = ldm((rbp + -64), 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(15, &F)) goto b37; else goto b36;
b36: ;
  wwr(&rdx, ldm((rbp + -72), 8), 8);
  wwr(&r9, ldm((rbp + -40), 8), 8);
  wwr(&r8, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rbp + -44), 4), 4);
  wwr(&rcx, (0x1400053d8ull), 8);
  stm((rsp + +32), wrd(rdx, 8), 8);
  wwr(&rdx, wrd(rax, 4), 4);
  rax = f___report_error(rcx, rdx, r8, r9);
  goto b37;
b37: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  wwr(&rax, wrd(rax, 1), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x40ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b47; else goto b38;
b38: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x40ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b48; else goto b39;
b39: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x20ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b46; else goto b40;
b40: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x20ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(8, &F)) goto b48; else goto b41;
b41: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x8ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b44; else goto b42;
b42: ;
  { uint64_t _a = wrd(rax, 4), _b = (0x10ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b45; else goto b43;
b43: ;
  goto b48;
b44: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, (rbp + -72), 8);
  wwr(&r8, (0x1ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___write_memory(rcx, rdx, r8, r9);
  goto b48;
b45: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, (rbp + -72), 8);
  wwr(&r8, (0x2ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___write_memory(rcx, rdx, r8, r9);
  goto b48;
b46: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, (rbp + -72), 8);
  wwr(&r8, (0x4ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___write_memory(rcx, rdx, r8, r9);
  goto b48;
b47: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rdx, (rbp + -72), 8);
  wwr(&r8, (0x8ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___write_memory(rcx, rdx, r8, r9);
  goto b48;
b48: ;
  { uint64_t _a = ldm((rbp + -16), 8), _b = (0xcull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -16), _r, 8); }
  goto b49;
b49: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = ldm((rbp + +24), 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(10, &F)) goto b15; else goto b50;
b50: ;
  goto b52;
b51: ;
  goto b52;
b52: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0xffffffffffffff80ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__pei386_runtime_relocator(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__pei386_runtime_relocator(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, ldm((0x1400090ecull), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, ldm((0x1400090ecull), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  stm((0x1400090ecull), wrd(rax, 4), 4);
  rax = f___mingw_GetSectionCount(rcx, rdx, r8, r9);
  stm((rbp + -4), wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, wrd(rdx, 8), 8);
  { uint64_t _a = wrd(rax, 8), _c = (0x2ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _c = (0x3ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0xfull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _c = (0x4ull);
    uint64_t _r = shf(1, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _c = (0x4ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  rax = f____chkstk_ms(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rsp, 8), _b = wrd(rax, 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, (rsp + +32), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0xfull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _c = (0x4ull);
    uint64_t _r = shf(1, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _c = (0x4ull);
    uint64_t _r = shf(0, _a, _c, 8, &F);
    wwr(&rax, _r, 8); }
  stm((0x1400090e0ull), wrd(rax, 8), 8);
  stm((0x1400090e8ull), (0x0ull), 4);
  wwr(&rcx, ldm((0x140005480ull), 8), 8);
  wwr(&rdx, ldm((0x140005490ull), 8), 8);
  wwr(&rax, ldm((0x1400054a0ull), 8), 8);
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_do_pseudo_reloc(rcx, rdx, r8, r9);
  rax = f_restore_modified_sections(rcx, rdx, r8, r9);
  goto b3;
b2: ;
  goto b3;
b3: ;
  wwr(&rsp, wrd(rbp, 8), 8);
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___mingw_setusermatherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___mingw_setusermatherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  stm((0x1400090f0ull), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___setusermatherr(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__ValidateImageBase(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__ValidateImageBase(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax), 2), 4);
  { uint64_t _a = wrd(rax, 2), _b = (0x5a4dull); (void)alu(ALU_SUB, _a, _b, 2, &F); }
  if (cc(0, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b7;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x4550ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, (0x0ull), 4);
  goto b7;
b4: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -24), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax), 2), 4);
  { uint64_t _a = wrd(rax, 2), _b = (0x20bull); (void)alu(ALU_SUB, _a, _b, 2, &F); }
  if (cc(0, &F)) goto b6; else goto b5;
b5: ;
  wwr(&rax, (0x0ull), 4);
  goto b7;
b6: ;
  wwr(&rax, (0x1ull), 4);
  goto b7;
b7: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__FindPESection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__FindPESection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -24), wrd(rax, 8), 8);
  stm((rbp + -12), (0x0ull), 4);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +20), 2), 4);
  wwr(&rdx, wrd(rax, 2), 4);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b5;
b1: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +12), 4), 4);
  wwr(&rax, wrd(rax, 4), 4);
  { uint64_t _a = ldm((rbp + +24), 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(10, &F)) goto b4; else goto b2;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rdx, ldm((rax + +12), 4), 4);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +8), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rdx, 4);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  wwr(&rax, wrd(rax, 4), 4);
  { uint64_t _a = ldm((rbp + +24), 8), _b = wrd(rax, 8); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(9, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  goto b7;
b4: ;
  { uint64_t _a = ldm((rbp + -12), 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    stm((rbp + -12), _r, 4); }
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -8), _r, 8); }
  goto b5;
b5: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +6), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  { uint64_t _a = ldm((rbp + -12), 4), _b = wrd(rax, 4); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(10, &F)) goto b1; else goto b6;
b6: ;
  wwr(&rax, (0x0ull), 4);
  goto b7;
b7: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__FindPESectionByName(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__FindPESectionByName(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_strlen(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 8), _b = (0x8ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(11, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b10;
b2: ;
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -24), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, (0x0ull), 4);
  goto b10;
b4: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  stm((rbp + -12), (0x0ull), 4);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +20), 2), 4);
  wwr(&rdx, wrd(rax, 2), 4);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b8;
b5: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rdx, ldm((rbp + +16), 8), 8);
  wwr(&r8, (0x8ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f_strncmp(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b7; else goto b6;
b6: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  goto b10;
b7: ;
  { uint64_t _a = ldm((rbp + -12), 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    stm((rbp + -12), _r, 4); }
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -8), _r, 8); }
  goto b8;
b8: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +6), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  { uint64_t _a = ldm((rbp + -12), 4), _b = wrd(rax, 4); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(10, &F)) goto b5; else goto b9;
b9: ;
  wwr(&rax, (0x0ull), 4);
  goto b10;
b10: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___mingw_GetSectionForAddress(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___mingw_GetSectionForAddress(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b3;
b2: ;
  wwr(&rax, ldm((rbp + +16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = ldm((rbp + -8), 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rdx, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__FindPESection(rcx, rdx, r8, r9);
  goto b3;
b3: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___mingw_GetSectionCount(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___mingw_GetSectionCount(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b3;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +6), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  goto b3;
b3: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__FindPESectionExec(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__FindPESectionExec(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -24), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b10;
b2: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -32), wrd(rax, 8), 8);
  stm((rbp + -12), (0x0ull), 4);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +20), 2), 4);
  wwr(&rdx, wrd(rax, 2), 4);
  wwr(&rax, ldm((rbp + -32), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x18ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -8), wrd(rax, 8), 8);
  goto b8;
b3: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +36), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = (0x20000000ull);
    uint64_t _r = alu(ALU_AND, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b7; else goto b4;
b4: ;
  { uint64_t _a = ldm((rbp + +16), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b6; else goto b5;
b5: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  goto b10;
b6: ;
  { uint64_t _a = ldm((rbp + +16), 8), _b = (0x1ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    stm((rbp + +16), _r, 8); }
  goto b7;
b7: ;
  { uint64_t _a = ldm((rbp + -12), 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 4, &F);
    stm((rbp + -12), _r, 4); }
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0x28ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -8), _r, 8); }
  goto b8;
b8: ;
  wwr(&rax, ldm((rbp + -32), 8), 8);
  wwr(&rax, ldm((rax + +6), 2), 4);
  wwr(&rax, wrd(rax, 2), 4);
  { uint64_t _a = ldm((rbp + -12), 4), _b = wrd(rax, 4); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(10, &F)) goto b3; else goto b9;
b9: ;
  wwr(&rax, (0x0ull), 4);
  goto b10;
b10: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__GetPEImageBase(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__GetPEImageBase(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b3;
b2: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  goto b3;
b3: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__IsNonwritableInCurrentImage(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__IsNonwritableInCurrentImage(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -8), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b5;
b2: ;
  wwr(&rax, ldm((rbp + +16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = ldm((rbp + -8), 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rdx, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__FindPESection(rcx, rdx, r8, r9);
  stm((rbp + -24), wrd(rax, 8), 8);
  { uint64_t _a = ldm((rbp + -24), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, (0x0ull), 4);
  goto b5;
b4: ;
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +36), 4), 4);
  { uint64_t _a = wrd(rax, 4); wwr(&rax, (~_a) & msk(4), 4); }
  { uint64_t _a = wrd(rax, 4), _c = (0x1full);
    uint64_t _r = shf(1, _a, _c, 4, &F);
    wwr(&rax, _r, 4); }
  wwr(&rax, wrd(rax, 1), 4);
  goto b5;
b5: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___mingw_enum_import_library_names(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___mingw_enum_import_library_names(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x50ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 4), 4);
  wwr(&rax, ldm((0x140005480ull), 8), 8);
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__ValidateImageBase(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b2: ;
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rax, ldm((rax + +60), 4), 4);
  wwr(&rdx, ((int64_t)(wrd(rax, 4) << (64 - 32)) >> (64 - 32)), 8);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -24), wrd(rax, 8), 8);
  wwr(&rax, ldm((rbp + -24), 8), 8);
  wwr(&rax, ldm((rax + +144), 4), 4);
  stm((rbp + -28), wrd(rax, 4), 4);
  { uint64_t _a = ldm((rbp + -28), 4), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b4; else goto b3;
b3: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b4: ;
  wwr(&rdx, ldm((rbp + -28), 4), 4);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f__FindPESection(rcx, rdx, r8, r9);
  stm((rbp + -40), wrd(rax, 8), 8);
  { uint64_t _a = ldm((rbp + -40), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b6; else goto b5;
b5: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b6: ;
  wwr(&rdx, ldm((rbp + -28), 4), 4);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  stm((rbp + -8), wrd(rax, 8), 8);
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(1, &F)) goto b8; else goto b7;
b7: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b8: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +4), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(1, &F)) goto b10; else goto b9;
b9: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +12), 4), 4);
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4); (void)alu(ALU_AND, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b13; else goto b10;
b10: ;
  { uint64_t _a = ldm((rbp + +16), 4), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(12, &F)) goto b12; else goto b11;
b11: ;
  wwr(&rax, ldm((rbp + -8), 8), 8);
  wwr(&rax, ldm((rax + +12), 4), 4);
  wwr(&rdx, wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + -16), 8), 8);
  { uint64_t _a = wrd(rax, 8), _b = wrd(rdx, 8);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  goto b14;
b12: ;
  { uint64_t _a = ldm((rbp + +16), 4), _b = (0x1ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 4, &F);
    stm((rbp + +16), _r, 4); }
  { uint64_t _a = ldm((rbp + -8), 8), _b = (0x14ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    stm((rbp + -8), _r, 8); }
  goto b8;
b13: ;
  wwr(&rax, (0x0ull), 4);
  goto b14;
b14: ;
  { uint64_t _a = wrd(rsp, 8), _b = (0x50ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f____chkstk_ms(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f____chkstk_ms(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rcx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rax, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x1000ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  wwr(&rcx, (rsp + +24), 8);
  if (cc(10, &F)) goto b2; else goto b1;
b1: ;
  { uint64_t _a = wrd(rcx, 8), _b = (0x1000ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  { uint64_t _a = ldm((rcx), 8), _b = (0x0ull);
    uint64_t _r = alu(ALU_OR, _a, _b, 8, &F);
    stm((rcx), _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x1000ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rax, _r, 8); }
  { uint64_t _a = wrd(rax, 8), _b = (0x1000ull); (void)alu(ALU_SUB, _a, _b, 8, &F); }
  if (cc(8, &F)) goto b1; else goto b2;
b2: ;
  { uint64_t _a = wrd(rcx, 8), _b = wrd(rax, 8);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rcx, _r, 8); }
  { uint64_t _a = ldm((rcx), 8), _b = (0x0ull);
    uint64_t _r = alu(ALU_OR, _a, _b, 8, &F);
    stm((rcx), _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rax, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rcx, _v, 8); }
  return rax;
}

static uint64_t f_vfprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_vfprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  stm((rbp + +32), wrd(r8, 8), 8);
  rax = f___local_stdio_printf_options(rcx, rdx, r8, r9);
  wwr(&rax, ldm((rax), 8), 8);
  wwr(&r8, ldm((rbp + +24), 8), 8);
  wwr(&rdx, ldm((rbp + +16), 8), 8);
  wwr(&rcx, ldm((rbp + +32), 8), 8);
  stm((rsp + +32), wrd(rcx, 8), 8);
  wwr(&r9, (0x0ull), 4);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___stdio_common_vfprintf(rcx, rdx, r8, r9);
  { uint64_t _a = wrd(rsp, 8), _b = (0x30ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_printf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_printf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rsi, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rbp, (rsp + +64), 8);
  stm((rbp + +32), wrd(rcx, 8), 8);
  stm((rbp + +40), wrd(rdx, 8), 8);
  stm((rbp + +48), wrd(r8, 8), 8);
  stm((rbp + +56), wrd(r9, 8), 8);
  wwr(&rax, (rbp + +40), 8);
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rbx, ldm((rbp + -16), 8), 8);
  wwr(&rcx, (0x1ull), 4);
  rax = f___acrt_iob_func(rcx, rdx, r8, r9);
  wwr(&rsi, wrd(rax, 8), 8);
  rax = f___local_stdio_printf_options(rcx, rdx, r8, r9);
  wwr(&rax, ldm((rax), 8), 8);
  wwr(&rdx, ldm((rbp + +32), 8), 8);
  stm((rsp + +32), wrd(rbx, 8), 8);
  wwr(&r9, (0x0ull), 4);
  wwr(&r8, wrd(rdx, 8), 8);
  wwr(&rdx, wrd(rsi, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___stdio_common_vfprintf(rcx, rdx, r8, r9);
  stm((rbp + -4), wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  { uint64_t _a = wrd(rsp, 8), _b = (0x40ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbx, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rsi, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_fprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_fprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x48ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  wwr(&rbp, (rsp + +64), 8);
  stm((rbp + +32), wrd(rcx, 8), 8);
  stm((rbp + +40), wrd(rdx, 8), 8);
  stm((rbp + +48), wrd(r8, 8), 8);
  stm((rbp + +56), wrd(r9, 8), 8);
  wwr(&rax, (rbp + +48), 8);
  stm((rbp + -16), wrd(rax, 8), 8);
  wwr(&rbx, ldm((rbp + -16), 8), 8);
  rax = f___local_stdio_printf_options(rcx, rdx, r8, r9);
  wwr(&rax, ldm((rax), 8), 8);
  wwr(&rcx, ldm((rbp + +40), 8), 8);
  wwr(&rdx, ldm((rbp + +32), 8), 8);
  stm((rsp + +32), wrd(rbx, 8), 8);
  wwr(&r9, (0x0ull), 4);
  wwr(&r8, wrd(rcx, 8), 8);
  wwr(&rcx, wrd(rax, 8), 8);
  rax = f___stdio_common_vfprintf(rcx, rdx, r8, r9);
  stm((rbp + -4), wrd(rax, 4), 4);
  wwr(&rax, ldm((rbp + -4), 4), 4);
  { uint64_t _a = wrd(rsp, 8), _b = (0x48ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbx, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___local_stdio_printf_options(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___local_stdio_printf_options(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  wwr(&rax, (0x140004070ull), 8);
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f___p___initenv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p___initenv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  wwr(&rax, ldm((0x1400054d0ull), 8), 8);
  wwr(&rax, ldm((rax), 8), 8);
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f__amsg_exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__amsg_exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 4), 4);
  wwr(&rcx, (0x2ull), 4);
  rax = f___acrt_iob_func(rcx, rdx, r8, r9);
  wwr(&rcx, wrd(rax, 8), 8);
  wwr(&rdx, ldm((rbp + +16), 4), 4);
  wwr(&rax, (0x140005430ull), 8);
  wwr(&r8, wrd(rdx, 4), 4);
  wwr(&rdx, wrd(rax, 8), 8);
  rax = f_fprintf(rcx, rdx, r8, r9);
  wwr(&rcx, (0xffull), 4);
  rax = f__exit(rcx, rdx, r8, r9);
  return rax;
}

static uint64_t f___getmainargs(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___getmainargs(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  wwr(&rbp, wrd(rsp, 8), 8);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  stm((rbp + +16), wrd(rcx, 8), 8);
  stm((rbp + +24), wrd(rdx, 8), 8);
  stm((rbp + +32), wrd(r8, 8), 8);
  stm((rbp + +40), wrd(r9, 4), 4);
  rax = f__initialize_narrow_environment(rcx, rdx, r8, r9);
  { uint64_t _a = ldm((rbp + +40), 4), _b = (0x0ull); (void)alu(ALU_SUB, _a, _b, 4, &F); }
  if (cc(0, &F)) goto b2; else goto b1;
b1: ;
  wwr(&rax, (0x2ull), 4);
  goto b3;
b2: ;
  wwr(&rax, (0x1ull), 4);
  goto b3;
b3: ;
  wwr(&rcx, wrd(rax, 4), 4);
  rax = f__configure_narrow_argv(rcx, rdx, r8, r9);
  rax = f___p___argc(rcx, rdx, r8, r9);
  wwr(&rdx, ldm((rax), 4), 4);
  wwr(&rax, ldm((rbp + +16), 8), 8);
  stm((rax), wrd(rdx, 4), 4);
  rax = f___p___argv(rcx, rdx, r8, r9);
  wwr(&rdx, ldm((rax), 8), 8);
  wwr(&rax, ldm((rbp + +24), 8), 8);
  stm((rax), wrd(rdx, 8), 8);
  rax = f___p__environ(rcx, rdx, r8, r9);
  wwr(&rdx, ldm((rax), 8), 8);
  wwr(&rax, ldm((rbp + +32), 8), 8);
  stm((rax), wrd(rdx, 8), 8);
  wwr(&rax, ldm((rbp + +48), 8), 8);
  wwr(&rax, ldm((rax), 4), 4);
  wwr(&rcx, wrd(rax, 4), 4);
  rax = f__set_new_mode(rcx, rdx, r8, r9);
  wwr(&rax, (0x0ull), 4);
  { uint64_t _a = wrd(rsp, 8), _b = (0x20ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  return rax;
}

static uint64_t f_strlen(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_strlen(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_strlen(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_strncmp(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_strncmp(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_strncmp(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___acrt_iob_func(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___acrt_iob_func(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___acrt_iob_func(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___p__commode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p__commode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___p__commode(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___p__fmode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p__fmode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___p__fmode(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___stdio_common_vfprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___stdio_common_vfprintf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___stdio_common_vfprintf(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_fflush(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_fflush(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_fflush(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_setvbuf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_setvbuf(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_setvbuf(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___p___argc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p___argc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___p___argc(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___p___argv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p___argv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___p___argv(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__cexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__cexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__cexit(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__configure_narrow_argv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__configure_narrow_argv(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__configure_narrow_argv(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__crt_atexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__crt_atexit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__crt_atexit(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__exit(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__initialize_narrow_environment(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__initialize_narrow_environment(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__initialize_narrow_environment(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___set_app_type(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___set_app_type(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___set_app_type(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__initterm(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__initterm(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__initterm(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__initterm_e(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__initterm_e(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__initterm_e(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__set_invalid_parameter_handler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__set_invalid_parameter_handler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__set_invalid_parameter_handler(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_abort(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_abort(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_abort(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_exit(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_exit(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_signal(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_signal(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_signal(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___C_specific_handler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___C_specific_handler(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___C_specific_handler(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_memcpy(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_memcpy(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_memcpy(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___setusermatherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___setusermatherr(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___setusermatherr(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__configthreadlocale(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__configthreadlocale(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__configthreadlocale(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f__set_new_mode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f__set_new_mode(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp__set_new_mode(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_calloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_calloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_calloc(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_free(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_free(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_free(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_malloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_malloc(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_malloc(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f___p__environ(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f___p__environ(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp___p__environ(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_VirtualQuery(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_VirtualQuery(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_VirtualQuery(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_VirtualProtect(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_VirtualProtect(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_VirtualProtect(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_TlsGetValue(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_TlsGetValue(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_TlsGetValue(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_Sleep(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_Sleep(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_Sleep(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_SetUnhandledExceptionFilter(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_SetUnhandledExceptionFilter(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_SetUnhandledExceptionFilter(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_LoadLibraryA(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_LoadLibraryA(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_LoadLibraryA(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_LeaveCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_LeaveCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_LeaveCriticalSection(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_InitializeCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_InitializeCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_InitializeCriticalSection(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_GetProcAddress(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_GetProcAddress(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_GetProcAddress(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_GetModuleHandleA(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_GetModuleHandleA(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_GetModuleHandleA(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_GetLastError(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_GetLastError(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_GetLastError(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_FreeLibrary(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_FreeLibrary(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_FreeLibrary(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_EnterCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_EnterCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___imp_EnterCriticalSection(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_DeleteCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_DeleteCriticalSection(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___IAT_start__(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

static uint64_t f_main(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_main(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  { uint64_t _v = wrd(r15, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(r14, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(r12, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbp, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rdi, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rsi, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _v = wrd(rbx, 8); rsp -= 8; stm(rsp, _v, 8); }
  { uint64_t _a = wrd(rsp, 8), _b = (0x170ull);
    uint64_t _r = alu(ALU_SUB, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
stm128((rsp + +336), (unsigned __int128)(xmm6));
  wwr(&rbx, (rsp + +192), 8);
xmm6 = (unsigned __int128)((xmm6 ^ xmm6));
  wwr(&r12, (rsp + +176), 8);
stm128((rsp + +352), (unsigned __int128)(xmm7));
xmm7 = (unsigned __int128)((xmm7 ^ xmm7));
  rax = f___main(rcx, rdx, r8, r9);
  FPUSH((long double)ldf32((0x140005080ull)));
xmm0 = (unsigned __int128)(ldm128((0x140005080ull)));
  wwr(&rax, ldm((0x1400050a0ull), 8), 8);
stm128((rsp + +208), (unsigned __int128)(xmm0));
xmm0 = (unsigned __int128)(ldm128((0x140005090ull)));
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +288)), &_v, 10); }
  FPUSH((long double)ldf32((0x1400050a4ull)));
stm128((rsp + +224), (unsigned __int128)(xmm0));
xmm0 = (unsigned __int128)(ldm128((0x1400050b0ull)));
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +304)), &_v, 10); }
  FPUSH((long double)ldf32((0x1400050c8ull)));
  stm((rsp + +240), wrd(rax, 8), 8);
  wwr(&rax, ldm((0x1400050c0ull), 8), 8);
stm128((rsp + +256), (unsigned __int128)(xmm0));
  sl_xmm_write(&xmm0, ldm((0x1400050b0ull), 8), 8);
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +320)), &_v, 10); }
  stm((rsp + +272), wrd(rax, 8), 8);
  rax = f_d_to_f(rcx, rdx, r8, r9);
  wwr(&rcx, (0x2aull), 4);
  f32_set(&xmm7, (float)(f32_of(xmm0)));
  rax = f_i_to_d(rcx, rdx, r8, r9);
  wwr(&r14, wrd(xmm0, 8), 8);
  sl_xmm_write(&xmm0, ldm((0x1400050ccull), 4), 4);
  rax = f_f_to_i(rcx, rdx, r8, r9);
  wwr(&rdx, (rsp + +288), 8);
  wwr(&rcx, wrd(rbx, 8), 8);
  wwr(&r8, (0x3ull), 4);
  f32_set(&xmm6, (float)(f32_of(xmm0)));
  rax = f_ld_sum(rcx, rdx, r8, r9);
  wwr(&rdx, wrd(r12, 8), 8);
  wwr(&rcx, wrd(rbx, 8), 8);
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +192)), 10); FPUSH(_v); }
  wwr(&r8, (rsp + +160), 8);
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +144)), &_v, 10); }
  FPUSH((long double)ldf32((0x140005080ull)));
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +176)), &_v, 10); }
  FPUSH((long double)ldf32((0x140005084ull)));
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +160)), &_v, 10); }
  rax = f_ld_mix(rcx, rdx, r8, r9);
  wwr(&rdx, (0x7ull), 4);
  wwr(&rcx, (0x4ull), 4);
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +192)), 10); FPUSH(_v); }
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +128)), &_v, 10); }
  rax = f_dispatch_call(rcx, rdx, r8, r9);
  wwr(&rcx, (0x3e8ull), 4);
  wwr(&rdi, wrd(rax, 4), 4);
  rax = f_dispatch_sparse(rcx, rdx, r8, r9);
  wwr(&rcx, (0x3ull), 4);
  wwr(&rsi, wrd(rax, 4), 4);
  rax = f_dispatch(rcx, rdx, r8, r9);
  wwr(&r8, (0x3ull), 4);
  wwr(&rdx, (rsp + +256), 8);
  wwr(&rcx, (rsp + +224), 8);
  wwr(&rbp, wrd(rax, 4), 4);
  rax = f_d_dot(rcx, rdx, r8, r9);
  wwr(&rcx, (rsp + +208), 8);
  wwr(&rdx, (0x4ull), 4);
  wwr(&r15, wrd(xmm0, 8), 8);
  rax = f_f_sum(rcx, rdx, r8, r9);
xmm4 = (unsigned __int128)((xmm4 ^ xmm4));
  sl_xmm_write(&xmm1, ldm((0x1400050d0ull), 8), 8);
  f32_set(&xmm4, (float)(f32_of(xmm0)));
  sl_xmm_write(&xmm0, ldm((0x140005090ull), 8), 8);
  stm((rsp + +120), wrd(xmm4, 8), 8);
  rax = f_d_mix(rcx, rdx, r8, r9);
  sl_xmm_write(&xmm2, ldm((0x14000508cull), 4), 4);
  sl_xmm_write(&xmm1, ldm((0x140005084ull), 4), 4);
  stm((rsp + +112), wrd(xmm0, 8), 8);
  sl_xmm_write(&xmm0, ldm((0x140005080ull), 4), 4);
  rax = f_f_mix(rcx, rdx, r8, r9);
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +128)), 10); FPUSH(_v); }
  stm((rsp + +88), wrd(r14, 8), 8);
xmm1 = (unsigned __int128)((xmm1 ^ xmm1));
  stm((rsp + +72), wrd(r12, 8), 8);
  f32_set(&xmm1, (float)(f32_of(xmm0)));
  wwr(&rcx, (0x140005050ull), 8);
  wwr(&rdx, wrd(xmm1, 8), 8);
  stm((rsp + +64), wrd(rbx, 8), 8);
  wwr(&r9, ldm((rsp + +120), 8), 8);
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +192)), &_v, 10); }
  wwr(&r8, ldm((rsp + +112), 8), 8);
  { long double _v; memcpy(&_v, MEM + sl_off((rsp + +144)), 10); FPUSH(_v); }
  sl_xmm_write(&xmm3, wrd(r9, 8), 8);
  stm((rsp + +56), wrd(rdi, 4), 4);
  sl_xmm_write(&xmm2, wrd(r8, 8), 8);
  stm((rsp + +48), wrd(rsi, 4), 4);
  stm((rsp + +40), wrd(rbp, 4), 4);
  stm((rsp + +32), wrd(r15, 8), 8);
  stm((rsp + +96), wrd(xmm7, 8), 8);
  stm((rsp + +80), wrd(xmm6, 8), 8);
  { long double _v = FPOP(); memcpy(MEM + sl_off((rsp + +176)), &_v, 10); }
  rax = f_printf(rcx, rdx, r8, r9);
xmm6 = (unsigned __int128)(ldm128((rsp + +336)));
xmm7 = (unsigned __int128)(ldm128((rsp + +352)));
  { uint64_t _a = wrd(rsp, 8), _b = (0x170ull);
    uint64_t _r = alu(ALU_ADD, _a, _b, 8, &F);
    wwr(&rsp, _r, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbx, _v, 8); }
  { uint64_t _a = wrd(rax, 4), _b = wrd(rax, 4);
    uint64_t _r = alu(ALU_XOR, _a, _b, 4, &F);
    wwr(&rax, _r, 4); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rsi, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rdi, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&rbp, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&r12, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&r14, _v, 8); }
  { uint64_t _v = ldm(rsp, 8); rsp += 8; wwr(&r15, _v, 8); }
  return rax;
}

static uint64_t f_register_frame_ctor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);
SL_EXPORT uint64_t f_register_frame_ctor(uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3) {
  uint64_t rax = 0, rbx = 0, rcx = 0, rdx = 0, rsi = 0, rdi = 0, rbp = 0, rsp = 0, r8 = 0, r9 = 0, r10 = 0, r11 = 0, r12 = 0, r13 = 0, r14 = 0, r15 = 0;
  unsigned __int128 xmm0 = 0, xmm1 = 0, xmm2 = 0, xmm3 = 0, xmm4 = 0, xmm5 = 0, xmm6 = 0, xmm7 = 0, xmm8 = 0, xmm9 = 0, xmm10 = 0, xmm11 = 0, xmm12 = 0, xmm13 = 0, xmm14 = 0, xmm15 = 0;
  long double ST[16] = {0}; int TOP = 0; (void)ST; (void)TOP;
  rcx = a0; rdx = a1; r8 = a2; r9 = a3;
  rsp = STACK_TOP - 8;
  FL F; memset(&F, 0, sizeof F);
b0: ;
  rax = f___gcc_register_frame(rcx, rdx, r8, r9);
  return rax;
b1: ;
  return rax;
}

SL_EXPORT int sl_count(void) { return 111; }
SL_EXPORT const char *sl_name(int i) {
  static const char *N[] = {"__mingw_invalidParameterHandler","safe_flush","WinMainCRTStartup",".l_startw",".l_endw","mainCRTStartup",".l_start",".l_end","check_managed_app","duplicate_ppstrings","atexit",".weak.__register_frame_info.hmod_libgcc",".weak.__deregister_frame_info.hmod_libgcc","h0","h1","h2","h3","h4","h5","h6","h7","h8","h9","f_mix","d_mix","f_sum","d_dot","dispatch","dispatch_sparse","ld_mix","ld_sum","f_to_i","i_to_d","d_to_f","w_ld_mix","w_ld_sum","dispatch_call","__main","_setargv","__tlregdtor","__dyn_tls_dtor","_matherr","__report_error","__write_memory","do_pseudo_reloc","_pei386_runtime_relocator","__mingw_setusermatherr","_ValidateImageBase","_FindPESection","_FindPESectionByName","__mingw_GetSectionForAddress","__mingw_GetSectionCount","_FindPESectionExec","_GetPEImageBase","_IsNonwritableInCurrentImage","__mingw_enum_import_library_names","___chkstk_ms","vfprintf","printf","fprintf","__local_stdio_printf_options","__p___initenv","_amsg_exit","__getmainargs","strlen","strncmp","__acrt_iob_func","__p__commode","__p__fmode","__stdio_common_vfprintf","fflush","setvbuf","__p___argc","__p___argv","_cexit","_configure_narrow_argv","_crt_atexit","_exit","_initialize_narrow_environment","__set_app_type","_initterm","_initterm_e","_set_invalid_parameter_handler","abort","exit","signal","__C_specific_handler","memcpy","__setusermatherr","_configthreadlocale","_set_new_mode","calloc","free","malloc","__p__environ","VirtualQuery","VirtualProtect","TlsGetValue","Sleep","SetUnhandledExceptionFilter","LoadLibraryA","LeaveCriticalSection","InitializeCriticalSection","GetProcAddress","GetModuleHandleA","GetLastError","FreeLibrary","EnterCriticalSection","DeleteCriticalSection","main","register_frame_ctor", 0};
  return (i >= 0 && i < sl_count()) ? N[i] : 0;
}
SL_EXPORT uint64_t sl_call(int i, uint64_t a, uint64_t b, uint64_t c, uint64_t d) {
  switch (i) {
    case 0: return f___mingw_invalidParameterHandler(a, b, c, d);
    case 1: return f_safe_flush(a, b, c, d);
    case 2: return f_WinMainCRTStartup(a, b, c, d);
    case 3: return f__l_startw(a, b, c, d);
    case 4: return f__l_endw(a, b, c, d);
    case 5: return f_mainCRTStartup(a, b, c, d);
    case 6: return f__l_start(a, b, c, d);
    case 7: return f__l_end(a, b, c, d);
    case 8: return f_check_managed_app(a, b, c, d);
    case 9: return f_duplicate_ppstrings(a, b, c, d);
    case 10: return f_atexit(a, b, c, d);
    case 11: return f__weak___register_frame_info_hmod_libgcc(a, b, c, d);
    case 12: return f__weak___deregister_frame_info_hmod_libgcc(a, b, c, d);
    case 13: return f_h0(a, b, c, d);
    case 14: return f_h1(a, b, c, d);
    case 15: return f_h2(a, b, c, d);
    case 16: return f_h3(a, b, c, d);
    case 17: return f_h4(a, b, c, d);
    case 18: return f_h5(a, b, c, d);
    case 19: return f_h6(a, b, c, d);
    case 20: return f_h7(a, b, c, d);
    case 21: return f_h8(a, b, c, d);
    case 22: return f_h9(a, b, c, d);
    case 23: return f_f_mix(a, b, c, d);
    case 24: return f_d_mix(a, b, c, d);
    case 25: return f_f_sum(a, b, c, d);
    case 26: return f_d_dot(a, b, c, d);
    case 27: return f_dispatch(a, b, c, d);
    case 28: return f_dispatch_sparse(a, b, c, d);
    case 29: return f_ld_mix(a, b, c, d);
    case 30: return f_ld_sum(a, b, c, d);
    case 31: return f_f_to_i(a, b, c, d);
    case 32: return f_i_to_d(a, b, c, d);
    case 33: return f_d_to_f(a, b, c, d);
    case 34: return f_w_ld_mix(a, b, c, d);
    case 35: return f_w_ld_sum(a, b, c, d);
    case 36: return f_dispatch_call(a, b, c, d);
    case 37: return f___main(a, b, c, d);
    case 38: return f__setargv(a, b, c, d);
    case 39: return f___tlregdtor(a, b, c, d);
    case 40: return f___dyn_tls_dtor(a, b, c, d);
    case 41: return f__matherr(a, b, c, d);
    case 42: return f___report_error(a, b, c, d);
    case 43: return f___write_memory(a, b, c, d);
    case 44: return f_do_pseudo_reloc(a, b, c, d);
    case 45: return f__pei386_runtime_relocator(a, b, c, d);
    case 46: return f___mingw_setusermatherr(a, b, c, d);
    case 47: return f__ValidateImageBase(a, b, c, d);
    case 48: return f__FindPESection(a, b, c, d);
    case 49: return f__FindPESectionByName(a, b, c, d);
    case 50: return f___mingw_GetSectionForAddress(a, b, c, d);
    case 51: return f___mingw_GetSectionCount(a, b, c, d);
    case 52: return f__FindPESectionExec(a, b, c, d);
    case 53: return f__GetPEImageBase(a, b, c, d);
    case 54: return f__IsNonwritableInCurrentImage(a, b, c, d);
    case 55: return f___mingw_enum_import_library_names(a, b, c, d);
    case 56: return f____chkstk_ms(a, b, c, d);
    case 57: return f_vfprintf(a, b, c, d);
    case 58: return f_printf(a, b, c, d);
    case 59: return f_fprintf(a, b, c, d);
    case 60: return f___local_stdio_printf_options(a, b, c, d);
    case 61: return f___p___initenv(a, b, c, d);
    case 62: return f__amsg_exit(a, b, c, d);
    case 63: return f___getmainargs(a, b, c, d);
    case 64: return f_strlen(a, b, c, d);
    case 65: return f_strncmp(a, b, c, d);
    case 66: return f___acrt_iob_func(a, b, c, d);
    case 67: return f___p__commode(a, b, c, d);
    case 68: return f___p__fmode(a, b, c, d);
    case 69: return f___stdio_common_vfprintf(a, b, c, d);
    case 70: return f_fflush(a, b, c, d);
    case 71: return f_setvbuf(a, b, c, d);
    case 72: return f___p___argc(a, b, c, d);
    case 73: return f___p___argv(a, b, c, d);
    case 74: return f__cexit(a, b, c, d);
    case 75: return f__configure_narrow_argv(a, b, c, d);
    case 76: return f__crt_atexit(a, b, c, d);
    case 77: return f__exit(a, b, c, d);
    case 78: return f__initialize_narrow_environment(a, b, c, d);
    case 79: return f___set_app_type(a, b, c, d);
    case 80: return f__initterm(a, b, c, d);
    case 81: return f__initterm_e(a, b, c, d);
    case 82: return f__set_invalid_parameter_handler(a, b, c, d);
    case 83: return f_abort(a, b, c, d);
    case 84: return f_exit(a, b, c, d);
    case 85: return f_signal(a, b, c, d);
    case 86: return f___C_specific_handler(a, b, c, d);
    case 87: return f_memcpy(a, b, c, d);
    case 88: return f___setusermatherr(a, b, c, d);
    case 89: return f__configthreadlocale(a, b, c, d);
    case 90: return f__set_new_mode(a, b, c, d);
    case 91: return f_calloc(a, b, c, d);
    case 92: return f_free(a, b, c, d);
    case 93: return f_malloc(a, b, c, d);
    case 94: return f___p__environ(a, b, c, d);
    case 95: return f_VirtualQuery(a, b, c, d);
    case 96: return f_VirtualProtect(a, b, c, d);
    case 97: return f_TlsGetValue(a, b, c, d);
    case 98: return f_Sleep(a, b, c, d);
    case 99: return f_SetUnhandledExceptionFilter(a, b, c, d);
    case 100: return f_LoadLibraryA(a, b, c, d);
    case 101: return f_LeaveCriticalSection(a, b, c, d);
    case 102: return f_InitializeCriticalSection(a, b, c, d);
    case 103: return f_GetProcAddress(a, b, c, d);
    case 104: return f_GetModuleHandleA(a, b, c, d);
    case 105: return f_GetLastError(a, b, c, d);
    case 106: return f_FreeLibrary(a, b, c, d);
    case 107: return f_EnterCriticalSection(a, b, c, d);
    case 108: return f_DeleteCriticalSection(a, b, c, d);
    case 109: return f_main(a, b, c, d);
    case 110: return f_register_frame_ctor(a, b, c, d);
    default: return 0;
  }
}
SL_EXPORT void sl_mem_reset(void) {
  memset(MEM + (STACK_TOP - 0x10000), 0, 0x10000);
}
SL_EXPORT unsigned char *sl_mem_base(void) { return MEM; }
SL_EXPORT unsigned sl_mem_size(void) { return MEMSZ; }
