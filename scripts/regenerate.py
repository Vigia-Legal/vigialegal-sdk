#!/usr/bin/env python3
"""Regenera openapi/, los tipos de TypeScript y Python y la colección Bruno.

    python3 scripts/regenerate.py                       # desde la referencia pública publicada
    python3 scripts/regenerate.py --es A.json --en B.json  # desde archivos locales
    python3 scripts/regenerate.py --offline             # solo vuelve a generar desde openapi/

Si la fuente trae MENOS operaciones o webhooks que openapi/, se detiene (por ejemplo, cuando la
referencia publicada todavía no incluye una ruta nueva). Use --allow-removals para aceptarlo.
Requiere: Node (npm ci en typescript/) y uv (para datamodel-code-generator).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.vigialegal.mx/desarrolladores"
ARCHIVOS = {"es": "openapi.es.json", "en": "openapi.json"}
METODOS = ("get", "post", "put", "patch", "delete")
FUENTE_ATRASADA = 3  # código de salida: la fuente trae menos operaciones
# Valores de ejemplo de la fuente que se sustituyen por otros neutros.
SUSTITUCIONES = (
    (r"\b[A-Z]{3}-0042\b", "CT-0042"),
    (r"con el de [A-Z]{2,} es", "con un perfil de ejemplo es"),
    (r"with the [A-Z]{2,} profile it is", "with a sample profile it is"),
    (r"@example\.(?:com|org)\b", "@ejemplo.mx"),
)
# Los únicos RFC que pueden quedar en el repositorio: genéricos del SAT.
RFC_GENERICOS = ("AAA010101AAA", "BBB020202BBB", "CCC030303CCC", "XAXX010101000")
# Reemplazo de cualquier otro, por orden de aparición.
RFC_DE_REEMPLAZO = ("AAA010101AAA", "CCC030303CCC", "XAXX010101000")
RFC = re.compile(r"(?<![A-ZÑ&])[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}(?![A-Z0-9])")


def operaciones(spec: dict[str, Any]) -> set[str]:
    rutas = {f"{m.upper()} {p}" for p, o in spec["paths"].items() for m in o if m in METODOS}
    return rutas | {f"webhook {w}" for w in spec.get("webhooks", {})}


def limpiar(texto: str) -> str:
    for patron, hasta in SUSTITUCIONES:
        texto = re.sub(patron, hasta, texto)
    otros = dict.fromkeys(r for r in RFC.findall(texto) if r not in RFC_GENERICOS)
    nuevos = {r: RFC_DE_REEMPLAZO[i % len(RFC_DE_REEMPLAZO)] for i, r in enumerate(otros)}
    return RFC.sub(lambda m: nuevos.get(m[0], m[0]), texto)


def actualizar_specs(args: argparse.Namespace) -> None:
    for idioma, nombre in ARCHIVOS.items():
        local = getattr(args, idioma)
        if local:
            crudo = Path(local).read_text(encoding="utf-8")
        else:
            with urllib.request.urlopen(f"{BASE}/{nombre}", timeout=60) as r:
                crudo = r.read().decode("utf-8")
        spec = json.loads(limpiar(crudo))
        destino = ROOT / "openapi" / nombre
        if destino.exists() and not args.allow_removals:
            faltan = operaciones(json.loads(destino.read_text(encoding="utf-8"))) - operaciones(spec)
            if faltan:
                print(f"{nombre}: la fuente no trae {sorted(faltan)}. No se cambió. (--allow-removals para aceptarlo)", file=sys.stderr)
                sys.exit(FUENTE_ATRASADA)
        destino.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generar_tipos() -> None:
    spec = json.loads((ROOT / "openapi" / ARCHIVOS["es"]).read_text(encoding="utf-8"))
    # El SDK pone Idempotency-Key solo: en los tipos deja de ser obligatoria.
    for ruta in spec["paths"].values():
        for metodo, op in ruta.items():
            if metodo in METODOS:
                for p in op.get("parameters", []):
                    if p.get("name") == "Idempotency-Key":
                        p["required"] = False
    with tempfile.TemporaryDirectory() as tmp:
        entrada = Path(tmp) / "spec.json"
        entrada.write_text(json.dumps(spec), encoding="utf-8")
        subprocess.run(
            ["npx", "--no-install", "openapi-typescript", str(entrada), "-o", str(ROOT / "typescript/src/types/openapi.ts")],
            cwd=ROOT / "typescript",
            check=True,
        )
        componentes = entrada
        subprocess.run(
            [
                "uvx", "--from", "datamodel-code-generator==0.28.5", "datamodel-codegen",
                "--input", str(componentes), "--input-file-type", "openapi",
                "--output", str(ROOT / "python/vigialegal/_types.py"),
                "--output-model-type", "typing.TypedDict", "--target-python-version", "3.10",
                "--use-standard-collections", "--use-union-operator", "--enum-field-as-literal", "all",
                "--disable-timestamp",
            ],
            check=True,
        )


def generar_bruno() -> None:
    spec = json.loads((ROOT / "openapi" / ARCHIVOS["es"]).read_text(encoding="utf-8"))
    destino = ROOT / "bruno"
    for viejo in destino.rglob("*.bru"):
        viejo.unlink()
    (destino / "environments").mkdir(parents=True, exist_ok=True)
    (destino / "bruno.json").write_text(
        json.dumps({"version": "1", "name": "Vigía Legal", "type": "collection"}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (destino / "environments/sandbox.bru").write_text(
        "vars {\n  baseUrl: https://su-instancia.example.com\n  rfc: AAA010101AAA\n  documentoId: doc_ejemplo\n"
        "  loteId: lote_ejemplo\n  numeroContrato: CT-0042\n}\nvars:secret [\n  apiKey\n]\n",
        encoding="utf-8",
    )
    (destino / "collection.bru").write_text("auth {\n  mode: bearer\n}\n\nauth:bearer {\n  token: {{apiKey}}\n}\n", encoding="utf-8")
    secuencia = 0
    for ruta, ops in spec["paths"].items():
        for metodo, op in ops.items():
            if metodo not in METODOS:
                continue
            secuencia += 1
            url = ruta.replace("{rfc}", "{{rfc}}").replace("{numero}", "{{numeroContrato}}")
            url = url.replace("{id}", "{{loteId}}" if "/lotes/" in ruta else "{{documentoId}}")
            contenido = op.get("requestBody", {}).get("content", {})
            cuerpo = contenido.get("application/json")
            ejemplo = None
            if cuerpo:
                ejemplo = cuerpo.get("example")
                if ejemplo is None and cuerpo.get("examples"):
                    ejemplo = next(iter(cuerpo["examples"].values())).get("value")
            texto = f"meta {{\n  name: {op['operationId']}\n  type: http\n  seq: {secuencia}\n}}\n\n"
            modo = "json" if cuerpo else "none"
            texto += f"{metodo} {{\n  url: {{{{baseUrl}}}}{url}\n  body: {modo}\n  auth: inherit\n}}\n"
            if any(p.get("name") == "Idempotency-Key" for p in op.get("parameters", [])):
                texto += "\nheaders {\n  Idempotency-Key: {{$guid}}\n}\n"
            if cuerpo:
                lineas = json.dumps(ejemplo if ejemplo is not None else {}, ensure_ascii=False, indent=2).splitlines()
                texto += "\nbody:json {\n" + "".join(f"  {linea}\n" for linea in lineas) + "}\n"
            (destino / f"{op['operationId']}.bru").write_text(texto, encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--es")
    p.add_argument("--en")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--allow-removals", action="store_true")
    args = p.parse_args()
    if not args.offline:
        actualizar_specs(args)
    generar_tipos()
    generar_bruno()


if __name__ == "__main__":
    main()
