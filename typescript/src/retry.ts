export type FetchLike = (request: Request) => Promise<Response>;

export interface RetryOptions {
  /** Reintentos por llamada. Por omisión, 3. */
  maxRetries: number;
  /** Si `Retry-After` pide esperar más que esto (p. ej. un tope diario), no se reintenta. Por omisión, 120 s. */
  maxRetryAfterSeconds: number;
  sleep: (ms: number) => Promise<void>;
}

export const sleep = (ms: number): Promise<void> => new Promise((r) => setTimeout(r, ms));

function segundosDeEspera(response: Response, intento: number): number {
  const cabecera = response.headers.get("retry-after");
  const segundos = cabecera === null ? Number.NaN : Number(cabecera);
  return Number.isFinite(segundos) && segundos >= 0 ? segundos : 2 ** intento;
}

async function esReintentable(response: Response): Promise<boolean> {
  if (response.status === 429) return true;
  if (response.status === 503) return response.headers.has("retry-after");
  if (response.status !== 409) return false;
  return (await response.clone().text()).includes('"idempotency_en_curso"');
}

/**
 * Reintenta 429, 503 con `Retry-After` y 409 `idempotency_en_curso`. Cada intento es un clon del
 * mismo pedido: conserva cuerpo y `Idempotency-Key`.
 */
export function conReintentos(fetchBase: FetchLike, opciones: RetryOptions): FetchLike {
  return async (request) => {
    for (let intento = 0; ; intento++) {
      const response = await fetchBase(request.clone());
      if (intento >= opciones.maxRetries || !(await esReintentable(response))) return response;
      const espera = segundosDeEspera(response, intento);
      if (espera > opciones.maxRetryAfterSeconds) return response;
      await opciones.sleep(espera * 1000);
    }
  };
}
