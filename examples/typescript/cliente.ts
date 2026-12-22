import { VigiaClient } from "@vigialegal/sdk";

export function requerida(nombre: string): string {
  const valor = process.env[nombre];
  if (!valor) throw new Error(`Falta la variable ${nombre}`);
  return valor;
}

export const crearCliente = () =>
  new VigiaClient({ baseUrl: requerida("VIGIA_BASE_URL"), apiKey: requerida("VIGIA_API_KEY") });
