import { createHmac } from "node:crypto";
import { describe, expect, it } from "vitest";
import { leerEvento, TOPE_SUBIDA_DIRECTA, verificarFirma, VigiaClient, VigiaError, VigiaTimeoutError } from "../src/index.js";

type Guion = (request: Request, n: number) => Response | Promise<Response>;

function cliente(guion: Guion, extra: { maxRetryAfterSeconds?: number } = {}) {
  const pedidos: Request[] = [];
  const esperas: number[] = [];
  const vigia = new VigiaClient({
    baseUrl: "https://sandbox.example.com/",
    apiKey: "vgl_test_ficticia",
    fetch: async (r) => {
      pedidos.push(r.clone());
      return guion(r, pedidos.length);
    },
    sleep: async (ms) => void esperas.push(ms),
    ...extra,
  });
  return { vigia, pedidos, esperas };
}

const json = (cuerpo: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(cuerpo), { status, headers: { "content-type": "application/json", ...headers } });

const PROVEEDOR = { rfc: "AAA010101AAA", razon_social: "Ejemplo, S.A.", contacto_nombre: "Ana", contacto_correo: "ana@example.com" };

describe("cliente", () => {
  it("manda la llave como Bearer y una Idempotency-Key en el alta", async () => {
    const { vigia, pedidos } = cliente(() => json({ rfc: "AAA010101AAA" }, 201));
    await vigia.altaDeProveedor(PROVEEDOR);
    expect(pedidos[0]!.url).toBe("https://sandbox.example.com/api/v1/providers");
    expect(pedidos[0]!.headers.get("authorization")).toBe("Bearer vgl_test_ficticia");
    expect(pedidos[0]!.headers.get("idempotency-key")).toBeTruthy();
  });

  it("reintenta un 429 respetando Retry-After, con la misma clave y el mismo cuerpo", async () => {
    const { vigia, pedidos, esperas } = cliente((_r, n) =>
      n === 1 ? json({ error: "rate_limited" }, 429, { "retry-after": "7" }) : json({ rfc: "AAA010101AAA" }, 201),
    );
    await vigia.altaDeProveedor(PROVEEDOR);
    expect(esperas).toEqual([7000]);
    expect(pedidos[1]!.headers.get("idempotency-key")).toBe(pedidos[0]!.headers.get("idempotency-key"));
    expect(await pedidos[1]!.json()).toEqual(PROVEEDOR);
  });

  it("no espera un Retry-After mayor al máximo", async () => {
    const { vigia, pedidos } = cliente(() => json({ error: "tope_de_escrituras", code: "tope_de_escrituras" }, 429, { "retry-after": "86400" }));
    await expect(vigia.altaDeProveedor(PROVEEDOR)).rejects.toMatchObject({ status: 429, code: "tope_de_escrituras" });
    expect(pedidos).toHaveLength(1);
  });

  it("lee las dos formas de error", async () => {
    const anidado = cliente(() => json({ error: { code: "proveedor_existe", message: "Ya existe", param: "rfc" }, request_id: "req_1" }, 409));
    await expect(anidado.vigia.altaDeProveedor(PROVEEDOR)).rejects.toMatchObject({ code: "proveedor_existe", param: "rfc", requestId: "req_1" });
    const plano = cliente(() => json({ error: "unauthorized" }, 401));
    await expect(plano.vigia.llave()).rejects.toBeInstanceOf(VigiaError);
  });

  it("recorre las páginas con el cursor", async () => {
    const { vigia, pedidos } = cliente((_r, n) =>
      json({ proveedores: [{ rfc: `P${n}` }], hay_mas: n === 1, siguiente_cursor: n === 1 ? "c2" : null }),
    );
    const rfcs: string[] = [];
    for await (const p of vigia.proveedores({ limite: 1 })) rfcs.push(p.rfc);
    expect(rfcs).toEqual(["P1", "P2"]);
    expect(new URL(pedidos[1]!.url).searchParams.get("cursor")).toBe("c2");
  });
});

describe("subida de documentos", () => {
  const base = { nombreArchivo: "opinion.pdf", contentType: "application/pdf", tipo: "OPINION_SAT", periodo: "2026-10" };

  it("hasta 4 MB: una llamada multipart", async () => {
    const { vigia, pedidos } = cliente(() => json({ id: "doc_1" }, 202));
    await vigia.subirDocumento("AAA010101AAA", { ...base, archivo: new Uint8Array(10) });
    expect(pedidos).toHaveLength(1);
    const form = await pedidos[0]!.formData();
    expect(form.get("tipo")).toBe("OPINION_SAT");
    expect((form.get("archivo") as File).name).toBe("opinion.pdf");
  });

  it.each(["PUT", "POST"] as const)("más grande: dos pasos con %s, sin mandar la llave al almacenamiento", async (metodo) => {
    const { vigia, pedidos } = cliente((r) => {
      if (r.url.endsWith("/subidas")) {
        const subida =
          metodo === "PUT"
            ? { metodo, url: "https://store.example.com/x", encabezados: { "x-content-type": "application/pdf" } }
            : { metodo, url: "https://store.example.com/", campos: { key: "k" }, campo_del_archivo: "file", archivo_url: "https://store.example.com/k" };
        return json({ subida }, 201);
      }
      if (r.url.startsWith("https://store.")) return metodo === "PUT" ? json({ url: "https://store.example.com/k" }) : new Response(null, { status: 204 });
      return json({ id: "doc_1" }, 202);
    });
    await vigia.subirDocumento("AAA010101AAA", { ...base, archivo: new Uint8Array(TOPE_SUBIDA_DIRECTA + 1) });
    expect(pedidos).toHaveLength(3);
    expect(pedidos[1]!.headers.get("authorization")).toBeNull();
    expect(await pedidos[2]!.json()).toMatchObject({ archivo_url: "https://store.example.com/k", tipo: "OPINION_SAT" });
  });
});

describe("lote ZIP", () => {
  const RUTA = "/api/v1/providers/AAA010101AAA/documents/lotes";
  const carga = { zip: new Uint8Array(20), nombreArchivo: "e.zip", confirmarAutomaticamente: true, idempotencyKey: "exp-1" };

  it("abre, sube, analiza y sondea hasta confirmado", async () => {
    const estados = ["analizando", "confirmando", "confirmado"];
    const { vigia, pedidos } = cliente((r) => {
      const ruta = new URL(r.url).pathname;
      if (ruta === RUTA) return json({ lote: { id: "l1", estado: "esperando_archivo" }, subida: { metodo: "PUT", url: "https://store.example.com/z" } }, 201);
      if (ruta === "/z") return json({ url: "https://store.example.com/z" });
      if (ruta.endsWith("/analisis")) return json({ id: "l1", estado: "analizando" }, 202);
      return json({ id: "l1", estado: estados.shift(), archivos: [] });
    });
    const lote = await vigia.cargarLote("AAA010101AAA", carga);
    expect(lote.estado).toBe("confirmado");
    expect(pedidos[0]!.headers.get("idempotency-key")).toBe("exp-1:crear");
    expect(pedidos[2]!.headers.get("idempotency-key")).toBe("exp-1:analisis");
  });

  it("si el lote ya no espera archivo, solo sondea; y vence el plazo", async () => {
    const { vigia, pedidos } = cliente((r) =>
      r.method === "POST" ? json({ lote: { id: "l1" }, subida: null }, 201) : json({ id: "l1", estado: "analizando" }),
    );
    await expect(vigia.cargarLote("AAA010101AAA", { ...carga, intervaloMs: 10, plazoMs: 30 })).rejects.toBeInstanceOf(VigiaTimeoutError);
    expect(pedidos).toHaveLength(4);
  });
});

describe("webhooks", () => {
  const cuerpo = JSON.stringify({ event_id: "evt_1", event_type: "document.expired" });
  const firma = `sha256=${createHmac("sha256", "secreto").update(cuerpo).digest("hex")}`;

  it("acepta la firma correcta y rechaza cuerpo o secreto distintos", () => {
    expect(leerEvento(cuerpo, firma, "secreto")?.event_id).toBe("evt_1");
    expect(verificarFirma(`${cuerpo} `, firma, "secreto")).toBe(false);
    expect(verificarFirma(cuerpo, firma, "otro")).toBe(false);
    expect(verificarFirma(cuerpo, null, "secreto")).toBe(false);
  });
});
