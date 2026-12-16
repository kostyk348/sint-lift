Add-Type -AssemblyName System.Drawing
$out = 'C:/Users/Lab/AppData/Local/hermes/profiles/specessa/workspace/sint-lift/charmap_screen.png'
$coords = $args
if ($coords.Count -lt 4) {
    Write-Output "usage: shot.ps1 L T R B"
    exit 1
}
$L = [int]$coords[0]; $T = [int]$coords[1]; $R = [int]$coords[2]; $B = [int]$coords[3]
$w = $R - $L; $h = $B - $T
if ($w -le 0 -or $h -le 0) { Write-Output "bad rect"; exit 1 }
$bmp = New-Object System.Drawing.Bitmap $w, $h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($L, $T, 0, 0, (New-Object System.Drawing.Size $w, $h))
$bmp.Save($out)
Write-Output ("saved " + $out + " " + $w + "x" + $h)
