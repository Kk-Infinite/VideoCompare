param(
    [string]$Output = 'dist'
)

$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$python = Join-Path $project 'python-3.10.11-embed-amd64\python.exe'
$buildTools = Join-Path $PSScriptRoot 'tools'
$destination = Join-Path $project $Output
$work = Join-Path $PSScriptRoot "work-$Output"
if (Test-Path -LiteralPath (Join-Path $destination 'VideoCompare')) {
    throw "Output already exists. Use a new -Output directory."
}
if (-not (Test-Path -LiteralPath (Join-Path $buildTools 'PyInstaller'))) {
    & $python -m pip --isolated install --only-binary=:all: --target $buildTools PyInstaller==6.22.3
    if ($LASTEXITCODE) { throw "Build dependency installation failed." }
}
& $python (Join-Path $PSScriptRoot 'freeze.py') $destination $work
if ($LASTEXITCODE) { throw "PyInstaller build failed." }
