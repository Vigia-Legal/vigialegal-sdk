// Lotes ZIP: disponible en sandbox; en producción próximamente.
import { readFile } from "node:fs/promises";
import { crearCliente } from "./cliente.js";

const vigia = crearCliente();

const lote = await vigia.cargarLote("AAA010101AAA", {
  zip: await readFile("expediente.zip"),
  nombreArchivo: "expediente.zip",
  confirmarAutomaticamente: true,
  claveExterna: "EXP-000123",
  idempotencyKey: "lote:EXP-000123",
});

console.log(lote.estado, lote.error);
for (const a of lote.archivos ?? []) console.log(a.indice, a.estado, a.tipo, a.periodo, a.motivo);
// `propuesto` = quedan archivos por revisar: corríjalos u omítalos con vigia.confirmarLote(rfc, lote.id, { archivos }).
