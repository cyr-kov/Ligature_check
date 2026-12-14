<#
.SYNOPSIS
  Checks a PDF for broken ligatures (fi, ti, ft, fk...) that make ATS systems miss keywords.

.DESCRIPTION
  1. Extracts text with pdftotext and checks that the keywords are found whole.
  2. Looks for Unicode ligature characters (U+FB00-U+FB06), which ATS may not match.
  3. Runs pdffonts and checks that every font has a ToUnicode map (uni = yes).

  Requires poppler (pdftotext, pdffonts) in PATH. Install one of:
    scoop install poppler
    choco install poppler

.EXAMPLE
  .\Test-PdfLigatures.ps1 -Path .\resume.pdf
  .\Test-PdfLigatures.ps1 -Path .\resume.pdf -Words Kafka,Istio,Terraform
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Path,

    [string[]]$Words = @(
        'Kafka', 'Istio', 'Actions', 'Workflows', 'Terraform', 'Kubernetes',
        'certificates', 'practice', 'configuration', 'virtualization',
        'replication', 'office', 'profile', 'traffic', 'Artifactory', 'Uptime'
    )
)

$ErrorActionPreference = 'Stop'

foreach ($tool in 'pdftotext', 'pdffonts') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Not found: $tool. Install poppler: 'scoop install poppler' or 'choco install poppler'." -ForegroundColor Red
        exit 2
    }
}

$pdf = (Resolve-Path $Path).Path
$tmp = [System.IO.Path]::GetTempFileName()
$problems = 0
$missing = 0

try {
    # 1. Text extraction
    & pdftotext -enc UTF-8 $pdf $tmp
    $text = Get-Content -Path $tmp -Raw -Encoding UTF8

    Write-Host "`n== 1. Keywords ==" -ForegroundColor Cyan
    foreach ($w in $Words) {
        if ($text -match [regex]::Escape($w)) {
            Write-Host ("  OK       {0}" -f $w) -ForegroundColor Green
        }
        else {
            $missing++
            Write-Host ("  MISSING  {0}  (absent from the CV, or broken)" -f $w) -ForegroundColor Yellow
        }
    }

    # 2. Unicode ligature characters
    Write-Host "`n== 2. Unicode ligature characters (U+FB00-U+FB06) ==" -ForegroundColor Cyan
    $lig = [regex]::Matches($text, '\S*[ﬀ-ﬆ]\S*')
    if ($lig.Count -eq 0) {
        Write-Host "  OK       none found" -ForegroundColor Green
    }
    else {
        $problems++
        Write-Host ("  PROBLEM  {0} word(s) contain ligature characters:" -f $lig.Count) -ForegroundColor Red
        $lig | ForEach-Object { $_.Value } | Sort-Object -Unique | ForEach-Object { Write-Host "           $_" }
    }

    # 3. Fonts and ToUnicode maps
    Write-Host "`n== 3. Fonts (uni must be 'yes') ==" -ForegroundColor Cyan
    $fontLines = & pdffonts $pdf | Select-Object -Skip 2
    foreach ($line in $fontLines) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        $t = $line -split '\s+' | Where-Object { $_ -ne '' }
        # last columns: emb sub uni objectID gen
        $uni  = $t[$t.Count - 3]
        $name = $t[0]
        if ($uni -eq 'yes') {
            Write-Host ("  OK       {0}" -f $name) -ForegroundColor Green
        }
        else {
            $problems++
            Write-Host ("  PROBLEM  {0}  (no ToUnicode map, text may extract wrong)" -f $name) -ForegroundColor Red
        }
    }

    # Summary
    Write-Host ""
    if ($problems -eq 0 -and $missing -eq 0) {
        Write-Host "Result: no ligature problems found." -ForegroundColor Green
    }
    elseif ($problems -eq 0) {
        Write-Host ("Result: no ligature characters, but {0} keyword(s) missing. If they are in your CV, the PDF lost letters: re-export it." -f $missing) -ForegroundColor Yellow
    }
    else {
        Write-Host ("Result: {0} problem(s) found. Re-export the PDF with ligatures off or with a different font." -f $problems) -ForegroundColor Red
    }

    Write-Host "`nTip: see the full extracted text with:  pdftotext -enc UTF-8 `"$pdf`" -"
}
finally {
    Remove-Item $tmp -ErrorAction SilentlyContinue
}
