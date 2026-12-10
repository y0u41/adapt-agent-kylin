param(
    [Parameter(Mandatory = $true)][string]$Input,
    [string]$Output,
    [int]$Crf = 20,
    [string]$MaxRate = "4000k",
    [int]$Height = 0,
    [int]$Fps = 30
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $Input)) { throw "找不到输入文件: $Input" }
if (-not $Output) {
    $dir = Split-Path $Input -Parent
    $base = [IO.Path]::GetFileNameWithoutExtension($Input)
    $Output = Join-Path $dir "$base-压缩.mp4"
}

function Resolve-Ffmpeg {
    $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $candidates = @(
        "$env:TEMP\opencode\ffmpeg",
        "C:\ffmpeg",
        "D:\ffmpeg"
    )
    foreach ($root in $candidates) {
        if (Test-Path $root) {
            $exe = Get-ChildItem $root -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($exe) { return $exe.FullName }
        }
    }
    throw "找不到 ffmpeg.exe。可从 https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip 下载后解压到 C:\ffmpeg"
}

$ffmpeg = Resolve-Ffmpeg

# Height=0 表示保持原分辨率；否则按等比缩放到指定高度
if ($Height -gt 0) {
    $vf = "scale=-2:$Height`:flags=lanczos,fps=$Fps"
} else {
    $vf = "fps=$Fps"
}

$args = @(
    "-hide_banner", "-y",
    "-i", $Input,
    "-vf", $vf,
    "-c:v", "libx264", "-preset", "slow",
    "-crf", "$Crf",
    "-maxrate", $MaxRate, "-bufsize", "$([int]($MaxRate.TrimEnd('k')) * 2)k",
    "-profile:v", "high", "-level", "4.2",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "96k",
    "-movflags", "+faststart",
    $Output
)

Write-Host "ffmpeg: $ffmpeg"
Write-Host "输出: $Output"
& $ffmpeg @args
if ($LASTEXITCODE -ne 0) { throw "ffmpeg 失败，退出码 $LASTEXITCODE" }

$sizeMb = [math]::Round((Get-Item $Output).Length / 1MB, 1)
Write-Host "完成: $sizeMb MB"
if ($sizeMb -ge 200) {
    Write-Warning "仍超过 200 MB，请把 -Crf 调到 22、或加 -Height 1200 后重跑。"
}
