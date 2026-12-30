# Cambios

## Sin publicar

- Referencia y tipos al día con la app: `codigo_externo` en cada documento y `codigos_externos` en lo exigido y en `/document-types` (el código de su empresa), y los motivos `periodo_no_leido` y `tipo_no_coincide`. Con un perfil que exige por código, un tipo con varios códigos se sube con el código de su empresa (con el de Vigía Legal da 400 en `tipo`) y `codigos_externos` trae una fila por código.
- Webhooks: firma nueva `X-Vigia-Signature-256` (`t=<unix>,v1=<hex>`) con tolerancia de 300 s configurable. **Llega con la próxima versión de la app.** `X-Vigia-Signature` se sigue enviando y queda como «anterior».
- **Cambia el comportamiento de los helpers:** la firma anterior solo se acepta con `permitirFirmaAnterior` / `allow_legacy_signature`, y el encabezado de firma por omisión es el nuevo.
- Flujo diario que actualiza la referencia OpenAPI y los tipos por PR.
- Datos de ejemplo: solo RFC genéricos del SAT y correos `@ejemplo.mx`.

## 0.1.0 — 2026-12-22

- Referencia OpenAPI pública (es, en).
- SDK de TypeScript y cliente de Python.
- Ejemplos, colección Bruno y guía para agentes.
- Lotes ZIP (`/documents/lotes`, `/analisis`, consulta y `/confirmacion`): **disponible en sandbox; en producción próximamente**.
