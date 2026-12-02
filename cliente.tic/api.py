import json
import os
import requests

from config import carpeta_datos

# El proxy del SENA no sabe llegar al puerto 5000. Si se usa, el caso nunca sale de este equipo.
_sesion = requests.Session()
_sesion.trust_env = False


def url_servidor(server_ip, ruta):
    host = str(server_ip).strip().replace("http://", "").replace("https://", "").rstrip("/")
    if host.endswith(":5000"):
        host = host[:-5]
    if ":" not in host:
        host = f"{host}:5000"
    return f"http://{host}{ruta}"


def _ruta_pendientes():
    return os.path.join(carpeta_datos(), "pendientes.json")


def _leer_pendientes():
    ruta = _ruta_pendientes()
    if not os.path.isfile(ruta):
        return []
    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
        return datos if isinstance(datos, list) else []
    except Exception:
        return []


def _guardar_pendientes(casos):
    ruta = _ruta_pendientes()
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(casos, archivo, ensure_ascii=False)


def enviar_ticket_servidor(server_ip, payload):
    try:
        url = url_servidor(server_ip, "/api/tickets")
        response = _sesion.post(url, json=payload, timeout=8)
        if response.status_code != 201:
            print(f"Error al enviar ticket a {url}: {response.status_code} {response.text}")
        return response.status_code == 201
    except Exception as e:
        print(f"Error al enviar ticket a {server_ip}: {e}")
        return False


def enviar_cuando_haya_servidor(server_ip, payload):
    """Entrega el caso ahora. Si el servidor no responde, lo guarda y queda para el reintento."""
    if enviar_ticket_servidor(server_ip, payload):
        return "enviado"
    pendientes = _leer_pendientes()
    pendientes.append(payload)
    _guardar_pendientes(pendientes)
    return "espera"


def reenviar_pendientes(server_ip):
    pendientes = _leer_pendientes()
    if not pendientes:
        return
    siguen = []
    for caso in pendientes:
        if not enviar_ticket_servidor(server_ip, caso):
            siguen.append(caso)
    _guardar_pendientes(siguen)


def obtener_categorias_servidor(server_ip):
    try:
        url = url_servidor(server_ip, "/api/categorias")
        response = _sesion.get(url, timeout=8)
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Error al obtener categorías del servidor: {e}")
    return []  # Retorna lista vacía si hay algún fallo para evitar que la app se caiga