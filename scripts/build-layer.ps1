# Build the reportlab Lambda layer with LINUX wheels (PLAN.md §8).
# `sam build` on Windows would package Windows Pillow binaries, which crash on Lambda.
#
#   .\scripts\build-layer.ps1            # from the repo root
#
# Output: backend/layer/python/ (gitignored). template.yaml points ContentUri at layer/ with
# no BuildMethod, so SAM uploads this folder as it is. Then: cd backend; sam build; sam deploy
param(
    [string]$Python = "C:\Users\KIIT\venvs\codequest\Scripts\python.exe"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root "backend\layer\python"
$req = Join-Path $root "backend\layer\requirements.txt"

if (Test-Path $target) { Remove-Item -Recurse -Force $target }
New-Item -ItemType Directory -Force $target | Out-Null

$pkgs = if (Test-Path $req) { @("-r", $req) } else { @("reportlab") }
& $Python -m pip install --quiet --platform manylinux2014_x86_64 --only-binary=:all: `
    --python-version 3.12 --implementation cp --target $target @pkgs
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# Trim what Lambda never uses (keeps the layer small and the upload fast).
Get-ChildItem $target -Recurse -Directory -Include "__pycache__", "tests" | Remove-Item -Recurse -Force
# pip drops Windows console-script wrappers (bin\*.exe) even for Linux wheels: Lambda never uses them.
if (Test-Path (Join-Path $target "bin")) { Remove-Item -Recurse -Force (Join-Path $target "bin") }

& $Python (Join-Path $PSScriptRoot "check_layer.py") $target
if ($LASTEXITCODE -ne 0) { throw "layer check failed" }
