"""El repositorio es público: solo RFC genéricos del SAT y correos @ejemplo.mx."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RFC_GENERICOS = {"AAA010101AAA", "BBB020202BBB", "CCC030303CCC", "XAXX010101000", "XEXX010101000"}
RFC = re.compile(r"(?<![A-ZÑ&])[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}(?![A-Z0-9])")
CORREO = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,})\b")


def test_solo_datos_genericos() -> None:
    archivos = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    malos: set[str] = set()
    for nombre in archivos:
        if nombre.endswith("package-lock.json"):
            continue
        texto = (ROOT / nombre).read_text(encoding="utf-8")
        malos |= {f"{nombre}: {r}" for r in RFC.findall(texto) if r not in RFC_GENERICOS}
        malos |= {f"{nombre}: @{m[1]}" for m in CORREO.finditer(texto) if m[1] != "ejemplo.mx"}
    assert not malos, sorted(malos)
