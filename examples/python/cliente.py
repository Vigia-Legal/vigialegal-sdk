import os

from vigialegal import VigiaClient


def crear_cliente() -> VigiaClient:
    return VigiaClient(os.environ["VIGIA_BASE_URL"], os.environ["VIGIA_API_KEY"])
