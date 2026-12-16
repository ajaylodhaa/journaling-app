$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$outDir = Join-Path (Get-Location) 'report_assets'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function New-Canvas([int]$width, [int]$height) {
    $bitmap = New-Object System.Drawing.Bitmap($width, $height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $graphics.Clear([System.Drawing.Color]::FromArgb(247, 249, 252))
    return @{ Bitmap = $bitmap; Graphics = $graphics }
}

function Save-Canvas($canvas, [string]$path) {
    $canvas.Graphics.Dispose()
    $canvas.Bitmap.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $canvas.Bitmap.Dispose()
}

function New-Font([float]$size, [System.Drawing.FontStyle]$style = [System.Drawing.FontStyle]::Regular) {
    return New-Object System.Drawing.Font('Segoe UI', $size, $style, [System.Drawing.GraphicsUnit]::Pixel)
}

function Draw-Text($g, [string]$text, [float]$x, [float]$y, $font, $brush) {
    $g.DrawString($text, $font, $brush, $x, $y)
}

function Draw-Arrow($g, [int]$x1, [int]$y1, [int]$x2, [int]$y2, $pen) {
    $g.DrawLine($pen, $x1, $y1, $x2, $y2)
    $dx = [double]($x2 - $x1)
    $dy = [double]($y2 - $y1)
    $angle = [Math]::Atan2($dy, $dx)
    $length = 18
    $spread = 0.55
    $p1 = New-Object System.Drawing.PointF($x2, $y2)
    $p2 = New-Object System.Drawing.PointF(($x2 - $length * [Math]::Cos($angle - $spread)), ($y2 - $length * [Math]::Sin($angle - $spread)))
    $p3 = New-Object System.Drawing.PointF(($x2 - $length * [Math]::Cos($angle + $spread)), ($y2 - $length * [Math]::Sin($angle + $spread)))
    $g.FillPolygon($pen.Brush, @($p1, $p2, $p3))
}

# Architecture diagram
$c = New-Canvas 1800 900
$g = $c.Graphics
$title = New-Font 42 ([System.Drawing.FontStyle]::Bold)
$subtitle = New-Font 25
$boxTitle = New-Font 32 ([System.Drawing.FontStyle]::Bold)
$body = New-Font 25
$label = New-Font 22 ([System.Drawing.FontStyle]::Bold)
$navy = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(27, 47, 76))
$ink = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(43, 55, 72))
$muted = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(92, 107, 126))
$blue = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(226, 238, 255))
$green = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(226, 246, 239))
$purple = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(240, 233, 255))
$border = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(108, 139, 176), 4)
$arrowPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(65, 104, 161), 6)
$arrowPen.EndCap = [System.Drawing.Drawing2D.LineCap]::Flat
Draw-Text $g 'Mindful Journal | Request and data flow' 75 55 $title $navy
Draw-Text $g 'Server-rendered Flask application; browser-only features remain on the client.' 78 115 $subtitle $muted
$g.FillRectangle($blue, 70, 260, 440, 385)
$g.DrawRectangle($border, 70, 260, 440, 385)
$g.FillRectangle($green, 680, 260, 500, 385)
$g.DrawRectangle($border, 680, 260, 500, 385)
$g.FillRectangle($purple, 1350, 260, 380, 385)
$g.DrawRectangle($border, 1350, 260, 380, 385)
Draw-Text $g 'BROWSER' 105 290 $boxTitle $navy
Draw-Text $g 'Jinja-rendered pages' 105 365 $body $ink
Draw-Text $g 'CSS and page interactions' 105 410 $body $ink
Draw-Text $g 'Voice input (if supported)' 105 455 $body $ink
Draw-Text $g 'Theme preference: localStorage' 105 500 $body $ink
Draw-Text $g 'Flask routes and validation' 720 365 $body $ink
Draw-Text $g 'Session, authentication, CSRF' 720 410 $body $ink
Draw-Text $g 'TextBlob mood classification' 720 455 $body $ink
Draw-Text $g 'Parameterized SQLite queries' 720 500 $body $ink
Draw-Text $g 'SQLITE DATABASE' 1380 290 $boxTitle $navy
Draw-Text $g 'users' 1380 375 $body $ink
Draw-Text $g 'entries' 1380 420 $body $ink
Draw-Text $g 'prompts' 1380 465 $body $ink
Draw-Arrow $g 525 400 660 400 $arrowPen
Draw-Arrow $g 1195 400 1330 400 $arrowPen
Draw-Text $g 'HTTP request' 535 345 $label $muted
Draw-Text $g 'query / commit' 1190 345 $label $muted
Draw-Arrow $g 1330 535 1195 535 $arrowPen
Draw-Arrow $g 660 535 525 535 $arrowPen
Draw-Text $g 'rows' 1240 550 $label $muted
Draw-Text $g 'HTML / export' 535 550 $label $muted
Draw-Text $g 'Account-owned journal data is queried using the authenticated user id.' 78 730 $subtitle $ink
Save-Canvas $c (Join-Path $outDir 'architecture.png')

# Conceptual polarity threshold graph
$c = New-Canvas 1800 850
$g = $c.Graphics
$title = New-Font 42 ([System.Drawing.FontStyle]::Bold)
$body = New-Font 27
$small = New-Font 22
$navyBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(27, 47, 76))
$inkBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(43, 55, 72))
$mutedBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(92, 107, 126))
$negBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 226, 226))
$neuBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(235, 239, 245))
$posBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(220, 245, 229))
$axisPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(62, 76, 96), 4)
$tickPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(62, 76, 96), 3)
Draw-Text $g 'Sentiment polarity threshold graph' 70 50 $title $navyBrush
Draw-Text $g 'Conceptual score scale from TextBlob; this is not measured user data.' 72 110 $body $mutedBrush
$left = 180; $right = 1620; $y = 425
$xNeg = [int]($left + (($right - $left) * 0.45))
$xPos = [int]($left + (($right - $left) * 0.55))
$g.FillRectangle($negBrush, $left, 270, ($xNeg - $left), 300)
$g.FillRectangle($neuBrush, $xNeg, 270, ($xPos - $xNeg), 300)
$g.FillRectangle($posBrush, $xPos, 270, ($right - $xPos), 300)
$g.DrawLine($axisPen, $left, $y, $right, $y)
foreach ($x in @($left, $xNeg, [int](($left + $right) / 2), $xPos, $right)) {
    $g.DrawLine($tickPen, $x, ($y - 15), $x, ($y + 15))
}
Draw-Text $g 'NEGATIVE' 390 315 (New-Font 30 ([System.Drawing.FontStyle]::Bold)) $inkBrush
Draw-Text $g 'NEUTRAL' 790 315 (New-Font 30 ([System.Drawing.FontStyle]::Bold)) $inkBrush
Draw-Text $g 'POSITIVE' 1210 315 (New-Font 30 ([System.Drawing.FontStyle]::Bold)) $inkBrush
Draw-Text $g '-1.0' ($left - 15) 470 $body $inkBrush
Draw-Text $g '-0.1' ($xNeg - 35) 470 $body $inkBrush
Draw-Text $g '0' ((($left + $right) / 2) - 12) 470 $body $inkBrush
Draw-Text $g '+0.1' ($xPos - 30) 470 $body $inkBrush
Draw-Text $g '+1.0' ($right - 55) 470 $body $inkBrush
Draw-Text $g 'score < -0.1' 310 625 $small $mutedBrush
Draw-Text $g '-0.1 <= score <= +0.1' 735 625 $small $mutedBrush
Draw-Text $g 'score > +0.1' 1245 625 $small $mutedBrush
Draw-Text $g 'Mood labels are explanatory summaries, not clinical assessments.' 72 730 $body $mutedBrush
Save-Canvas $c (Join-Path $outDir 'sentiment_thresholds.png')

function New-CodeImage([string]$path, [string]$titleText, [string[]]$lines) {
    $height = [Math]::Max(650, 155 + ($lines.Length * 43))
    $c = New-Canvas 1800 $height
    $g = $c.Graphics
    $g.Clear([System.Drawing.Color]::FromArgb(19, 25, 36))
    $headerBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 40, 56))
    $g.FillRectangle($headerBrush, 0, 0, 1800, 110)
    $titleFont = New-Font 31 ([System.Drawing.FontStyle]::Bold)
    $codeFont = New-Object System.Drawing.Font('Consolas', 27, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
    $lineFont = New-Object System.Drawing.Font('Consolas', 24, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
    $titleBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(229, 238, 250))
    $numBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(111, 130, 153))
    $codeBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(205, 220, 239))
    Draw-Text $g $titleText 55 35 $titleFont $titleBrush
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $lineY = 135 + ($i * 43)
        Draw-Text $g ('{0,2}' -f ($i + 1)) 55 $lineY $lineFont $numBrush
        $line = $lines[$i]
        $brush = $codeBrush
        if ($line.TrimStart().StartsWith('def ') -or $line.TrimStart().StartsWith('if ') -or $line.TrimStart().StartsWith('elif ') -or $line.TrimStart().StartsWith('return ')) {
            $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(125, 196, 255))
        } elseif ($line.Contains('SELECT ') -or $line.Contains('UPDATE ')) {
            $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(158, 220, 177))
        }
        Draw-Text $g $line 115 $lineY $codeFont $brush
    }
    Save-Canvas $c $path
}

New-CodeImage (Join-Path $outDir 'code_mood.png') 'app.py | Mood classification excerpt' @(
    'def get_mood(text):',
    '    polarity = TextBlob(text).sentiment.polarity',
    '    if polarity > 0.1:',
    '        return "Positive"',
    '    elif polarity < -0.1:',
    '        return "Negative"',
    '    return "Neutral"'
)

New-CodeImage (Join-Path $outDir 'code_delete.png') 'app.py | Ownership check and soft delete' @(
    'token = session.pop("_csrf_token", None)',
    'if not token or token != request.form.get("csrf_token"):',
    '    flash("Invalid security token.", "error")',
    '    return redirect(url_for("index"))',
    'user = get_current_user()',
    'db = get_db()',
    'entry = db.execute(',
    '    "SELECT id FROM entries WHERE id = ? AND user_id = ? AND is_deleted = 0",',
    '    (entry_id, user["id"]),',
    ').fetchone()',
    'if not entry:',
    '    flash("Entry not found.", "error")',
    '    return redirect(url_for("index"))',
    'db.execute(',
    '    "UPDATE entries SET is_deleted = 1, deleted_at = ? WHERE id = ?",',
    '    (datetime.utcnow().isoformat(), entry_id),',
    ')',
    'db.commit()'
)
