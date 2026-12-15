/* COM consumer test: exercises the COM stub layer end to end. */
#include <windows.h>
#include <objbase.h>

typedef struct IMyVtbl {
    HRESULT (__stdcall *QueryInterface)(void *self, const IID *riid, void **ppv);
    ULONG (__stdcall *AddRef)(void *self);
    ULONG (__stdcall *Release)(void *self);
    HRESULT (__stdcall *DoWork)(void *self, int x);
} IMyVtbl;

typedef struct IMy {
    IMyVtbl *lpVtbl;
} IMy;

/* a made-up CLSID/IID so no real COM server is required */
static const GUID kClsid = {0x11111111, 0x2222, 0x3333,
                            {0x44, 0x44, 0x55, 0x55, 0x66, 0x66, 0x77, 0x77}};
static const GUID kIid = {0xAAAAAAAA, 0xBBBB, 0xCCCC,
                          {0xDD, 0xDD, 0xEE, 0xEE, 0xFF, 0xFF, 0x01, 0x02}};

int __attribute__((noinline)) test_com(void) {
    HRESULT hr;
    void *obj = 0;
    hr = CoInitializeEx(0, COINIT_APARTMENTTHREADED);
    if (FAILED(hr))
        return 10;
    hr = CoCreateInstance(&kClsid, 0, CLSCTX_INPROC_SERVER, &kIid, &obj);
    if (FAILED(hr))
        return 20;
    if (!obj)
        return 30;
    IMy *iface = (IMy *)obj;
    if (!iface->lpVtbl || !iface->lpVtbl->DoWork)
        return 40;
    iface->lpVtbl->AddRef(iface);
    hr = iface->lpVtbl->DoWork(iface, 7);
    if (FAILED(hr))
        return 50;
    void *qi = 0;
    hr = iface->lpVtbl->QueryInterface(iface, &kIid, &qi);
    if (FAILED(hr) || !qi)
        return 60;
    iface->lpVtbl->Release(iface);
    CoUninitialize();
    return 0;   /* success */
}

int main(void) { return test_com(); }
