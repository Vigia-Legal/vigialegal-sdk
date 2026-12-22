# Ejemplos

Todos leen `VIGIA_BASE_URL` (su instalación), `VIGIA_API_KEY` (use una `vgl_test_` de sandbox) y, el receptor, `VIGIA_WEBHOOK_SECRET`. Los datos son ficticios.

| Qué hace | TypeScript (`typescript/`) | Python (`python/`) |
|---|---|---|
| Alta de un proveedor y de un lote de proveedores | `alta.ts` | `alta.py` |
| Subida de un documento | `documento.ts` | `documento.py` |
| Lote ZIP con `confirmar_automaticamente` (sandbox; en producción próximamente) | `lote-zip.ts` | `lote_zip.py` |
| Sondeo con `actualizado_desde` | `sondeo.ts` | `sondeo.py` |
| Receptor de webhooks | `webhooks-express.ts` | `webhooks_fastapi.py` |

TypeScript: `cd typescript && npm ci` en `../typescript` primero, luego aquí `npm install && npx tsx alta.ts`.
Python: `pip install -e ../../python` (y `fastapi uvicorn` para el receptor).
