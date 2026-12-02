import json
import os
import sys

# El servidor se instala en otro computador. Su dirección la muestra ese equipo
# al quedar como administrador. Aquí no va una IP fija de esta máquina.
SERVER_IP = ""

# PIN que pide el aplicativo instalado antes de borrarse.
PIN_DESINSTALAR = "4826"

# PIN para dejar un computador como servidor. Sin este PIN no se instala el panel.
PIN_ADMIN = "4826"

def carpeta_recursos():
    """HTML y logo. En el instalador viven junto al programa compilado."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def carpeta_datos():
    """Salón de este equipo. En el instalador se guarda en AppData para poder escribir sin permisos de administrador."""
    if getattr(sys, "frozen", False):
        carpeta = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AplicativoTIC")
        os.makedirs(carpeta, exist_ok=True)
        return carpeta
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_FILE = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "AplicativoTIC",
    "config_tic.json",
)


def cargar_configuracion():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except:
            return None
    return None


def guardar_configuracion(salon):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump({"salon": salon}, f)


def direccion_servidor_instalado():
    """IP que quedó al instalar el servidor en este computador. No es la red del salón."""
    ruta = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Soporte TIC Servidor", "servidor.json")
    if not os.path.isfile(ruta):
        return ""
    try:
        with open(ruta, encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except Exception:
        return ""
    return str(datos.get("direccion") or "").strip()
