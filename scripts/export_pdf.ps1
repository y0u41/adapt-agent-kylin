<#
.SYNOPSIS
    更新 Word 文档域（目录/页码）、规范化目录排版，并导出 PDF。

.DESCRIPTION
    build_doc.py 只负责把 Markdown 渲染成 docx；目录由 Word 生成。
    Word 生成目录时会重建 toc 1 / toc 2 样式（autoRedefine），
    所以在导出阶段统一做一次排版：单倍行距、编号对齐、字号统一。

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/export_pdf.ps1 `
        -Docx docs/初赛/技术方案/技术方案.docx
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

    # 1. 更新全部域与目录
    try { $doc.Fields.Update() | Out-Null } catch { }
    try {
        if ($doc.TablesOfContents.Count -gt 0) {
            $doc.TablesOfContents.Item(1).Update()
        }
    } catch { }

    # 2. 目录排版：单倍行距、去掉首行缩进、二级缩进 2 字符
    foreach ($p in $doc.Paragraphs) {
        $styleName = $p.Style.NameLocal
        if ($styleName -match '^(toc|目录)\s*1$') {
            $p.Format.LineSpacingRule = 0      # wdLineSpaceSingle
            $p.Format.SpaceBefore = 0
            $p.Format.SpaceAfter = 3
            $p.Format.FirstLineIndent = 0
            $p.Format.LeftIndent = 0
            $p.Range.Font.Size = 12
            $p.Range.Font.Bold = $true
        }
        elseif ($styleName -match '^(toc|目录)\s*2$') {
            $p.Format.LineSpacingRule = 0
            $p.Format.SpaceBefore = 0
            $p.Format.SpaceAfter = 0
            $p.Format.FirstLineIndent = 0
            $p.Format.LeftIndent = 24
            $p.Range.Font.Size = 10.5
            $p.Range.Font.Bold = $false
        }
    }

    $doc.Repaginate()
    $pages = $doc.ComputeStatistics(2)   # wdStatisticPages
    $words = $doc.ComputeStatistics(0)   # wdStatisticWords

    # 3. 保存 docx（目录排版随之落盘）并导出 PDF
    $doc.Save()
    # wdExportOptimizeForOnScreen=1：不嵌入完整字体，PDF 体积显著下降；
    # 参数顺序：Out, Format, OpenAfter, OptimizeFor, Range, From, To, Item,
    #           IncludeDocProps, KeepIRM, CreateBookmarks, DocStructureTags,
    #           BitmapMissingFonts, UseISO19005_1
    $doc.ExportAsFixedFormat($Pdf, 17, $false, 1, 0, 0, 0, 0, $true, $true, 1, $true, $false, $false)
    $doc.Close($false)


    Write-Output "PDF  : $Pdf"
    Write-Output "页数 : $pages"
    Write-Output "字数 : $words"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
