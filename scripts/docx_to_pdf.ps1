# 用 Word 把 .docx 导出为 .pdf（Windows，需已安装 Microsoft Word）
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts/docx_to_pdf.ps1 docs/复赛/统一镜像自测.docx

param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [string]$Pdf
)

$ErrorActionPreference = "Stop"

$docxPath = (Resolve-Path $Docx).Path
if (-not $Pdf) {
    $Pdf = [System.IO.Path]::ChangeExtension($docxPath, ".pdf")
}
$pdfPath = [System.IO.Path]::GetFullPath($Pdf)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $doc = $word.Documents.Open($docxPath, $false, $true)
    # 17 = wdExportFormatPDF
    $doc.ExportAsFixedFormat($pdfPath, 17)
    $doc.Close(0)
    Write-Output $pdfPath
}
finally {
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
