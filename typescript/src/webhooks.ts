import { createHmac, timingSafeEqual } from "node:crypto";
import type { components } from "./types/openapi.js";

export type EventoWebhook = components["schemas"]["EventoWebhook"];

/** Encabezados de cada entrega. En Node llegan en minúsculas. */
export const ENCABEZADOS_DE_WEBHOOK = {
  firma: "x-vigia-signature",
  evento: "x-vigia-event-type",
  entrega: "x-vigia-delivery-id",
} as const;

/**
 * `X-Vigia-Signature` = `sha256=` + HMAC-SHA256 en hexadecimal del cuerpo CRUDO, con el secreto del
 * endpoint tal cual (como texto). Verifique antes de interpretar el JSON.
 */
export function verificarFirma(cuerpoCrudo: string | Uint8Array, firma: string | null | undefined, secreto: string): boolean {
  if (!firma || !secreto) return false;
  const esperada = Buffer.from(`sha256=${createHmac("sha256", secreto).update(cuerpoCrudo).digest("hex")}`);
  const recibida = Buffer.from(firma);
  return recibida.length === esperada.length && timingSafeEqual(recibida, esperada);
}

/** Verifica y devuelve el evento, o `null` si la firma no coincide. Descarte duplicados por `event_id`. */
export function leerEvento(cuerpoCrudo: string | Uint8Array, firma: string | null | undefined, secreto: string): EventoWebhook | null {
  if (!verificarFirma(cuerpoCrudo, firma, secreto)) return null;
  const texto = typeof cuerpoCrudo === "string" ? cuerpoCrudo : new TextDecoder().decode(cuerpoCrudo);
  return JSON.parse(texto) as EventoWebhook;
}
