import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox
import urllib.request


DESTINO = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Soporte TIC Servidor")
CLAVE_ARRANQUE = "SoporteTICServidor"
PUERTO = 5000


def carpeta_origen():
    return os.path.dirname(os.path.abspath(__file__))


def raiz_servidor():
    """servidor_tic.py vive junto a este archivo o en la carpeta de arriba."""
    aqui = carpeta_origen()
    if os.path.isfile(os.path.join(aqui, "servidor_tic.py")):
        return aqui
    return os.path.dirname(aqui)


def carpeta_panel():
    """El panel y config.py están en el aplicativo."""
    aqui = carpeta_origen()
    if os.path.isfile(os.path.join(aqui, "dashboard.html")):
        return aqui
    return os.path.join(aqui, "cliente.tic")


def ruta_config():
    return os.path.join(DESTINO, "servidor.json")


def cargar_config():
    ruta = ruta_config()
    if not os.path.isfile(ruta):
        return None
    try:
        with open(ruta, encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except Exception:
        return None
    if not datos.get("direccion") or not datos.get("db_password"):
        return None
    return datos


def ip_publica():
    """IP de este equipo vista desde fuera. La red 10.x del salón no sirve en el SENA."""
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            with urllib.request.urlopen(url, timeout=4) as respuesta:
                ip = respuesta.read().decode().strip()
        except Exception:
            continue
        if ip and not direccion_privada(ip):
            return ip
    return ""


def guardar_config(direccion, password, locales=None):
    os.makedirs(DESTINO, exist_ok=True)
    with open(ruta_config(), "w", encoding="utf-8") as archivo:
        json.dump(
            {
                "direccion": direccion,
                "locales": locales if locales is not None else ips_locales(),
                "db_password": password,
                "instalado": True,
                "nombre": socket.gethostname(),
                "puerto": PUERTO,
            },
            archivo,
            ensure_ascii=False,
            indent=2,
        )


def publicar_en_estudiante(direccion):
    """Deja la misma IP en el aplicativo de salón para que el equipo aparezca al entrar."""
    ruta = os.path.join(carpeta_panel(), "config.py")
    if not os.path.isfile(ruta):
        return
    with open(ruta, encoding="utf-8") as archivo:
        texto = archivo.read()
    nuevo, cambios = re.subn(
        r'(SERVER_IP\s*=\s*")[^"]*(")',
        lambda coincidencia: coincidencia.group(1) + direccion.replace('"', "") + coincidencia.group(2),
        texto,
        count=1,
    )
    if cambios:
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(nuevo)


def limpiar_direccion(texto):
    texto = texto.strip().replace("https://", "").replace("http://", "")
    texto = texto.split("/")[0].strip()
    if texto.endswith(f":{PUERTO}"):
        texto = texto[: -(len(str(PUERTO)) + 1)]
    return texto


def direccion_privada(direccion):
    host = direccion.split(":")[0].strip().lower()
    if host.startswith("10.") or host.startswith("192.168.") or host.startswith("169.254.") or host in ("localhost", "127.0.0.1"):
        return True
    if host.startswith("172."):
        partes = host.split(".")
        if len(partes) > 1 and partes[1].isdigit() and 16 <= int(partes[1]) <= 31:
            return True
    if host.startswith("100."):
        partes = host.split(".")
        if len(partes) > 1 and partes[1].isdigit() and 64 <= int(partes[1]) <= 127:
            return True
    return False


def ips_locales():
    """Direcciones de este computador. Sirven cuando el otro equipo está en la misma red."""
    halladas = []

    def agregar(ip):
        ip = str(ip or "").split("%")[0].strip()
        if not ip or ip.startswith("127.") or ip.startswith("169.254."):
            return
        if ip not in halladas:
            halladas.append(ip)

    try:
        sonda = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sonda.connect(("8.8.8.8", 80))
        agregar(sonda.getsockname()[0])
        sonda.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            agregar(info[4][0])
    except Exception:
        pass
    return halladas


def copiar_programa():
    destino = os.path.abspath(DESTINO)
    os.makedirs(os.path.join(destino, "cliente.tic"), exist_ok=True)
    if os.path.normcase(os.path.abspath(carpeta_origen())) == os.path.normcase(destino):
        return
    raiz = raiz_servidor()
    panel = carpeta_panel()
    for nombre in ("servidor_tic.py", "requirements.txt"):
        shutil.copy2(os.path.join(raiz, nombre), os.path.join(destino, nombre))
    shutil.copy2(os.path.abspath(__file__), os.path.join(destino, "instalar_servidor.py"))
    for nombre in ("dashboard.html", "logo.png"):
        shutil.copy2(os.path.join(panel, nombre), os.path.join(destino, "cliente.tic", nombre))


def instalar_dependencias():
    requirements = os.path.join(raiz_servidor(), "requirements.txt")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", requirements],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def preparar_base(password):
    import psycopg2
    from psycopg2 import sql

    conexion = psycopg2.connect(
        dbname="postgres",
        user="postgres",
        password=password,
        host="localhost",
        port="5432",
    )
    conexion.autocommit = True
    cursor = conexion.cursor()
    cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", ("PROYECTO.TIC",))
    if not cursor.fetchone():
        cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier("PROYECTO.TIC")))
    cursor.close()
    conexion.close()


def comando_arranque():
    ejecutable = sys.executable
    pythonw = os.path.join(os.path.dirname(ejecutable), "pythonw.exe")
    if os.path.exists(pythonw):
        ejecutable = pythonw
    script = os.path.join(DESTINO, "instalar_servidor.py")
    return f'"{ejecutable}" "{script}" --servicio'


def registrar_arranque():
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE,
    ) as clave:
        winreg.SetValueEx(clave, CLAVE_ARRANQUE, 0, winreg.REG_SZ, comando_arranque())


def abrir_puerto():
    """Sin esta regla Windows descarta los casos que manda el otro computador."""
    if os.name != "nt":
        return False
    nombre = "Soporte TIC Servidor"
    oculto = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def regla_activa():
        consulta = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={nombre}"],
            capture_output=True,
            text=True,
            creationflags=oculto,
        )
        salida = f"{consulta.stdout or ''}\n{consulta.stderr or ''}"
        return consulta.returncode == 0 and "5000" in salida

    if regla_activa():
        return True
    subprocess.run(
        [
            "netsh", "advfirewall", "firewall", "add", "rule",
            f"name={nombre}", "dir=in", "action=allow",
            "protocol=TCP", "localport=5000", "profile=any",
        ],
        capture_output=True,
        text=True,
        creationflags=oculto,
    )
    if regla_activa():
        return True
    subprocess.run(
        [
            "powershell", "-NoProfile", "-Command",
            "Start-Process -FilePath netsh -Verb RunAs -Wait -WindowStyle Hidden "
            "-ArgumentList @('advfirewall','firewall','add','rule',"
            "'name=Soporte TIC Servidor','dir=in','action=allow',"
            "'protocol=TCP','localport=5000','profile=any')",
        ],
        capture_output=True,
        text=True,
        creationflags=oculto,
    )
    return regla_activa()


def servidor_responde():
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/", timeout=2)
        return True
    except Exception:
        return False


def asegurar_proceso():
    if servidor_responde():
        return
    banderas = 0
    for nombre in ("DETACHED_PROCESS", "CREATE_NO_WINDOW", "CREATE_NEW_PROCESS_GROUP"):
        banderas |= getattr(subprocess, nombre, 0)
    subprocess.Popen(
        [sys.executable, os.path.join(DESTINO, "servidor_tic.py")],
        cwd=DESTINO,
        creationflags=banderas,
        close_fds=True,
    )


def estilo_ventana(ventana, titulo):
    ventana.title(titulo)
    ventana.configure(bg="#071018")
    ventana.resizable(False, False)


def texto(ventana, mensaje, tamano, color, negrita=False, pady=(0, 0)):
    return tk.Label(
        ventana,
        text=mensaje,
        bg="#071018",
        fg=color,
        font=("Segoe UI", tamano, "bold" if negrita else "normal"),
        justify="center",
        wraplength=380,
    ).pack(pady=pady)


def ventana_estado(config):
    asegurar_proceso()
    ventana = tk.Tk()
    estilo_ventana(ventana, "Servidor")
    ventana.geometry("420x360")
    texto(ventana, "Servidor", 22, "#edf6f1", True, (28, 8))
    texto(
        ventana,
        "Este computador ya recibe los casos de los salones.",
        11,
        "#8ea89a",
        pady=(0, 14),
    )
    publica = str(config.get("direccion") or "").strip()
    locales = [ip for ip in (config.get("locales") or ips_locales()) if ip and ip != publica]
    lineas = []
    if publica and not direccion_privada(publica):
        lineas.append(f"Otras redes: {publica}:{PUERTO}")
    if locales:
        lineas.append("Misma red: " + ", ".join(f"{ip}:{PUERTO}" for ip in locales))
    if not lineas and publica:
        lineas.append(f"{publica}:{PUERTO}")
    texto(ventana, "\n".join(lineas) or "Sin dirección", 12, "#8eeeb4", True, (0, 12))
    aviso = ""
    if not publica or direccion_privada(publica):
        aviso = (
            "No hay IP pública. Un computador en la misma red sí puede mandar casos con la IP local. "
            "Un salón en otra red no llega hasta que sistemas abra el puerto 5000.\n\n"
        )
    texto(
        ventana,
        aviso + "En el otro computador, al instalar el ambiente, escribe la dirección de arriba. El puerto es 5000.",
        10,
        "#8ea89a",
        pady=(0, 16),
    )
    tk.Button(
        ventana,
        text="Cerrar",
        command=ventana.destroy,
        bg="#1f9a4d",
        fg="#06210f",
        activebackground="#187a3e",
        font=("Segoe UI", 11, "bold"),
        relief="flat",
        padx=18,
        pady=8,
    ).pack()
    ventana.mainloop()


def pedir_pin_admin(padre):
    """El panel de administrador no se instala sin este PIN."""
    try:
        from config import PIN_ADMIN
        esperado = str(PIN_ADMIN)
    except Exception:
        esperado = "4826"
    resultado = {"ok": False}
    dialogo = tk.Toplevel(padre)
    dialogo.title("PIN de administrador")
    dialogo.configure(bg="#071018")
    dialogo.geometry("400x230")
    dialogo.resizable(False, False)
    dialogo.transient(padre)
    dialogo.grab_set()
    tk.Label(
        dialogo, text="PIN de administrador", bg="#071018", fg="#edf6f1",
        font=("Segoe UI", 16, "bold"),
    ).pack(pady=(24, 6))
    tk.Label(
        dialogo, text="Escribe el PIN para instalar el panel en este computador.",
        bg="#071018", fg="#8ea89a", font=("Segoe UI", 10), wraplength=340,
    ).pack()
    pin = tk.Entry(dialogo, show="*", justify="center", font=("Segoe UI", 14), width=16)
    pin.pack(pady=14, ipady=4)

    def aceptar():
        if pin.get().strip() == esperado:
            resultado["ok"] = True
            dialogo.destroy()
        else:
            messagebox.showerror("Servidor", "PIN incorrecto. El panel no se instaló.")
            pin.delete(0, "end")

    tk.Button(
        dialogo, text="Instalar panel", command=aceptar,
        bg="#1f9a4d", fg="#06210f", activebackground="#187a3e",
        font=("Segoe UI", 11, "bold"), relief="flat", padx=16, pady=6,
    ).pack()
    dialogo.protocol("WM_DELETE_WINDOW", dialogo.destroy)
    pin.focus()
    padre.wait_window(dialogo)
    return resultado["ok"]


def ventana_instalacion():
    ventana = tk.Tk()
    estilo_ventana(ventana, "Servidor")
    ventana.geometry("440x520")
    texto(ventana, "Servidor", 22, "#edf6f1", True, (26, 6))
    texto(
        ventana,
        "Se instala una sola vez en este computador.\nDespués arranca con Windows y recibe los casos de todos los salones.",
        11,
        "#8ea89a",
        pady=(0, 16),
    )

    tk.Label(
        ventana, text="IP de este equipo",
        bg="#071018", fg="#d7e7df", font=("Segoe UI", 10, "bold"),
    ).pack(anchor="w", padx=32)
    direccion = tk.Entry(
        ventana, font=("Segoe UI", 12), bg="#0c1a26", fg="#edf6f1",
        insertbackground="#edf6f1", relief="flat",
    )
    direccion.pack(fill="x", padx=32, pady=(4, 4), ipady=6)
    nota = tk.Label(
        ventana, text="Se toma la IP de este equipo y el puerto 5000. La red interna del salón no se usa.",
        bg="#071018", fg="#8ea89a", font=("Segoe UI", 9), wraplength=370, justify="left",
    )
    nota.pack(anchor="w", padx=32, pady=(0, 12))

    tk.Label(
        ventana, text="Contraseña de PostgreSQL en este computador",
        bg="#071018", fg="#d7e7df", font=("Segoe UI", 10, "bold"),
    ).pack(anchor="w", padx=32)
    password = tk.Entry(
        ventana, show="*", font=("Segoe UI", 12), bg="#0c1a26", fg="#edf6f1",
        insertbackground="#edf6f1", relief="flat",
    )
    password.pack(fill="x", padx=32, pady=(4, 8), ipady=6)

    estado = tk.Label(ventana, text="", bg="#071018", fg="#8eeeb4", font=("Segoe UI", 10), wraplength=370)
    estado.pack(pady=(4, 8))

    def al_escribir(_evento=None):
        valor = limpiar_direccion(direccion.get())
        if valor and direccion_privada(valor):
            nota.configure(
                text="Esa dirección es de una sola red. En el SENA los salones no la van a alcanzar.",
                fg="#f2b544",
            )
        else:
            nota.configure(
                text="Se toma la IP de este equipo y el puerto 5000. La red interna del salón no se usa.",
                fg="#8ea89a",
            )

    direccion.bind("<KeyRelease>", al_escribir)

    def instalar():
        publica = limpiar_direccion(direccion.get())
        clave = password.get().strip()
        if not publica or not clave:
            messagebox.showwarning("Servidor", "Falta la IP de este equipo o la contraseña de PostgreSQL.")
            return
        if not pedir_pin_admin(ventana):
            return
        if direccion_privada(publica):
            if not messagebox.askokcancel(
                "Servidor",
                "Esa IP solo funciona para un computador en la misma red.\n\n"
                "Los salones de otras redes del SENA no la alcanzan. "
                "Para eso hace falta la IP pública y que sistemas deje abierto el puerto 5000.\n\n"
                "¿Instalo igual para que el otro computador de esta red pueda mandar casos?",
            ):
                return
        boton.configure(state="disabled")
        estado.configure(text="Instalando en este computador...")
        ventana.update()
        try:
            instalar_dependencias()
            preparar_base(clave)
            copiar_programa()
            locales = ips_locales()
            anunciar = publica if not direccion_privada(publica) else (locales[0] if locales else publica)
            guardar_config(anunciar, clave, locales)
            if anunciar and not direccion_privada(anunciar):
                publicar_en_estudiante(anunciar)
            registrar_arranque()
            if not abrir_puerto():
                messagebox.showwarning(
                    "Servidor",
                    "El servidor quedó instalado, pero Windows no dejó abierto el puerto 5000.\n\n"
                    "Acepta el permiso del firewall. Sin eso el otro computador no puede mandar casos.",
                )
            asegurar_proceso()
        except Exception as error:
            boton.configure(state="normal")
            estado.configure(text="")
            messagebox.showerror(
                "Servidor",
                "No se pudo dejar este computador como servidor.\n\n"
                "Revisa que PostgreSQL esté instalado y que la contraseña sea la de este equipo.\n\n"
                f"{error}",
            )
            return
        listo["ok"] = True
        ventana.destroy()

    listo = {"ok": False}
    boton = tk.Button(
        ventana,
        text="Instalar",
        command=instalar,
        bg="#1f9a4d",
        fg="#06210f",
        activebackground="#187a3e",
        font=("Segoe UI", 12, "bold"),
        relief="flat",
        padx=18,
        pady=8,
    )
    boton.pack(pady=(8, 0))
    def completar_ip():
        ip = ip_publica()
        if not direccion.get().strip() and ip:
            direccion.insert(0, ip)
            nota.configure(
                text=f"IP de este equipo. Los salones se conectan por el puerto {PUERTO}.",
                fg="#8eeeb4",
            )
        elif not direccion.get().strip():
            nota.configure(
                text="No se pudo leer la IP. Escríbela: tiene que ser la de este equipo, no la de la red del salón.",
                fg="#f2b544",
            )

    ventana.after(200, completar_ip)
    direccion.focus()
    ventana.mainloop()
    if listo["ok"]:
        ventana_estado(cargar_config())


def main():
    config = cargar_config()
    if config:
        if os.path.normcase(os.path.abspath(carpeta_origen())) != os.path.normcase(os.path.abspath(DESTINO)):
            try:
                copiar_programa()
            except Exception:
                pass
        ventana_estado(config)
        return
    ventana_instalacion()


if __name__ == "__main__":
    main()
