---
name: integrar-vigia
description: Integrar una plataforma con la API de Vigía Legal (cumplimiento REPSE): alta de proveedores, carga de documentos y lotes ZIP, sondeo, webhooks y gate de pago. Úsela cuando haya que escribir o revisar código que llame a /api/v1 de Vigía Legal o que reciba sus webhooks.
---

# Integrar Vigía Legal

Lea `AGENTS.md` (raíz): entornos, alcances, errores, idempotencia, límites y lo que no existe.

## Pasos
1. Pregunte o detecte: lenguaje, qué datos manda su sistema (proveedores, contratos, documentos, facturas), qué necesita recibir y la URL de su sandbox.
2. Confirme que hay una llave `vgl_test_` en una variable de entorno (sin imprimirla) y llame `GET /api/v1/llave`.
3. Verifique cada ruta y campo contra `openapi/openapi.es.json`.
4. Use el SDK (`typescript/` o `python/`); en otro lenguaje, replique su comportamiento: `Idempotency-Key` por operación, reintento con `retry-after`, errores por `code`.
5. Orden: proveedores → contratos → documentos → webhooks + sondeo de respaldo → gate de pago.
6. Pruebe contra el sandbox con datos ficticios y muestre la salida. No apunte a `vgl_live_` sin que la persona lo pida.

## Antes de dar por terminado
- [ ] La llave no está en el código ni en logs.
- [ ] Claves de idempotencia derivadas del dato de origen.
- [ ] El webhook se verifica con `X-Vigia-Signature-256` sobre el cuerpo crudo (tolerancia 300 s) y se descartan `X-Vigia-Delivery-Id` / `event_id` repetidos.
- [ ] `needs_review` no se trata como error ni como válido.
- [ ] Una falla del gate de pago no aprueba el pago.
- [ ] Los lotes ZIP se marcan como disponibles en sandbox; en producción próximamente.
