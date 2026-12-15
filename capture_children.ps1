Add-Type @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class W3 {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public static List<string> Run() {
    var res = new List<string>();
    EnumWindows((h, l) => {
      var c = new StringBuilder(128); GetClassNameW(h, c, 128);
      if (c.ToString() == "#32770") {
        var t = new StringBuilder(256); GetWindowTextW(h, t, 256);
        res.Add("DLG " + h + " | " + t);
        EnumChildWindows(h, (ch, l2) => {
          var cc = new StringBuilder(128); GetClassNameW(ch, cc, 128);
          var ct = new StringBuilder(256); GetWindowTextW(ch, ct, 256);
          res.Add("   CHILD " + ch + " | " + cc + " | '" + ct + "' vis=" + IsWindowVisible(ch));
          return true;
        }, IntPtr.Zero);
      }
      return true;
    }, IntPtr.Zero);
    return res;
  }
}
'@
[W3]::Run() | Select-Object -First 30 | ForEach-Object { Write-Output $_ }
