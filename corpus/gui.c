/* Minimal Win32 GUI app: a real window with text, used as a lift target. */
#include <windows.h>

static int g_paints = 0;

LRESULT CALLBACK WndProc(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_CREATE) {
        g_paints = 1;
        return 0;
    }
    if (msg == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        TextOutA(dc, 20, 20, "sint-lift: lifted Win32 window", 30);
        TextOutA(dc, 20, 50, "this text is drawn by lifted code", 33);
        EndPaint(h, &ps);
        return 0;
    }
    if (msg == WM_LBUTTONDOWN) {
        g_paints++;
        InvalidateRect(h, 0, 1);
        return 0;
    }
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcA(h, msg, wp, lp);
}

int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show) {
    WNDCLASSA wc = {0};
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.lpszClassName = "SintLiftDemo";
    wc.hbrBackground = (HBRUSH)GetStockObject(WHITE_BRUSH);
    if (!RegisterClassA(&wc))
        return 1;
    HWND h = CreateWindowExA(0, "SintLiftDemo", "sint-lift demo",
                             WS_OVERLAPPEDWINDOW, 100, 100, 520, 240,
                             0, 0, inst, 0);
    if (!h)
        return 2;
    ShowWindow(h, show);
    UpdateWindow(h);
    MSG msg;
    while (GetMessageA(&msg, 0, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return 0;
}
