import { VigiaError } from "@vigialegal/sdk";
import { crearCliente } from "./cliente.js";

const vigia = crearCliente();

try {
  await vigia.altaDeProveedor(
    { rfc: "AAA010101AAA", razon_social: "Proveedor de Ejemplo, S.A. de C.V.", contacto_nombre: "Ana Ejemplo", contacto_correo: "ana@example.com" },
    { idempotencyKey: "alta:AAA010101AAA" },
  );
} catch (e) {
  if (!(e instanceof VigiaError && e.code === "proveedor_existe")) throw e;
}

const resultado = await vigia.loteDeProveedores([
  { rfc: "BBB020202BBB", razon_social: "Servicios de Ejemplo, S.A. de C.V.", contacto_nombre: "Luis Ejemplo", contacto_correo: "luis@example.com" },
]);
for (const fila of resultado.resultados) console.log(fila.rfc, fila.resultado);
