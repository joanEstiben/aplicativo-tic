import socket
import os
import sys
import subprocess
import threading
import urllib.request
import webview
from api import enviar_cuando_haya_servidor, reenviar_pendientes, url_servidor
from config import carpeta_recursos

TITULO_GLOBO = "AmbIenTIC"


class Api:
    def __init__(self, server_ip, salon, hostname, local_ip):
        self.server_ip = server_ip
        self.salon = salon
        self.hostname = hostname
        self.local_ip = local_ip

    def enviar_ticket(self, categoria):
        payload = {
            "usuario": f"Ambiente {self.salon}",
            "hostname": self.hostname,
            "ip": self.local_ip,
            "salon": self.salon,
            "categoria": categoria,
            "descripcion": f"Reporte: {categoria}",
        }
        return enviar_cuando_haya_servidor(self.server_ip, payload)


class GloboApi:
    def __init__(self, server_ip, salon, hostname, local_ip, html_path):
        self.server_ip = server_ip
        self.salon = salon
        self.hostname = hostname
        self.local_ip = local_ip
        self.html_path = html_path
        self.panel = None
        self._abierto = False
        self.en_linea = False
        self._ultimo = 0.0

    def abrir(self):
        import time
        ahora = time.monotonic()
        if ahora - self._ultimo < 0.45:
            return
        self._ultimo = ahora
        try:
            if self.panel is not None and _panel_visible():
                self._abierto = False
                panel = self.panel
                threading.Timer(0.05, panel.hide).start()
                return
            if self.panel is None:
                self._crear_panel()
            self._abierto = True
            self.panel.show()
            self._pintar_conexion()
            threading.Thread(target=_enfocar_panel, daemon=True).start()
        except Exception as error:
            print(f"No se pudo abrir el reporte: {error}")
            self.panel = None
            self._abierto = False

    def _crear_panel(self):
        x_globo, y_globo = _esquina_globo(200, 62)
        ancho = 420
        alto = min(780, max(520, y_globo - 16))
        x = max(12, x_globo + 200 - ancho)
        y = max(12, y_globo - alto - 8)
        self.panel = webview.create_window(
            "Soporte TIC",
            url=f"file:///{self.html_path.replace(os.sep, '/')}",
            js_api=Api(self.server_ip, self.salon, self.hostname, self.local_ip),
            width=ancho,
            height=alto,
            x=x,
            y=y,
            resizable=False,
            on_top=False,
        )
        self.panel.events.loaded += self._cargar
        self.panel.events.closing += self._ocultar

    def _ocultar(self):
        self._abierto = False
        panel = self.panel
        if panel is not None:
            threading.Timer(0.05, panel.hide).start()
        return False

    def _pintar_conexion(self):
        js = f"setConexion({str(bool(self.en_linea)).lower()})"
        if self.panel is not None:
            try:
                self.panel.evaluate_js(js)
            except Exception:
                pass

    def _cargar(self):
        import base64
        logo_path = os.path.join(os.path.dirname(self.html_path), "logo.png")
        try:
            with open(logo_path, "rb") as f:
                logo_b64 = base64.b64encode(f.read()).decode()
            logo_data = f"data:image/png;base64,{logo_b64}"
        except Exception:
            logo_data = ""
        salon = str(self.salon).replace("\\", "\\\\").replace("'", "\\'")
        host = str(self.hostname).replace("\\", "\\\\").replace("'", "\\'")
        ip = str(self.local_ip).replace("\\", "\\\\").replace("'", "\\'")
        if self.panel is not None:
            self.panel.evaluate_js(f"setInfo('{salon}', '{host}', '{ip}', '{logo_data}')")
            self._pintar_conexion()


def _esquina_globo(ancho, alto):
    import ctypes
    user32 = ctypes.windll.user32
    try:
        dpi = int(user32.GetDpiForSystem())
    except Exception:
        dpi = 96
    if dpi <= 0:
        dpi = 96
    escala = dpi / 96
    derecha = user32.GetSystemMetrics(0) / escala
    abajo = user32.GetSystemMetrics(1) / escala
    return int(max(12, derecha - ancho - 24)), int(max(12, abajo - alto - 72))


class AplicativoTICWidget:
    def __init__(self, root, server_ip, salon):
        hostname = socket.gethostname()
        try:
            local_ip = socket.gethostbyname(hostname)
        except Exception:
            local_ip = "Desconocida"

        base = carpeta_recursos()
        html_path = os.path.join(base, "app.html")
        globo_path = os.path.join(base, "globo.html")
        globo_api = GloboApi(server_ip, salon, hostname, local_ip, html_path)
        hilo = threading.Thread(target=_reintentar, args=(server_ip,), daemon=True)
        hilo.start()

        ancho, alto = 200, 62
        x, y = _esquina_globo(ancho, alto)
        globo = webview.create_window(
            TITULO_GLOBO,
            url=f"file:///{globo_path.replace(os.sep, '/')}",
            js_api=globo_api,
            width=ancho,
            height=alto,
            x=x,
            y=y,
            min_size=(ancho, alto),
            frameless=True,
            on_top=False,
            resizable=False,
            easy_drag=False,
            background_color="#0b1824",
        )

        globo.events.closing += lambda: False
        hilo_fijo = threading.Thread(target=_fijar_globo, daemon=True)
        hilo_fijo.start()
        hilo_red = threading.Thread(
            target=_vigilar_conexion, args=(server_ip, globo, globo_api), daemon=True
        )
        hilo_red.start()
        webview.start()


def _user32():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.SystemParametersInfoW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    return user32


def _panel_visible():
    user32 = _user32()
    hwnd = user32.FindWindowW(None, "Soporte TIC")
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    return bool(user32.IsWindowVisible(hwnd)) and not bool(user32.IsIconic(hwnd))


def _enfocar_panel():
    import time
    user32 = _user32()
    for _ in range(8):
        time.sleep(0.15)
        hwnd = user32.FindWindowW(None, "Soporte TIC")
        if not hwnd:
            continue
        user32.ShowWindow(hwnd, 9)
        activo = user32.GetForegroundWindow()
        hilo_activo = user32.GetWindowThreadProcessId(activo, None)
        hilo_panel = user32.GetWindowThreadProcessId(hwnd, None)
        user32.AttachThreadInput(hilo_activo, hilo_panel, True)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(hilo_activo, hilo_panel, False)
        return


def _en_el_escritorio(user32, hwnd_globo):
    """El escritorio está al frente, o el propio widget. Otra ventana lo oculta."""
    import ctypes
    from ctypes import wintypes
    frente = user32.GetForegroundWindow()
    if not frente:
        return True
    if hwnd_globo and frente == hwnd_globo:
        return True
    proceso = wintypes.DWORD()
    user32.GetWindowThreadProcessId(frente, ctypes.byref(proceso))
    if proceso.value == os.getpid():
        return True
    if user32.IsIconic(frente):
        return True
    nombre = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(frente, nombre, 256)
    return nombre.value in {"Progman", "WorkerW"}


def _fijar_globo():
    """En el escritorio se ve. Al abrir otra ventana se esconde y al volver aparece."""
    import ctypes
    import time
    from ctypes import wintypes
    user32 = _user32()
    debajo = wintypes.HWND(-2)
    visible = True
    sin_top = False
    while True:
        time.sleep(0.35)
        if user32.GetAsyncKeyState(0x01) & 0x8000:
            continue
        hwnd = user32.FindWindowW(None, TITULO_GLOBO)
        if not hwnd or not user32.IsWindow(hwnd):
            continue
        if not sin_top:
            user32.SetWindowPos(hwnd, debajo, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
            sin_top = True
        if _en_el_escritorio(user32, hwnd):
            if not visible or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 4)
                visible = True
            caja = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(caja)):
                continue
            ancho = max(40, caja.right - caja.left)
            alto = max(20, caja.bottom - caja.top)
            area = wintypes.RECT()
            if not user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(area), 0):
                continue
            x = max(0, area.right - ancho - 16)
            y = max(0, area.bottom - alto - 12)
            if abs(caja.left - x) > 8 or abs(caja.top - y) > 8:
                user32.SetWindowPos(hwnd, debajo, x, y, ancho, alto, 0x0010 | 0x0040)
        elif visible:
            user32.ShowWindow(hwnd, 0)
            visible = False


def _servidor_responde(server_ip):
    proxy = urllib.request.ProxyHandler({})
    opener = urllib.request.build_opener(proxy)
    try:
        opener.open(url_servidor(server_ip, "/api/servidor"), timeout=4).close()
        return True
    except Exception:
        return False


def _vigilar_conexion(server_ip, globo, api):
    """Con más de mil salones no se puede preguntar cada pocos segundos: se amontonan en el servidor."""
    import random
    ultimo = None
    threading.Event().wait(random.uniform(1, 45))
    while True:
        ok = _servidor_responde(server_ip)
        api.en_linea = ok
        if ok != ultimo or api._abierto:
            ultimo = ok
            js = f"setConexion({str(ok).lower()})"
            try:
                globo.evaluate_js(js)
            except Exception:
                pass
            if api._abierto:
                api._pintar_conexion()
        threading.Event().wait(12 if api._abierto else 60)


def _reintentar(server_ip):
    import random
    while True:
        threading.Event().wait(25 + random.uniform(0, 35))
        try:
            reenviar_pendientes(server_ip)
        except Exception:
            pass


def quitar_instalacion():
    import winreg
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as clave:
            winreg.DeleteValue(clave, "AplicativoTIC")
    except OSError:
        pass

    try:
        winreg.DeleteKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SoporteTIC",
        )
    except OSError:
        pass

    subprocess.run(
        ["taskkill", "/F", "/IM", "AplicativoTIC.exe", "/FI", f"PID ne {os.getpid()}"],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
    acceso = os.path.join(escritorio, "Soporte TIC.lnk")
    if os.path.isfile(acceso):
        try:
            os.remove(acceso)
        except OSError:
            pass

    carpeta = os.path.dirname(sys.executable)
    datos = os.path.join(os.environ.get("APPDATA", ""), "AplicativoTIC")
    comando = (
        "Start-Sleep -Seconds 2; "
        f"Remove-Item -LiteralPath '{carpeta}' -Recurse -Force -ErrorAction SilentlyContinue; "
        f"Remove-Item -LiteralPath '{datos}' -Recurse -Force -ErrorAction SilentlyContinue"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", comando],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    threading.Timer(0.4, lambda: os._exit(0)).start()
