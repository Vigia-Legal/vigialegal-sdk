import { crearCliente } from "./cliente.js";

const vigia = crearCliente();

// Guarde la hora de inicio de cada pasada y reste 5 minutos de solape en la siguiente.
const desde = new Date(Date.now() - 24 * 3600_000 - 5 * 60_000).toISOString();
const vistos = new Set<string>();

for await (const proveedor of vigia.proveedores({ actualizado_desde: desde })) {
  for await (const doc of vigia.documentos(proveedor.rfc, { actualizado_desde: desde })) {
    const version = `${doc.id}:${doc.actualizado_en}`;
    if (vistos.has(version)) continue;
    vistos.add(version);
    console.log(proveedor.rfc, doc.tipo, doc.periodo, doc.estado, doc.motivos);
  }
}
