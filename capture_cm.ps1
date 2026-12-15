Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public class W2 {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static List<IntPtr> Find() {
    var res = new List<IntPtr>();
    EnumWindows((h, l) => {
      var c = new StringBuilder(128); GetClassNameW(h, c, 128);
      var t = new StringBuilder(256); GetWindowTextW(h, t, 256);
      string cs = c.ToString(), ts = t.ToString();
      if ((cs == "#32770" || cs.StartsWith("CharGrid")) && IsWindowVisible(h)) {
        res.Add(h);
        Console.WriteLine("WIN " + h + " | " + cs + " | " + ts);
      }
      return true;
    }, IntPtr.Zero);
    return res;
  }
}
'@
$wins = [W2]::Find()
$i = 0
foreach ($h in $wins) {
  $r = New-Object W2+RECT
  [W2]::GetWindowRect($h, [ref]$r) | Out-Null
  $w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
  if ($w -le 0 -or $ht -le 0) { continue }
  $bmp = New-Object System.Drawing.Bitmap $w, $ht
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc()
  [W2]::PrintWindow($h, $hdc, 2) | Out-Null
  $g.ReleaseHdc($hdc)
  $p = 'C:/Users/Lab/AppData/Local/hermes/profiles/specessa/workspace/sint-lift/charmap_' + $i + '.png'
  $bmp.Save($p)
  Write-Output ("saved " + $p + " " + $w + "x" + $ht)
  $i++
}
