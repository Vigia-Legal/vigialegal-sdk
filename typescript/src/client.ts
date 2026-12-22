import createClient, { type Client } from "openapi-fetch";
import { errorDeRespuesta, VigiaTimeoutError } from "./errors.js";
import { conReintentos, sleep, type FetchLike } from "./retry.js";
import type { components, operations, paths } from "./types/openapi.js";
import { subirBytes, type PeticionDeSubida } from "./upload.js";

type S = components["schemas"];
type Json<T> = T extends { content: { "application/json": infer C } } ? C : never;

export type Lote = Json<operations["consultarLoteDeDocumentos"]["responses"][200]>;
export type Correccion = NonNullable<
  Json<NonNullable<operations["confirmarLoteDeDocumentos"]["requestBody"]>>["archivos"]
>[number];
export type FiltroDeProveedores = NonNullable<operations["listarProveedores"]["parameters"]["query"]>;
export type FiltroDeDocumentos = NonNullable<operations["documentosDeProveedor"]["parameters"]["query"]>;

/** El tope de la subida en una sola llamada; arriba de esto se usan dos pasos. */
export const TOPE_SUBIDA_DIRECTA = 4_194_304;

export interface VigiaOptions {
  /** URL de SU instalación (sandbox o producción), sin `/api/v1`. */
  baseUrl: string;
  /** Llave `vgl_test_…` o `vgl_live_…`. Léala de un gestor de secretos. */
  apiKey: string;
  fetch?: FetchLike;
  maxRetries?: number;
  maxRetryAfterSeconds?: number;
  sleep?: (ms: number) => Promise<void>;
}

export interface Escritura {
  /**
   * Si no la manda, se genera una por llamada (y se repite en sus reintentos). Para reintentar
   * desde otro proceso, pase la suya, derivada de su propio dato (p. ej. `alta:AAA010101AAA`).
   */
  idempotencyKey?: string;
}

export interface Documento extends Escritura {
  archivo: Uint8Array;
  nombreArchivo: string;
  contentType: string;
  tipo?: string;
  periodo?: string;
  parte?: number;
  empleado?: string;
  contrato?: string;
  reemplazar?: boolean;
}

export interface Sondeo {
  intervaloMs?: number;
  /** Plazo total del sondeo. Por omisión, 10 minutos. */
  plazoMs?: number;
}

export interface CargaDeLote extends Escritura, Sondeo {
  zip: Uint8Array;
  nombreArchivo: string;
  confirmarAutomaticamente?: boolean;
  claveExterna?: string;
}

interface Resultado<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

function valor<T>(r: Resultado<T>): T {
  if (r.response.ok && r.data !== undefined) return r.data;
  throw errorDeRespuesta(r.response, r.error ?? r.data);
}

const clave = (k?: string) => ({ "Idempotency-Key": k ?? crypto.randomUUID() });

export class VigiaClient {
  /** El cliente `openapi-fetch` tipado, para cualquier ruta sin atajo. No lanza: devuelve `{ data, error }`. */
  readonly api: Client<paths>;
  private readonly fetchConReintentos: FetchLike;
  private readonly fetchBase: FetchLike;
  private readonly dormir: (ms: number) => Promise<void>;

  constructor(opciones: VigiaOptions) {
    if (!opciones.apiKey) throw new Error("Falta la llave de API.");
    this.dormir = opciones.sleep ?? sleep;
    this.fetchBase = opciones.fetch ?? ((r) => fetch(r));
    this.fetchConReintentos = conReintentos(this.fetchBase, {
      maxRetries: opciones.maxRetries ?? 3,
      maxRetryAfterSeconds: opciones.maxRetryAfterSeconds ?? 120,
      sleep: this.dormir,
    });
    this.api = createClient<paths>({
      baseUrl: opciones.baseUrl.replace(/\/+$/, ""),
      headers: { Authorization: `Bearer ${opciones.apiKey}` },
      fetch: this.fetchConReintentos,
    });
    this.api.use({
      onRequest: ({ request }) => {
        // Toda escritura sale con Idempotency-Key, también las hechas con `api` a mano.
        if ((request.method === "POST" || request.method === "PUT") && !request.headers.has("Idempotency-Key")) {
          request.headers.set("Idempotency-Key", crypto.randomUUID());
        }
        return request;
      },
    });
  }

  async llave() {
    return valor(await this.api.GET("/api/v1/llave"));
  }

  async tiposDeDocumento() {
    return valor(await this.api.GET("/api/v1/document-types"));
  }

  /* ── Proveedores ─────────────────────────────────────────────── */

  async altaDeProveedor(proveedor: S["AltaDeProveedor"], opciones: Escritura = {}) {
    return valor(
      await this.api.POST("/api/v1/providers", { params: { header: clave(opciones.idempotencyKey) }, body: proveedor }),
    );
  }

  /** Hasta 500 por llamada. Revise `resultados`: el 200 no significa que todas las filas entraron. */
  async loteDeProveedores(proveedores: S["AltaDeProveedor"][], opciones: Escritura = {}) {
    return valor(
      await this.api.POST("/api/v1/providers/lotes", {
        params: { header: clave(opciones.idempotencyKey) },
        body: { proveedores },
      }),
    );
  }

  async estatus(rfc: string) {
    return valor(await this.api.GET("/api/v1/providers/{rfc}/status", { params: { path: { rfc } } }));
  }

  async listarProveedores(filtro: FiltroDeProveedores = {}) {
    return valor(await this.api.GET("/api/v1/providers", { params: { query: filtro } }));
  }

  /** Recorre todas las páginas. Para sondear, pase `actualizado_desde` con 5 min de solape. */
  async *proveedores(filtro: FiltroDeProveedores = {}): AsyncGenerator<S["ProveedorListado"]> {
    let cursor = filtro.cursor;
    do {
      const pagina = await this.listarProveedores({ ...filtro, ...(cursor ? { cursor } : {}) });
      yield* pagina.proveedores;
      cursor = pagina.hay_mas ? (pagina.siguiente_cursor ?? undefined) : undefined;
    } while (cursor);
  }

  async guardarContrato(rfc: string, numero: string, contrato: S["ContratoDeApi"], opciones: Escritura = {}) {
    return valor(
      await this.api.PUT("/api/v1/providers/{rfc}/contratos/{numero}", {
        params: { path: { rfc, numero }, header: clave(opciones.idempotencyKey) },
        body: contrato,
      }),
    );
  }

  /* ── Documentos ──────────────────────────────────────────────── */

  async listarDocumentos(rfc: string, filtro: FiltroDeDocumentos = {}) {
    return valor(
      await this.api.GET("/api/v1/providers/{rfc}/documents", { params: { path: { rfc }, query: filtro } }),
    );
  }

  async *documentos(rfc: string, filtro: FiltroDeDocumentos = {}): AsyncGenerator<S["DocumentoRepse"]> {
    let cursor = filtro.cursor;
    do {
      const pagina = await this.listarDocumentos(rfc, { ...filtro, ...(cursor ? { cursor } : {}) });
      yield* pagina.documentos;
      cursor = pagina.hay_mas ? (pagina.siguiente_cursor ?? undefined) : undefined;
    } while (cursor);
  }

  async documento(id: string) {
    return valor(await this.api.GET("/api/v1/documents/{id}", { params: { path: { id } } }));
  }

  /** Hasta 4 MB va en una llamada; más grande (hasta 25 MB), en dos pasos. Responde antes del veredicto. */
  async subirDocumento(rfc: string, d: Documento): Promise<S["DocumentoRepse"]> {
    const header = clave(d.idempotencyKey);
    const campos = sinVacios({
      tipo: d.tipo,
      periodo: d.periodo,
      parte: d.parte,
      empleado: d.empleado,
      contrato: d.contrato,
    });

    if (d.archivo.byteLength <= TOPE_SUBIDA_DIRECTA) {
      const form = new FormData();
      form.append("archivo", new Blob([new Uint8Array(d.archivo)], { type: d.contentType }), d.nombreArchivo);
      for (const [k, v] of Object.entries(campos)) form.append(k, String(v));
      if (d.reemplazar !== undefined) form.append("reemplazar", String(d.reemplazar));
      return valor(
        await this.api.POST("/api/v1/providers/{rfc}/documents", {
          params: { path: { rfc }, header },
          body: form as never,
          bodySerializer: (b) => b as unknown as FormData,
        }),
      ) as S["DocumentoRepse"];
    }

    const autorizacion = valor(
      await this.api.POST("/api/v1/providers/{rfc}/documents/subidas", {
        params: { path: { rfc } },
        body: {
          ...campos,
          nombre_archivo: d.nombreArchivo,
          tamano_bytes: d.archivo.byteLength,
          content_type: d.contentType as "application/pdf",
        },
      }),
    ) as { subida: PeticionDeSubida };
    const archivoUrl = await subirBytes(autorizacion.subida, d.archivo, d.nombreArchivo, d.contentType, this.fetchBase);
    if (!archivoUrl) throw new Error("La subida no devolvió archivo_url.");
    return valor(
      await this.api.POST("/api/v1/providers/{rfc}/documents", {
        params: { path: { rfc }, header },
        body: {
          ...campos,
          archivo_url: archivoUrl,
          nombre_archivo: d.nombreArchivo,
          ...(d.reemplazar === undefined ? {} : { reemplazar: d.reemplazar }),
        },
      }),
    ) as S["DocumentoRepse"];
  }

  /* ── Lotes ZIP (sandbox; en producción próximamente) ─────────── */

  async consultarLote(rfc: string, id: string): Promise<Lote> {
    return valor(
      await this.api.GET("/api/v1/providers/{rfc}/documents/lotes/{id}", { params: { path: { rfc, id } } }),
    ) as Lote;
  }

  /**
   * Abre el lote, sube el ZIP, pide el análisis y sondea hasta `propuesto`, `confirmado` o `error`.
   * Con la misma `idempotencyKey` retoma el mismo lote.
   */
  async cargarLote(rfc: string, carga: CargaDeLote): Promise<Lote> {
    const base = carga.idempotencyKey ?? crypto.randomUUID();
    const creado = valor(
      await this.api.POST("/api/v1/providers/{rfc}/documents/lotes", {
        params: { path: { rfc }, header: clave(`${base}:crear`) },
        body: {
          nombre_archivo: carga.nombreArchivo,
          tamano_bytes: carga.zip.byteLength,
          content_type: "application/zip",
          confirmar_automaticamente: carga.confirmarAutomaticamente ?? false,
          ...(carga.claveExterna ? { clave_externa: carga.claveExterna } : {}),
        },
      }),
    ) as unknown as { lote: Lote & { id: string }; subida: PeticionDeSubida | null };
    const id = creado.lote.id;
    // `subida` nula: el lote ya pasó de la espera del archivo; solo queda sondear.
    if (creado.subida) {
      await subirBytes(creado.subida, carga.zip, carga.nombreArchivo, "application/zip", this.fetchBase);
      valor(
        await this.api.POST("/api/v1/providers/{rfc}/documents/lotes/{id}/analisis", {
          params: { path: { rfc, id }, header: clave(`${base}:analisis`) },
        }),
      );
    }
    return this.esperarLote(rfc, id, carga);
  }

  /** Confirma un lote `propuesto`, con correcciones u omisiones opcionales, y espera el resultado. */
  async confirmarLote(
    rfc: string,
    id: string,
    opciones: { archivos?: Correccion[] } & Escritura & Sondeo = {},
  ): Promise<Lote> {
    valor(
      await this.api.POST("/api/v1/providers/{rfc}/documents/lotes/{id}/confirmacion", {
        params: { path: { rfc, id }, header: clave(opciones.idempotencyKey) },
        ...(opciones.archivos ? { body: { archivos: opciones.archivos } } : {}),
      }),
    );
    return this.esperarLote(rfc, id, opciones);
  }

  async esperarLote(rfc: string, id: string, sondeo: Sondeo = {}): Promise<Lote> {
    const intervalo = sondeo.intervaloMs ?? 5_000;
    const intentos = Math.max(1, Math.ceil((sondeo.plazoMs ?? 600_000) / intervalo));
    for (let i = 0; i < intentos; i++) {
      const lote = await this.consultarLote(rfc, id);
      if (lote.estado === "propuesto" || lote.estado === "confirmado" || lote.estado === "error") return lote;
      await this.dormir(intervalo);
    }
    throw new VigiaTimeoutError(id);
  }

  /* ── Gate de pago ────────────────────────────────────────────── */

  async decidirFactura(peticion: S["PeticionDecisionFactura"]) {
    return valor(await this.api.POST("/api/v1/decisions/invoice", { body: peticion }));
  }

  async decidirOrden(peticion: S["PeticionDecisionOrden"]) {
    return valor(await this.api.POST("/api/v1/decisions/po", { body: peticion }));
  }
}

function sinVacios<T extends Record<string, unknown>>(o: T): { [K in keyof T]?: Exclude<T[K], undefined> } {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined)) as {
    [K in keyof T]?: Exclude<T[K], undefined>;
  };
}
