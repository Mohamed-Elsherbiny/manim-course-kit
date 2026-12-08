# Export the text (and slide pictures) of an Office file through Office itself (COM automation).
# Used for files that markitdown cannot read: files protected by a sensitivity label / IRM (the
# user's own Office session decrypts them) and legacy .ppt/.doc files. Writes UTF-8 Markdown.
param(
    [Parameter(Mandatory = $true)][string]$Path,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Images = "",
    [int]$ImageWidth = 960
)
$ErrorActionPreference = "Stop"
$sb = New-Object System.Text.StringBuilder
function Add-Line([string]$text) { [void]$sb.AppendLine($text) }
function Clean([string]$text) {
    if ($null -eq $text) { return "" }
    return ($text -replace "`r`n", "`n" -replace "`r", "`n" -replace [char]11, "`n").Trim()
}
function Add-ShapeText($shape, [string]$skip) {
    try {
        if ($shape.Type -eq 6) {  # msoGroup
            foreach ($item in $shape.GroupItems) { Add-ShapeText $item $skip }
            return
        }
        if ($shape.HasTable) {
            $table = $shape.Table
            for ($r = 1; $r -le $table.Rows.Count; $r++) {
                $cells = @()
                for ($c = 1; $c -le $table.Columns.Count; $c++) {
                    $cells += (Clean $table.Cell($r, $c).Shape.TextFrame.TextRange.Text) -replace "`n", " "
                }
                Add-Line ("| " + ($cells -join " | ") + " |")
                if ($r -eq 1) { Add-Line ("|" + ("---|" * $table.Columns.Count)) }
            }
            Add-Line ""
            return
        }
        if ($shape.HasTextFrame -and $shape.TextFrame.HasText) {
            $text = Clean $shape.TextFrame.TextRange.Text
            if ($text -and $text -ne $skip) { Add-Line $text; Add-Line "" }
        }
    } catch { }
}

$ext = [IO.Path]::GetExtension($Path).ToLowerInvariant()
if (@(".pptx", ".ppt", ".pptm", ".ppsx", ".pps", ".potx") -contains $ext) {
    $app = New-Object -ComObject PowerPoint.Application
    $deck = $app.Presentations.Open($Path, -1, 0, 0)  # read-only, no window
    try {
        $ratio = $deck.PageSetup.SlideHeight / $deck.PageSetup.SlideWidth
        if ($Images) { New-Item -ItemType Directory -Force -Path $Images | Out-Null }
        $i = 0
        foreach ($slide in $deck.Slides) {
            $i++
            $title = ""
            try { if ($slide.Shapes.HasTitle) { $title = Clean $slide.Shapes.Title.TextFrame.TextRange.Text } } catch { }
            Add-Line "<!-- Slide number: $i -->"
            if ($title) { Add-Line ("# " + ($title -replace "`n", " ")) } else { Add-Line "# Slide $i" }
            Add-Line ""
            foreach ($shape in $slide.Shapes) { Add-ShapeText $shape $title }
            try {
                $notes = Clean $slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text
                if ($notes) { Add-Line "### Notes:"; Add-Line $notes; Add-Line "" }
            } catch { }
            if ($Images) {
                $png = Join-Path $Images ("slide{0:D3}.png" -f $i)
                $slide.Export($png, "PNG", $ImageWidth, [int]($ImageWidth * $ratio))
                Add-Line ("Slide picture: ``" + $png + "``")
                Add-Line ""
            }
        }
    } finally {
        $deck.Close()
        if ($app.Presentations.Count -eq 0) { $app.Quit() }
    }
} elseif (@(".docx", ".doc", ".docm", ".rtf", ".odt", ".dotx") -contains $ext) {
    $app = New-Object -ComObject Word.Application
    $app.Visible = $false
    $doc = $app.Documents.Open($Path, $false, $true, $false)  # no conversion prompt, read-only, not in MRU
    try {
        foreach ($para in $doc.Paragraphs) {
            $text = Clean $para.Range.Text
            if (-not $text) { continue }
            $level = $para.OutlineLevel  # 1..9 headings, 10 body text
            if ($level -ge 1 -and $level -le 6) { Add-Line (("#" * $level) + " " + $text) } else { Add-Line $text }
            Add-Line ""
        }
    } finally {
        $doc.Close(0)
        if ($app.Documents.Count -eq 0) { $app.Quit() }
    }
} else {
    throw "unsupported file type for Office export: $ext"
}
[IO.File]::WriteAllText($Out, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
