# Vigía Legal SDK

Kit para conectar su plataforma con la API de Vigía Legal (cumplimiento REPSE): referencia OpenAPI, clientes de TypeScript y Python, ejemplos, colección Bruno y una guía para agentes de código.

[English](#english)

> **Lotes ZIP** (`/api/v1/providers/{rfc}/documents/lotes` y sus pasos): **disponible en sandbox; en producción próximamente.** Aplica a la referencia, los SDK y los ejemplos.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `openapi/` | Referencia pública, en español (`openapi.es.json`) e inglés (`openapi.json`) |
| `typescript/` | SDK tipado (`openapi-typescript` + `openapi-fetch`) |
| `python/` | Cliente con `httpx` y `TypedDict` |
| `examples/` | Alta, subida, lote ZIP, sondeo y receptor de webhooks (Express y FastAPI) |
| `bruno/` | Colección [Bruno](https://www.usebruno.com); ambiente `sandbox` |
| `AGENTS.md`, `.claude/skills/` | Guía para Claude Code, Cursor, Codex y otros agentes; incluye el MCP |

## Antes de empezar

1. La URL de su instalación (sandbox o producción).
2. Una llave de API (`vgl_test_…` para pruebas), emitida por un administrador en Configuración → Llaves de API, con los alcances que vaya a usar. Guárdela en su gestor de secretos.

Los paquetes no están publicados en npm ni en PyPI.

## TypeScript (Node 20 o superior)

```bash
git clone https://github.com/Vigia-Legal/vigialegal-sdk
cd vigialegal-sdk/typescript && npm ci
# en su proyecto:
npm install /ruta/a/vigialegal-sdk/typescript
```

```ts
import { VigiaClient } from "@vigialegal/sdk";

const vigia = new VigiaClient({ baseUrl: process.env.VIGIA_BASE_URL!, apiKey: process.env.VIGIA_API_KEY! });
console.log(await vigia.llave());
console.log(await vigia.estatus("AAA010101AAA"));
```

## Python (3.10 o superior)

```bash
pip install "git+https://github.com/Vigia-Legal/vigialegal-sdk#subdirectory=python"
```

```python
import os
from vigialegal import VigiaClient

with VigiaClient(os.environ["VIGIA_BASE_URL"], os.environ["VIGIA_API_KEY"]) as vigia:
    print(vigia.llave())
    print(vigia.estatus("AAA010101AAA"))
```

## Lo que hacen los clientes por usted

- `Authorization: Bearer` e `Idempotency-Key` en las escrituras.
- Reintento ante 429 (y 503 con `Retry-After`), sin esperar más de 120 s.
- Errores con `code`, `param` y `request_id`.
- Subida en dos pasos para archivos de más de 4 MB, sin mandar su llave al almacenamiento.
- Lote ZIP de punta a punta y paginación por cursor.
- Verificación de la firma `X-Vigia-Signature` de los webhooks.

## Actualizar desde la referencia publicada

```bash
(cd typescript && npm ci) && python3 scripts/regenerate.py   # requiere uv
```

El script se detiene si la referencia publicada trae menos rutas que la del repositorio.

## Alcance

Es la parte pública de la API. No hay OAuth *client credentials*, llaves sin vencimiento, sincronización bidireccional ni consulta directa al IMSS o al SIROC. Vigía Legal ayuda a controlar el riesgo de cumplimiento; las decisiones siguen siendo de su empresa.

## English

Developer kit for the Vigía Legal API (REPSE vendor compliance, Mexico): OpenAPI reference, typed TypeScript and Python clients, examples, a Bruno collection and agent instructions (`AGENTS.md`, in Spanish). You need your instance URL and an API key (`vgl_test_…` for sandbox), sent as `Authorization: Bearer`. Webhooks are signed with `X-Vigia-Signature: sha256=<hex HMAC of the raw body>`. **ZIP batch upload: available in sandbox; coming soon to production.** Packages are not published to npm or PyPI. MIT license.
