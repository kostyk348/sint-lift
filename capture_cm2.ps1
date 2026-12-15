Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices;
public class W4 {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static IntPtr Find() {
    IntPtr f = IntPtr.Zero;
    EnumWindows((h, l) => {
      var c = new StringBuilder(128); GetClassNameW(h, c, 128);
      var t = new StringBuilder(256); GetWindowTextW(h, t, 256);
      if (c.ToString() == "#32770" && t.ToString() == "Character Map") { f = h; return false; }
      return true;
    }, IntPtr.Zero);
    return f;
  }
}
'@
$h = [W4]::Find()
Write-Output ("dlg=" + $h)
if ($h -ne [IntPtr]::Zero) {
  [W4]::ShowWindow($h, 5) | Out-Null
  [W4]::BringWindowToTop($h) | Out-Null
  [W4]::SetForegroundWindow($h) | Out-Null
  Start-Sleep -Milliseconds 700
  $r = New-Object W4+RECT
  $ok = [W4]::GetWindowRect($h, [ref]$r)
  Write-Output ("rect ok=" + $ok + " " + $r.Left + "," + $r.Top + "," + $r.Right + "," + $r.Bottom)
  [W4]::GetWindowRect($h, [ref]$r) | Out-Null
  $w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
  $bmp = New-Object System.Drawing.Bitmap $w, $ht
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size $w, $ht))
  $p = 'C:/Users/Lab/AppData/Local/hermes/profiles/specessa/workspace/sint-lift/charmap_screen.png'
  $bmp.Save($p)
  Write-Output ("saved " + $p + " " + $w + "x" + $ht)
}
