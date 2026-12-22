import { createHmac, timingSafeEqual } from "node:crypto";
import type { components } from "./types/openapi.js";

export type EventoWebhook = components["schemas"]["EventoWebhook"];

/** Encabezados de cada entrega. En Node llegan en minúsculas. */
export const ENCABEZADOS_DE_WEBHOOK = {
  firma: "x-vigia-signature-256",
  firmaAnterior: "x-vigia-signature",
  evento: "x-vigia-event-type",
  entrega: "x-vigia-delivery-id",
} as const;

export interface OpcionesDeFirma {
  /** Diferencia máxima, en segundos, entre `t` y su reloj. 300 por omisión. */
  toleranciaSegundos?: number;
  /** Acepta también `X-Vigia-Signature: sha256=<hex>`, que no lleva marca de tiempo. */
  permitirFirmaAnterior?: boolean;
  /** Reloj en segundos unix; para pruebas. */
  ahora?: number;
}

function iguales(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

/**
 * Verifica `X-Vigia-Signature-256: t=<unix>,v1=<hex>`, donde v1 = HMAC-SHA256(secreto, "<t>.<cuerpo crudo>").
 * El secreto se usa tal cual (como texto). Verifique antes de interpretar el JSON.
 * La firma anterior (`sha256=<hex>` del cuerpo) solo pasa con `permitirFirmaAnterior`.
 */
export function verificarFirma(
  cuerpoCrudo: string | Uint8Array,
  firma: string | null | undefined,
  secreto: string,
  opciones: OpcionesDeFirma = {},
): boolean {
  if (!firma || !secreto) return false;
  if (firma.startsWith("sha256=")) {
    if (!opciones.permitirFirmaAnterior) return false;
    return iguales(firma, `sha256=${createHmac("sha256", secreto).update(cuerpoCrudo).digest("hex")}`);
  }
  const partes = firma.split(",").map((p) => p.trim());
  const t = partes.find((p) => p.startsWith("t="))?.slice(2);
  const v1 = partes.find((p) => p.startsWith("v1="))?.slice(3);
  if (!t || !v1 || !/^\d+$/.test(t)) return false;
  const ahora = opciones.ahora ?? Math.floor(Date.now() / 1000);
  if (Math.abs(ahora - Number(t)) > (opciones.toleranciaSegundos ?? 300)) return false;
  return iguales(v1, createHmac("sha256", secreto).update(`${t}.`).update(cuerpoCrudo).digest("hex"));
}

/**
 * Verifica y devuelve el evento, o `null` si la firma no coincide o expiró.
 * Descarte duplicados por `X-Vigia-Delivery-Id` y por `event_id`.
 */
export function leerEvento(
  cuerpoCrudo: string | Uint8Array,
  firma: string | null | undefined,
  secreto: string,
  opciones: OpcionesDeFirma = {},
): EventoWebhook | null {
  if (!verificarFirma(cuerpoCrudo, firma, secreto, opciones)) return null;
  const texto = typeof cuerpoCrudo === "string" ? cuerpoCrudo : new TextDecoder().decode(cuerpoCrudo);
  return JSON.parse(texto) as EventoWebhook;
}
