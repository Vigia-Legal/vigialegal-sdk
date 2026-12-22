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
- Verificación de la firma `X-Vigia-Signature-256` de los webhooks, con tolerancia de tiempo.

## Webhooks

> **La firma `X-Vigia-Signature-256` llega con la próxima versión de la app.** Hasta que su instalación la mande, habilite la firma anterior (`permitirFirmaAnterior` / `allow_legacy_signature`; en los ejemplos, `VIGIA_ACEPTAR_FIRMA_ANTERIOR=1`).

| Encabezado | Contenido |
|---|---|
| `X-Vigia-Signature-256` | `t=<unix segundos>,v1=<hex>`, con v1 = HMAC-SHA256(secreto, `"<t>.<cuerpo crudo>"`). `t` es nuevo en cada intento, también en los reintentos |
| `X-Vigia-Signature` | Anterior: `sha256=<hex>` del cuerpo crudo, sin marca de tiempo. Se sigue enviando |

Al recibir: verifique sobre el cuerpo crudo, compare en tiempo constante, rechace si |ahora − t| > 300 s y deduplique por `X-Vigia-Delivery-Id` (y por `event_id`, que va dentro del cuerpo firmado). Los helpers hacen la verificación y la tolerancia (configurable); la deduplicación es suya.

```ts
const evento = leerEvento(cuerpoCrudo, req.header(ENCABEZADOS_DE_WEBHOOK.firma), secreto);
```

```python
evento = leer_evento(cuerpo_crudo, request.headers.get("x-vigia-signature-256"), secreto)
```

## Actualizar desde la referencia publicada

```bash
(cd typescript && npm ci) && python3 scripts/regenerate.py   # requiere uv
```

El script se detiene si la referencia publicada trae menos rutas que la del repositorio.

Además, el flujo `.github/workflows/openapi.yml` lo hace a diario (y a mano desde Actions → «Actualizar OpenAPI»): baja la referencia publicada, regenera, corre los tests y, si algo cambió, abre un PR (si la referencia publicada trae menos operaciones que la del repositorio, no cambia nada y deja un aviso en la corrida) desde la rama `auto/openapi` con `GITHUB_TOKEN`, sin secretos externos. Requiere activar en Settings → Actions → General «Allow GitHub Actions to create and approve pull requests» (en la organización y en el repositorio). Los PR abiertos con `GITHUB_TOKEN` no disparan CI: los tests ya corrieron en ese flujo.

## Alcance

Es la parte pública de la API. No hay OAuth *client credentials*, llaves sin vencimiento, sincronización bidireccional ni consulta directa al IMSS o al SIROC. Vigía Legal ayuda a controlar el riesgo de cumplimiento; las decisiones siguen siendo de su empresa.

## English

Developer kit for the Vigía Legal API (REPSE vendor compliance, Mexico): OpenAPI reference, typed TypeScript and Python clients, examples, a Bruno collection and agent instructions (`AGENTS.md`, in Spanish). You need your instance URL and an API key (`vgl_test_…` for sandbox), sent as `Authorization: Bearer`. Webhooks: `X-Vigia-Signature-256: t=<unix>,v1=<hex HMAC of "t.rawBody">` (**ships with the next app release**); reject if older than 300 s and deduplicate by `X-Vigia-Delivery-Id`. The previous `X-Vigia-Signature: sha256=<hex>` is still sent and the helpers accept it only when you opt in. **ZIP batch upload: available in sandbox; coming soon to production.** Packages are not published to npm or PyPI. MIT license.
