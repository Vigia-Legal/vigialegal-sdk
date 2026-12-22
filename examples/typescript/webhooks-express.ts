import express from "express";
import { ENCABEZADOS_DE_WEBHOOK, leerEvento } from "@vigialegal/sdk";
import { requerida } from "./cliente.js";

const secreto = requerida("VIGIA_WEBHOOK_SECRET");
const app = express();
const procesados = new Set<string>(); // En producción, una tabla con índice único.

// express.raw: la firma se calcula sobre los bytes tal cual llegaron.
app.post("/webhooks/vigia", express.raw({ type: "application/json" }), (req, res) => {
  const evento = leerEvento(req.body as Buffer, req.header(ENCABEZADOS_DE_WEBHOOK.firma), secreto);
  if (!evento) return void res.sendStatus(401);
  if (!procesados.has(evento.event_id)) {
    procesados.add(evento.event_id);
    console.log(evento.event_type, evento.entity_id); // Encole el trabajo y conteste en menos de 10 s.
  }
  res.sendStatus(200);
});

app.listen(3000);
