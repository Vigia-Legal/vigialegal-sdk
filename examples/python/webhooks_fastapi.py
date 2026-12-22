"""uvicorn webhooks_fastapi:app --port 3000"""
import os

from fastapi import FastAPI, Request, Response

from vigialegal import leer_evento

SECRETO = os.environ["VIGIA_WEBHOOK_SECRET"]
app = FastAPI()
procesados: set[str] = set()  # En producción, una tabla con índice único.


@app.post("/webhooks/vigia")
async def recibir(request: Request) -> Response:
    # La firma se calcula sobre los bytes tal cual llegaron.
    evento = leer_evento(await request.body(), request.headers.get("x-vigia-signature"), SECRETO)
    if evento is None:
        return Response(status_code=401)
    if evento["event_id"] not in procesados:
        procesados.add(evento["event_id"])
        print(evento["event_type"], evento["entity_id"])  # Encole el trabajo y conteste en menos de 10 s.
    return Response(status_code=200)
