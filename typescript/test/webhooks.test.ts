import { createHmac } from "node:crypto";
import { describe, expect, it } from "vitest";
import { leerEvento, verificarFirma } from "../src/index.js";

const secreto = "secreto_de_prueba";
const cuerpo = JSON.stringify({ event_id: "evt_1" });
const ahora = 1_800_000_000;
const hex = (m: string) => createHmac("sha256", secreto).update(m).digest("hex");
const nueva = (t = ahora) => `t=${t},v1=${hex(`${t}.${cuerpo}`)}`;
const anterior = `sha256=${hex(cuerpo)}`;

describe("webhooks", () => {
  it("verifica la firma con marca de tiempo", () => {
    expect(verificarFirma(cuerpo, nueva(), secreto, { ahora })).toBe(true);
    expect(verificarFirma(Buffer.from(cuerpo), nueva(), secreto, { ahora })).toBe(true);
    expect(leerEvento(cuerpo, nueva(), secreto, { ahora })).toEqual({ event_id: "evt_1" });
    expect(verificarFirma(`${cuerpo} `, nueva(), secreto, { ahora })).toBe(false);
    expect(verificarFirma(cuerpo, nueva(), "otro", { ahora })).toBe(false);
    for (const mala of [null, "", "t=,v1=ab", `t=${ahora}`, "v1=ab", "t=abc,v1=ab"]) {
      expect(verificarFirma(cuerpo, mala, secreto, { ahora })).toBe(false);
    }
  });

  it("rechaza lo expirado y respeta la tolerancia", () => {
    expect(verificarFirma(cuerpo, nueva(ahora - 300), secreto, { ahora })).toBe(true);
    expect(verificarFirma(cuerpo, nueva(ahora - 301), secreto, { ahora })).toBe(false);
    expect(verificarFirma(cuerpo, nueva(ahora + 301), secreto, { ahora })).toBe(false);
    expect(leerEvento(cuerpo, nueva(ahora - 301), secreto, { ahora })).toBeNull();
    expect(verificarFirma(cuerpo, nueva(ahora - 301), secreto, { ahora, toleranciaSegundos: 600 })).toBe(true);
    expect(verificarFirma(cuerpo, nueva(), secreto)).toBe(false); // reloj real
  });

  it("acepta la firma anterior solo con la opción", () => {
    expect(verificarFirma(cuerpo, anterior, secreto)).toBe(false);
    expect(verificarFirma(cuerpo, anterior, secreto, { permitirFirmaAnterior: true })).toBe(true);
    expect(verificarFirma(cuerpo, anterior, "otro", { permitirFirmaAnterior: true })).toBe(false);
  });
});
