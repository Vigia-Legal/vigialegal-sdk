/** Error de la API. `code` es estable: rutee por él, no por `message`. */
export class VigiaError extends Error {
  override readonly name = "VigiaError";
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly param: string | null,
    readonly requestId: string | null,
    readonly body: unknown,
  ) {
    super(message);
  }
}

/** El sondeo de un lote superó su plazo. El lote sigue vivo en Vigía Legal: consúltelo por su `id`. */
export class VigiaTimeoutError extends Error {
  override readonly name = "VigiaTimeoutError";
  constructor(readonly loteId: string) {
    super(`El lote ${loteId} no terminó dentro del plazo de sondeo.`);
  }
}

function esObjeto(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null;
}

const texto = (v: unknown): string | null => (typeof v === "string" ? v : null);

/** Entiende las dos formas de error: `{ error: { code, … } }` y `{ error: "texto", code, … }`. */
export function errorDeRespuesta(response: Response, body: unknown): VigiaError {
  const raiz = esObjeto(body) ? body : {};
  const anidado = esObjeto(raiz["error"]) ? raiz["error"] : raiz;
  const code = texto(anidado["code"]) ?? texto(raiz["error"]) ?? `http_${response.status}`;
  return new VigiaError(
    response.status,
    code,
    texto(anidado["message"]) ?? code,
    texto(anidado["param"]),
    texto(raiz["request_id"]) ?? response.headers.get("x-request-id"),
    body,
  );
}
