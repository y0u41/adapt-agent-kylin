<#
.SYNOPSIS
    只更新目录页码并导出 PDF，不改任何排版。

.DESCRIPTION
    技术方案.docx 的正文与目录格式由作者手工定稿，不能用 format_docx.py 或
    export_pdf.ps1（后者会重设目录字号/缩进）。
    本脚本只做两件事：重排页码、把目录里的页码更新为最新（UpdatePageNumbers
    不会重建目录条目，也不会动字体与缩进），然后导出 PDF。

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/export_pdf_keepformat.ps1 `
        -Docx "docs/初赛/技术方案/技术方案.docx"
#>
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [string]$Pdf = ""
)

$ErrorActionPreference = "Stop"
$Docx = (Resolve-Path $Docx).Path
if ([string]::IsNullOrWhiteSpace($Pdf)) {
    $Pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $doc = $word.Documents.Open($Docx, $false, $false)

    $doc.Repaginate()
    $tocCount = $doc.TablesOfContents.Count
    if ($tocCount -gt 0) {
        for ($i = 1; $i -le $tocCount; $i++) {
            $doc.TablesOfContents.Item($i).UpdatePageNumbers()
        }
    }
    $doc.Repaginate()

    $pages = $doc.ComputeStatistics(2)   # wdStatisticPages
    $words = $doc.ComputeStatistics(0)   # wdStatisticWords

    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)   # wdExportFormatPDF
    $doc.Close($false)

    Write-Output "PDF  : $Pdf"
    Write-Output "页数 : $pages"
    Write-Output "字数 : $words"
    Write-Output "目录 : $tocCount 个，仅更新页码"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
