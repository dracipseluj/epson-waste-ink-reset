"""Build a single-file PowerShell release without bundling dependencies or local data."""

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "Epson-ET2800-E11.ps1"
MARKER = "$engine = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'entretien.py'), [Text.Encoding]::UTF8)"


def inline_terms(shell):
    start = shell.index("function Get-ProjectTerms {")
    end = shell.index("function Test-Empreinte", start)
    contents = "\n\n".join((ROOT / name).read_text(encoding="utf-8").rstrip()
                           for name in ("LICENSE", "THIRD_PARTY.md"))
    if any(line.startswith("'@") for line in contents.splitlines()):
        raise ValueError("Unsafe PowerShell here-string in project terms")
    block = "function Get-ProjectTerms {\n@'\n" + contents + "\n'@\n}\n\n"
    return shell[:start] + block + shell[end:]


def render():
    shell = (ROOT / SCRIPT).read_text(encoding="utf-8-sig")
    engine = (ROOT / "entretien.py").read_text(encoding="utf-8").rstrip()
    if shell.count(MARKER) != 1 or any(line.startswith("'@") for line in engine.splitlines()):
        raise ValueError("Unsafe PowerShell here-string or missing engine marker")
    compile(engine, "entretien.py", "exec")
    script = inline_terms(shell).replace(MARKER, "$engine = @'\n" + engine + "\n'@\n")
    return script.replace("\n", "\r\n").encode("utf-8-sig")


def main():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    data = render()
    (dist / SCRIPT).write_bytes(data)
    line = f"{hashlib.sha256(data).hexdigest()}  {SCRIPT}\n"
    (dist / "SHA256SUMS").write_text(line, encoding="ascii", newline="\n")
    print(line.strip())


if __name__ == "__main__":
    main()
