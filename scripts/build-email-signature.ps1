Add-Type -AssemblyName System.Drawing

$projectRoot = Split-Path -Parent $PSScriptRoot
$logoPath = Join-Path $projectRoot 'static/images/kraftaa-wordmark.png'
$outputPath = Join-Path $projectRoot 'static/images/kraftaa-email-signature.png'

$bitmap = [System.Drawing.Bitmap]::new(1200, 360)
$bitmap.SetResolution(144, 144)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit

try {
    $canvas = [System.Drawing.Rectangle]::new(0, 0, 1200, 360)
    $background = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        $canvas,
        [System.Drawing.Color]::FromArgb(7, 19, 22),
        [System.Drawing.Color]::FromArgb(13, 43, 43),
        0
    )
    $graphics.FillRectangle($background, $canvas)
    $background.Dispose()

    $border = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(51, 102, 99), 2)
    $graphics.DrawRectangle($border, 1, 1, 1197, 357)
    $border.Dispose()

    $accent = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(93, 211, 197), 4)
    $graphics.DrawLine($accent, 72, 0, 295, 0)
    $accent.Dispose()

    $divider = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(55, 105, 103), 2)
    $graphics.DrawLine($divider, 612, 78, 612, 282)
    $divider.Dispose()

    $logo = [System.Drawing.Image]::FromFile($logoPath)
    try {
        $graphics.DrawImage($logo, [System.Drawing.Rectangle]::new(72, 103, 440, 110))
    } finally {
        $logo.Dispose()
    }

    $smallFont = [System.Drawing.Font]::new('Arial', 19, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $bodyFont = [System.Drawing.Font]::new('Arial', 27, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
    $detailFont = [System.Drawing.Font]::new('Arial', 29, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
    $accentBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(112, 221, 207))
    $bodyBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(204, 226, 223))
    $whiteBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::White)
    try {
        $graphics.DrawString('Fans at the heart of what happens next.', $bodyFont, $bodyBrush, 76, 230)
        $graphics.DrawString('WEBSITE', $smallFont, $accentBrush, 675, 94)
        $graphics.DrawString('kraftaa.com', $detailFont, $whiteBrush, 672, 123)
        $graphics.DrawString('CONTACT', $smallFont, $accentBrush, 675, 192)
        $graphics.DrawString('support@kraftaa.com', $detailFont, $whiteBrush, 672, 221)
    } finally {
        $smallFont.Dispose()
        $bodyFont.Dispose()
        $detailFont.Dispose()
        $accentBrush.Dispose()
        $bodyBrush.Dispose()
        $whiteBrush.Dispose()
    }

    $bitmap.Save($outputPath, [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
    $graphics.Dispose()
    $bitmap.Dispose()
}

Write-Output $outputPath
