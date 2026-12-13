"""Check a built Lambda layer folder before `sam deploy` (run by build-layer.ps1).

    python scripts/check_layer.py backend/layer/python

Fails if: reportlab or Pillow is missing, any compiled extension is a Windows/macOS binary
(.pyd/.dll/.dylib) instead of a Linux x86_64 .so for CPython 3.12, or the unzipped size is
over Lambda's 250 MB limit.
"""
import sys
from pathlib import Path

LIMIT_MB = 250


def check(folder: Path) -> list[str]:
    problems = []
    if not (folder / "reportlab" / "__init__.py").exists():
        problems.append("reportlab is missing")
    if not (folder / "PIL" / "__init__.py").exists():
        problems.append("Pillow (PIL) is missing")
    for f in folder.rglob("*"):
        if f.suffix.lower() in {".pyd", ".dll", ".dylib", ".exe"}:
            problems.append(f"non-Linux binary: {f.relative_to(folder)}")
        if f.suffix == ".so" and "cpython" in f.name and "312" not in f.name:
            problems.append(f"wrong Python version: {f.name}")
        if f.suffix == ".so" and f.read_bytes()[:4] != b"\x7fELF":
            problems.append(f"not an ELF binary: {f.name}")
    sos = [f for f in folder.rglob("*.so*") if f.is_file()]
    if not any("x86_64" in f.name for f in sos):
        problems.append("no x86_64-linux extension found (did pip pick the right platform?)")
    size_mb = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6
    if size_mb > LIMIT_MB:
        problems.append(f"layer is {size_mb:.0f} MB, over the {LIMIT_MB} MB unzipped limit")
    print(f"{folder}: {size_mb:.1f} MB, {len(sos)} Linux shared objects")
    return problems


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "backend/layer/python")
    issues = check(target)
    for p in issues:
        print("FAIL:", p)
    print("OK" if not issues else f"{len(issues)} problem(s)")
    sys.exit(1 if issues else 0)
