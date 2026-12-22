/** El paso 2 de la subida en dos pasos: los bytes van directo al almacenamiento, sin su llave de API. */
export interface PeticionDeSubida {
  metodo: "PUT" | "POST";
  url: string;
  encabezados?: Record<string, string>;
  campos?: Record<string, string>;
  campo_del_archivo?: string;
  archivo_url?: string;
  vence_en?: string;
}

/** Devuelve la `archivo_url` para el paso 3 (vacía en los lotes, que no la usan). */
export async function subirBytes(
  subida: PeticionDeSubida,
  bytes: Uint8Array,
  nombre: string,
  contentType: string,
  fetchBase: (request: Request) => Promise<Response>,
): Promise<string | undefined> {
  const blob = new Blob([new Uint8Array(bytes)], { type: contentType });
  let request: Request;
  if (subida.metodo === "POST") {
    const form = new FormData();
    for (const [k, v] of Object.entries(subida.campos ?? {})) form.append(k, v);
    // El archivo va al final: S3 ignora los campos que vengan después.
    form.append(subida.campo_del_archivo ?? "file", blob, nombre);
    request = new Request(subida.url, { method: "POST", body: form });
  } else {
    request = new Request(subida.url, { method: "PUT", headers: subida.encabezados ?? {}, body: blob });
  }
  const response = await fetchBase(request);
  if (!response.ok) throw new Error(`El almacenamiento rechazó el archivo (HTTP ${response.status}).`);
  if (subida.metodo === "POST") return subida.archivo_url;
  const cuerpo = (await response.json()) as { url?: string };
  return cuerpo.url;
}
