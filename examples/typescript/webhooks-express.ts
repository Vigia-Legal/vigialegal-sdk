import express from "express";
import { ENCABEZADOS_DE_WEBHOOK, leerEvento } from "@vigialegal/sdk";
import { requerida } from "./cliente.js";

const secreto = requerida("VIGIA_WEBHOOK_SECRET");
const app = express();
// Solo mientras su instalación no mande X-Vigia-Signature-256.
const permitirFirmaAnterior = process.env.VIGIA_ACEPTAR_FIRMA_ANTERIOR === "1";
const procesados = new Set<string>(); // En producción, una tabla con índice único.

// express.raw: la firma se calcula sobre los bytes tal cual llegaron.
app.post("/webhooks/vigia", express.raw({ type: "application/json" }), (req, res) => {
  const firma =
    req.header(ENCABEZADOS_DE_WEBHOOK.firma) ??
    (permitirFirmaAnterior ? req.header(ENCABEZADOS_DE_WEBHOOK.firmaAnterior) : undefined);
  const evento = leerEvento(req.body as Buffer, firma, secreto, { permitirFirmaAnterior });
  if (!evento) return void res.sendStatus(401);
  // El id de entrega se repite en los reintentos; event_id además va dentro del cuerpo firmado.
  const claves = [req.header(ENCABEZADOS_DE_WEBHOOK.entrega), evento.event_id].filter((c): c is string => !!c);
  if (!claves.some((c) => procesados.has(c))) {
    claves.forEach((c) => procesados.add(c));
    console.log(evento.event_type, evento.entity_id); // Encole el trabajo y conteste en menos de 10 s.
  }
  res.sendStatus(200);
});

app.listen(3000);
