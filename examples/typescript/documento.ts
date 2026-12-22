import { readFile } from "node:fs/promises";
import { crearCliente } from "./cliente.js";

const vigia = crearCliente();

const documento = await vigia.subirDocumento("AAA010101AAA", {
  archivo: await readFile("opinion.pdf"),
  nombreArchivo: "opinion.pdf",
  contentType: "application/pdf",
  tipo: "OPINION_SAT",
  periodo: "2026-10",
});
// Responde antes del veredicto: sígalo con documento(id), el sondeo o los webhooks.
console.log(documento.id, documento.estado);
