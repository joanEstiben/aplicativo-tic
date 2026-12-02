import os
import sys
import json
import string
import subprocess
import threading
import time
import urllib.request
from config import SERVER_IP, carpeta_datos, carpeta_recursos
from ui import AplicativoTICWidget

BASE_DIR = carpeta_datos()
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
CLAVE_ARRANQUE = "AplicativoTIC"

def cargar_configuracion_avanzada():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return None

def guardar_configuracion_avanzada(tipo, salon, servidor=None, manual=False):
    config = cargar_configuracion_avanzada() or {}
    config["tipo"] = tipo
    config["salon"] = salon
    if servidor:
        config["servidor"] = servidor
        if manual:
            config["servidor_manual"] = True
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)


def limpiar_ip(texto):
    texto = str(texto or "").strip().replace("https://", "").replace("http://", "")
    texto = texto.split("/")[0].strip()
    if texto.endswith(":5000"):
        texto = texto[:-5]
    return texto


def comando_arranque(servidor=False):
    extra = " --servidor" if servidor else ""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"{extra}'
    ejecutable = sys.executable
    pythonw = os.path.join(os.path.dirname(ejecutable), "pythonw.exe")
    if os.path.exists(pythonw):
        ejecutable = pythonw
    return f'"{ejecutable}" "{os.path.abspath(__file__)}"{extra}'


def registrar_arranque(servidor=False):
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as clave:
            winreg.SetValueEx(clave, CLAVE_ARRANQUE, 0, winreg.REG_SZ, comando_arranque(servidor))
    except Exception as error:
        print(f"No se pudo dejar el arranque automático: {error}")


def registrar_arranque_estudiante():
    registrar_arranque(False)


def quitar_arranque():
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as clave:
            winreg.DeleteValue(clave, CLAVE_ARRANQUE)
    except FileNotFoundError:
        pass
    except Exception:
        pass

def pedir_configuracion_inicial():
    config = cargar_configuracion_avanzada()
    if config:
        return config

    import customtkinter as ctk
    from tkinter import messagebox
    from PIL import Image

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    win = ctk.CTk()
    win.title("Configuración Inicial - Soporte TIC")
    win.geometry("440x660")
    win.resizable(False, False)
    win.configure(fg_color="#071018")

    canvas = ctk.CTkCanvas(win, bg="#071018", highlightthickness=0)
    canvas.place(x=0, y=0, relwidth=1, relheight=1)
    canvas.create_oval(-80, -80, 220, 220, fill="#123224", outline="")
    canvas.create_oval(250, 300, 480, 520, fill="#0c2340", outline="")

    card = ctk.CTkFrame(win, fg_color="#10202e", corner_radius=20,
                        border_width=1, border_color="#1c3d32")
    card.pack(fill="both", expand=True, padx=22, pady=22)

    # Logo
    logo_path = os.path.join(carpeta_recursos(), "logo.png")
    try:
        pil_img = Image.open(logo_path).convert("RGBA")
        logo_ctk = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(260, 72))
        ctk.CTkLabel(card, image=logo_ctk, text="").pack(pady=(22, 6))
    except:
        ctk.CTkLabel(card, text="🛠️", font=ctk.CTkFont("Arial", 40)).pack(pady=(22, 6))

    ctk.CTkLabel(card, text="Soporte Técnico TIC",
                 font=ctk.CTkFont("Arial", 17, "bold"),
                 text_color="#f8fafc").pack(pady=(0, 2))
    ctk.CTkLabel(card, text="Selecciona el rol de este equipo",
                 font=ctk.CTkFont("Arial", 10),
                 text_color="#8ea89a").pack(pady=(0, 18))

    ctk.CTkFrame(card, height=1, fg_color="#1c3d32").pack(fill="x", padx=20, pady=(0, 16))

    ctk.CTkLabel(card, text="Rol del Equipo:",
                 font=ctk.CTkFont("Arial", 11, "bold"),
                 text_color="#d7e7df").pack(anchor="w", padx=24)

    rol_var = ctk.StringVar(value="Estudiante (Ambiente)")

    frame_salon = ctk.CTkFrame(card, fg_color="transparent")

    lbl_salon = ctk.CTkLabel(frame_salon, text="Número de ambiente:",
                              font=ctk.CTkFont("Arial", 11, "bold"),
                              text_color="#d7e7df")
    lbl_salon.pack(anchor="w", padx=4)
    txt_salon = ctk.CTkEntry(frame_salon, placeholder_text="Ej: 1201",
                              height=38, font=ctk.CTkFont("Arial", 12),
                              fg_color="#0c1a26", border_color="#1c3d32", text_color="#edf6f1")
    txt_salon.pack(fill="x", pady=(4, 8))
    ctk.CTkLabel(frame_salon, text="IP del servidor:",
                 font=ctk.CTkFont("Arial", 11, "bold"),
                 text_color="#d7e7df").pack(anchor="w", padx=4)
    txt_ip = ctk.CTkEntry(frame_salon, placeholder_text="La IP que mostró el computador del servidor",
                          height=38, font=ctk.CTkFont("Arial", 12),
                          fg_color="#0c1a26", border_color="#1c3d32", text_color="#edf6f1")
    txt_ip.pack(fill="x", pady=(4, 0))

    frame_clave = ctk.CTkFrame(card, fg_color="transparent")
    ctk.CTkLabel(frame_clave, text="Contraseña:",
                 font=ctk.CTkFont("Arial", 11, "bold"),
                 text_color="#d7e7df").pack(anchor="w", padx=4)
    txt_clave = ctk.CTkEntry(frame_clave, placeholder_text="Contraseña del servidor", show="*",
                             height=38, font=ctk.CTkFont("Arial", 12),
                             fg_color="#0c1a26", border_color="#1c3d32", text_color="#edf6f1")
    txt_clave.pack(fill="x", pady=(4, 0))

    frame_admin = ctk.CTkFrame(card, fg_color="transparent")
    ctk.CTkLabel(frame_admin, text="IP del servidor:",
                 font=ctk.CTkFont("Arial", 11, "bold"),
                 text_color="#d7e7df").pack(anchor="w", padx=4)
    txt_ip_admin = ctk.CTkEntry(frame_admin, placeholder_text="La IP que mostró el computador del servidor",
                                height=38, font=ctk.CTkFont("Arial", 12),
                                fg_color="#0c1a26", border_color="#1c3d32", text_color="#edf6f1")
    txt_ip_admin.pack(fill="x", pady=(4, 8))
    ctk.CTkLabel(frame_admin, text="Contraseña:",
                 font=ctk.CTkFont("Arial", 11, "bold"),
                 text_color="#d7e7df").pack(anchor="w", padx=4)
    txt_clave_admin = ctk.CTkEntry(frame_admin, placeholder_text="Contraseña del servidor", show="*",
                                   height=38, font=ctk.CTkFont("Arial", 12),
                                   fg_color="#0c1a26", border_color="#1c3d32", text_color="#edf6f1")
    txt_clave_admin.pack(fill="x", pady=(4, 0))

    def actualizar_interfaz(choice):
        frame_salon.pack_forget()
        frame_admin.pack_forget()
        frame_clave.pack_forget()
        if choice.startswith("Servidor"):
            frame_clave.pack(fill="x", padx=20, pady=(10, 0), after=combo_rol)
        elif "Administrador" in choice:
            frame_admin.pack(fill="x", padx=20, pady=(10, 0), after=combo_rol)
        else:
            frame_salon.pack(fill="x", padx=20, pady=(10, 0), after=combo_rol)

    nota_rol = ctk.CTkLabel(
        card,
        text="Escribe el ambiente y la IP que mostró el computador del servidor. Este equipo solo envía casos.",
        font=ctk.CTkFont("Arial", 11),
        text_color="#8ea89a",
        wraplength=340,
        justify="left",
    )

    def actualizar_nota(choice=None):
        eleccion = choice or rol_var.get()
        if eleccion.startswith("Servidor"):
            nota_rol.configure(text="Este computador queda prendido y recibe los casos de todos los salones. El panel se abre en otros equipos.")
        elif "Administrador" in eleccion:
            nota_rol.configure(text="Este equipo no es el servidor. Solo abre el panel, conectado al computador que queda prendido.")
        else:
            nota_rol.configure(text="Escribe el ambiente y la IP que mostró el computador del servidor. Este equipo solo envía casos.")

    combo_rol = ctk.CTkComboBox(
        card,
        values=["Estudiante (ambiente)", "Administrador (panel)", "Servidor (este equipo)"],
        variable=rol_var, command=lambda choice: (actualizar_interfaz(choice), actualizar_nota(choice)),
        height=38, font=ctk.CTkFont("Arial", 12),
        fg_color="#0c1a26", border_color="#1c3d32",
        button_color="#1f9a4d", button_hover_color="#187a3e",
        dropdown_fg_color="#10202e", text_color="#edf6f1",
    )
    combo_rol.pack(fill="x", padx=20, pady=(4, 0))
    frame_salon.pack(fill="x", padx=20, pady=(10, 0))
    nota_rol.pack(fill="x", padx=24, pady=(12, 0))

    resultado_ref = {"config": None}

    def guardar():
        seleccion = rol_var.get()
        if seleccion.startswith("Servidor"):
            tipo = "servidor"
        elif "Administrador" in seleccion:
            tipo = "admin"
        else:
            tipo = "estudiante"
        salon = txt_salon.get().strip() if tipo == "estudiante" else tipo.upper()
        if salon.lower().startswith("salon ") or salon.lower().startswith("salón ") or salon.lower().startswith("ambiente "):
            salon = salon.split(" ", 1)[1].strip()
        ip = limpiar_ip(txt_ip_admin.get() if tipo == "admin" else txt_ip.get())
        if tipo == "estudiante" and not salon:
            messagebox.showwarning("Aviso", "Por favor ingresa el número de ambiente.")
            return
        if tipo == "servidor" and txt_clave.get().strip() != contrasena_admin():
            messagebox.showerror("Soporte TIC", "Contraseña incorrecta. Este equipo no queda como servidor.")
            return
        if tipo == "admin" and txt_clave_admin.get().strip() != contrasena_admin():
            messagebox.showerror("Soporte TIC", "Contraseña incorrecta. El panel no se abre.")
            return
        if tipo in ("estudiante", "admin") and not ip:
            messagebox.showwarning("Aviso", "Escribe la IP que mostró el computador del servidor.")
            return
        if tipo in ("estudiante", "admin") and not consultar_servidor(ip, timeout=6):
            messagebox.showwarning(
                "Servidor",
                "Ese computador no respondió en el puerto 5000.\n\n"
                "El servidor tiene que estar prendido. Si Windows pide permiso del firewall, acéptalo.\n\n"
                "En las redes del SENA escribe la dirección pública de ese computador.",
            )
            return
        guardar_configuracion_avanzada(tipo, salon, ip if tipo != "servidor" else None, manual=tipo != "servidor")
        resultado_ref["config"] = {
            "tipo": tipo,
            "salon": salon,
            "servidor": ip if tipo != "servidor" else "",
            "servidor_manual": tipo != "servidor",
            "clave_ok": tipo in ("admin", "servidor"),
        }
        win.destroy()

    ctk.CTkButton(
        card, text="Guardar e Iniciar →", command=guardar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        font=ctk.CTkFont("Arial", 12, "bold"),
        corner_radius=12, height=44,
    ).pack(fill="x", padx=20, pady=(20, 20))

    win.mainloop()
    return resultado_ref["config"]


def rutas_servidor_salon():
    carpeta_exe = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    return [
        os.path.join(carpeta_exe, "servidor_salon.json"),
        os.path.join(carpeta_datos(), "servidor_salon.json"),
    ]


def direccion_salon_guardada():
    for ruta in rutas_servidor_salon():
        if not os.path.isfile(ruta):
            continue
        try:
            with open(ruta, encoding="utf-8") as archivo:
                datos = json.load(archivo)
        except Exception:
            continue
        direccion = str(datos.get("direccion") or "").strip()
        if direccion:
            return direccion
    return ""


def candidatos_servidor():
    from config import SERVER_IP, direccion_servidor_instalado
    orden = []
    for host in ("127.0.0.1", direccion_servidor_instalado(), direccion_salon_guardada(), SERVER_IP):
        host = str(host or "").strip()
        if host and host not in orden:
            orden.append(host)
    return orden


def direccion_publica(host):
    from instalar_servidor import direccion_privada
    host = str(host or "").strip()
    if not host or host in ("127.0.0.1", "localhost"):
        return False
    return not direccion_privada(host)


def elegir_servidor_conocido():
    """El ambiente usa el servidor que ya quedó guardado, sin volver a preguntar."""
    for host in candidatos_servidor():
        if not direccion_publica(host):
            continue
        if consultar_servidor(host):
            return host
    if consultar_servidor("127.0.0.1"):
        return "127.0.0.1"
    return ""


def consultar_servidor(host, timeout=4):
    host = limpiar_ip(host)
    if not host:
        return None
    base = f"http://{host}:5000"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(base + "/api/servidor", timeout=timeout) as respuesta:
            datos = json.loads(respuesta.read().decode())
    except Exception:
        try:
            opener.open(base + "/", timeout=timeout).close()
        except Exception:
            return None
        datos = {"nombre": "Servidor", "direccion": host, "puerto": 5000}
    if not isinstance(datos, dict):
        return None
    datos["conexion"] = host
    return datos


def pedir_servidor():
    """Pregunta el equipo servidor una sola vez. Después el ambiente arranca solo."""
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    elegido = {"datos": None}
    aceptado = {"ok": False}
    win = ctk.CTk()
    win.title("Servidor")
    win.geometry("420x360")
    win.resizable(False, False)
    win.configure(fg_color="#071018")

    ctk.CTkLabel(
        win, text="Servidor",
        font=ctk.CTkFont("Arial", 22, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 6))
    ctk.CTkLabel(
        win, text="El equipo que recibe los casos. Un clic y quedas conectado.",
        font=ctk.CTkFont("Arial", 12), text_color="#8ea89a", wraplength=360,
    ).pack(pady=(0, 16))

    nombre = ctk.CTkLabel(win, text="Buscando el equipo...", font=ctk.CTkFont("Arial", 16, "bold"), text_color="#edf6f1")
    nombre.pack()
    detalle = ctk.CTkLabel(win, text="", font=ctk.CTkFont("Arial", 13), text_color="#8eeeb4")
    detalle.pack(pady=(4, 16))

    def entrar():
        if not elegido["datos"]:
            return
        aceptado["ok"] = True
        win.destroy()

    boton = ctk.CTkButton(
        win, text="Entrar y poner casos", command=entrar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        font=ctk.CTkFont("Arial", 13, "bold"),
        width=240, height=44, state="disabled",
    )
    boton.pack()

    def mostrar(datos):
        if not win.winfo_exists():
            return
        if not datos:
            nombre.configure(text="El equipo no responde")
            detalle.configure(
                text="Tiene que estar encendido y publicado en el puerto 5000.",
                text_color="#f2b544",
            )
            boton.configure(text="Buscar de nuevo", state="normal", command=buscar)
            return
        elegido["datos"] = datos
        direccion = str(datos.get("direccion") or "").strip()
        puerto = datos.get("puerto") or 5000
        nombre.configure(text=datos.get("nombre") or "Servidor")
        if direccion:
            texto_detalle = f"{direccion}:{puerto}"
        elif datos.get("conexion") == "127.0.0.1":
            texto_detalle = f"Este equipo · puerto {puerto}"
        else:
            texto_detalle = f"{datos.get('conexion')}:{puerto}"
        detalle.configure(text=texto_detalle, text_color="#8eeeb4")
        boton.configure(text="Entrar y poner casos", state="normal", command=entrar)

    def buscar():
        elegido["datos"] = None
        boton.configure(state="disabled", text="Entrar y poner casos")
        nombre.configure(text="Buscando el equipo...")
        detalle.configure(text="", text_color="#8eeeb4")

        def trabajo():
            hallado = consultar_servidor("127.0.0.1")
            if not hallado:
                for host in candidatos_servidor():
                    if host == "127.0.0.1" or host.startswith("10.") or host.startswith("192.168."):
                        continue
                    hallado = consultar_servidor(host)
                    if hallado:
                        break
            try:
                win.after(0, lambda hallado=hallado: mostrar(hallado))
            except Exception:
                pass

        threading.Thread(target=trabajo, daemon=True).start()

    buscar()
    win.mainloop()
    if not aceptado["ok"] or not elegido["datos"]:
        return None
    return elegido["datos"]["conexion"]


def pedir_clave_postgres(detalle=""):
    import customtkinter as ctk
    from tkinter import messagebox

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    resultado = {"clave": ""}
    win = ctk.CTk()
    win.title("Servidor")
    win.geometry("440x300")
    win.resizable(False, False)
    win.configure(fg_color="#071018")
    ctk.CTkLabel(
        win, text="Este equipo será el servidor",
        font=ctk.CTkFont("Arial", 18, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 8))
    ctk.CTkLabel(
        win,
        text="Escribe la contraseña de PostgreSQL de este computador. Con eso se crea la base y aquí llegan los casos.",
        font=ctk.CTkFont("Arial", 12), text_color="#8ea89a", wraplength=380,
    ).pack(pady=(0, 8))
    if detalle:
        ctk.CTkLabel(
            win, text="No se pudo conectar. Revisa que PostgreSQL esté instalado y que la contraseña sea la de este equipo.",
            font=ctk.CTkFont("Arial", 11), text_color="#f2b544", wraplength=380,
        ).pack(pady=(0, 8))
    clave = ctk.CTkEntry(win, show="*", justify="center", width=260, height=40)
    clave.pack(pady=8)

    def aceptar():
        if not clave.get().strip():
            messagebox.showwarning("Servidor", "Falta la contraseña de PostgreSQL.")
            return
        resultado["clave"] = clave.get().strip()
        win.destroy()

    ctk.CTkButton(
        win, text="Dejar este equipo como servidor", command=aceptar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        width=260, height=40,
    ).pack(pady=(8, 0))
    clave.focus()
    win.mainloop()
    return resultado["clave"]


def clave_postgres_guardada():
    ruta = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Soporte TIC Servidor", "servidor.json")
    if not os.path.isfile(ruta):
        return ""
    try:
        with open(ruta, encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except Exception:
        return ""
    return str(datos.get("db_password") or "").strip()


def escribir_servidor_salon(direccion):
    """Deja la dirección en este equipo y en la memoria, para los ambientes que se instalen después."""
    if not direccion_publica(direccion):
        return
    texto = json.dumps({"direccion": direccion}, ensure_ascii=False, indent=2)
    destinos = list(rutas_servidor_salon())
    try:
        import ctypes
        for letra in string.ascii_uppercase:
            raiz = f"{letra}:\\"
            if not os.path.exists(raiz):
                continue
            if ctypes.windll.kernel32.GetDriveTypeW(raiz) not in (2, 3):
                continue
            for carpeta in (
                os.path.join(raiz, "aplicacion"),
                os.path.join(raiz, "AplicativoTIC"),
                os.path.join(raiz, "Soporte TIC"),
            ):
                if os.path.isfile(os.path.join(carpeta, "AplicativoTIC.exe")):
                    destinos.append(os.path.join(carpeta, "servidor_salon.json"))
    except Exception:
        pass
    for ruta in destinos:
        try:
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "w", encoding="utf-8") as archivo:
                archivo.write(texto)
        except OSError:
            pass


def lanzar_proceso_servidor():
    if consultar_servidor("127.0.0.1"):
        return True
    banderas = 0
    for nombre in ("DETACHED_PROCESS", "CREATE_NO_WINDOW", "CREATE_NEW_PROCESS_GROUP"):
        banderas |= getattr(subprocess, nombre, 0)
    if getattr(sys, "frozen", False):
        comando = [sys.executable, "--servidor"]
    else:
        comando = [sys.executable, os.path.abspath(__file__), "--servidor"]
    subprocess.Popen(comando, creationflags=banderas, close_fds=True)
    for _ in range(40):
        time.sleep(0.25)
        if consultar_servidor("127.0.0.1"):
            return True
    return False


def dejar_este_equipo_como_servidor():
    from tkinter import messagebox
    from instalar_servidor import abrir_puerto, guardar_config, ip_publica, preparar_base

    clave = clave_postgres_guardada()
    detalle = ""
    while True:
        if not clave:
            clave = pedir_clave_postgres(detalle)
            if not clave:
                return False
        try:
            preparar_base(clave)
            break
        except Exception as error:
            detalle = str(error)
            clave = ""
    from config import direccion_servidor_instalado
    from instalar_servidor import ips_locales
    publica = direccion_servidor_instalado()
    if not direccion_publica(publica):
        publica = ip_publica()
    locales = ips_locales()
    anunciar = publica if direccion_publica(publica) else (locales[0] if locales else "127.0.0.1")
    guardar_config(anunciar, clave, locales)
    escribir_servidor_salon(publica)
    if not abrir_puerto():
        messagebox.showwarning(
            "Servidor",
            "Windows no dejó abierto el puerto 5000.\n\n"
            "Acepta el permiso del firewall. Sin eso el otro computador no puede mandar los casos a este panel.",
        )
    if not lanzar_proceso_servidor():
        messagebox.showerror(
            "Servidor",
            "La base quedó creada, pero el servidor no respondió en el puerto 5000.",
        )
        return False
    anunciada = ""
    datos = consultar_servidor("127.0.0.1")
    if datos:
        anunciada = str(datos.get("direccion") or "").strip()
    if direccion_publica(anunciada):
        publica = anunciada
        anunciar = anunciada
    guardar_config(anunciar, clave, locales)
    escribir_servidor_salon(publica)
    mostrar_ip_servidor(publica if direccion_publica(publica) else "", locales)
    return True


def mostrar_ip_servidor(ip, locales=None):
    """Cada vez que entra el administrador se ve la IP que deben escribir los ambientes."""
    import customtkinter as ctk

    locales = [item for item in (locales or []) if item and item != ip]
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    win = ctk.CTk()
    win.title("Servidor")
    win.geometry("480x420")
    win.resizable(False, False)
    win.configure(fg_color="#071018")
    ctk.CTkLabel(
        win, text="Servidor encendido",
        font=ctk.CTkFont("Arial", 18, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 6))
    ctk.CTkLabel(
        win, text="Deja este computador prendido. En el panel y en los salones escribe:",
        font=ctk.CTkFont("Arial", 13), text_color="#8ea89a", wraplength=420,
    ).pack(pady=(0, 14))
    lineas = []
    if ip:
        lineas.append(f"{ip}   · otras redes")
    if locales:
        lineas.append(f"{locales[0]}   · misma red")
    ctk.CTkLabel(
        win,
        text="\n".join(lineas) or "Sin IP",
        font=ctk.CTkFont("Arial", 22, "bold"),
        text_color="#8eeeb4" if lineas else "#f2b544",
    ).pack(pady=(0, 10))
    if ip and locales:
        nota = "La de arriba es la que usan el panel y los salones de otras redes. El puerto 5000 tiene que estar abierto."
    elif ip:
        nota = "Esa dirección se escribe en el panel y en cada salón. El puerto es 5000."
    elif locales:
        nota = "Esa IP solo alcanza a los equipos de la misma red. Para los salones del SENA hace falta la dirección pública, con el puerto 5000 abierto."
    else:
        nota = "Este computador no tiene una dirección que el otro pueda usar."
    ctk.CTkLabel(
        win, text=nota, font=ctk.CTkFont("Arial", 12), text_color="#8ea89a", wraplength=420,
    ).pack(pady=(0, 16))
    ctk.CTkButton(
        win, text="Listo", command=win.destroy,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        width=200, height=42,
    ).pack()
    win.mainloop()


def pedir_ip_servidor(aviso=""):
    """El ambiente escribe la IP que le dio el administrador y queda vinculado."""
    import customtkinter as ctk
    from tkinter import messagebox

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    resultado = {"ip": ""}
    win = ctk.CTk()
    win.title("Servidor")
    win.geometry("460x340")
    win.resizable(False, False)
    win.configure(fg_color="#071018")
    ctk.CTkLabel(
        win, text="IP del servidor",
        font=ctk.CTkFont("Arial", 20, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 8))
    ctk.CTkLabel(
        win,
        text="Escribe la IP que muestra el panel del otro computador. No se guarda hasta que ese equipo responda.",
        font=ctk.CTkFont("Arial", 12), text_color="#8ea89a", wraplength=400,
    ).pack(pady=(0, 8))
    if aviso:
        ctk.CTkLabel(
            win, text=aviso, font=ctk.CTkFont("Arial", 11), text_color="#f2b544", wraplength=400,
        ).pack(pady=(0, 6))
    campo = ctk.CTkEntry(win, placeholder_text="IP del servidor, puerto 5000", justify="center", width=280, height=40)
    campo.pack(pady=8)

    def aceptar():
        ip = limpiar_ip(campo.get())
        if not ip:
            messagebox.showwarning("Servidor", "Escribe la IP que te dio el administrador.")
            return
        if not consultar_servidor(ip, timeout=6):
            messagebox.showwarning(
                "Servidor",
                "Ese computador no respondió en el puerto 5000.\n\n"
                "Déjalo encendido y acepta el permiso del firewall. "
                "Si estás en la misma red, usa la IP local. "
                "Si el salón está en otra red, usa la IP pública.",
            )
            return
        resultado["ip"] = ip
        win.destroy()

    ctk.CTkButton(
        win, text="Vincular", command=aceptar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        width=200, height=40,
    ).pack(pady=(12, 0))
    campo.focus()
    win.mainloop()
    return resultado["ip"]


def url_panel():
    import urllib.request
    candidatos = [f"http://{SERVER_IP}:5000/", "http://127.0.0.1:5000/"]
    vistos = []
    for url in candidatos:
        if url in vistos:
            continue
        vistos.append(url)
        try:
            urllib.request.urlopen(url, timeout=2)
            return url
        except Exception:
            continue
    return vistos[-1]


def registrar_entrada_windows():
    if not getattr(sys, "frozen", False):
        return
    import winreg
    exe = sys.executable
    ruta = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SoporteTIC"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ruta) as clave:
        winreg.SetValueEx(clave, "DisplayName", 0, winreg.REG_SZ, "Soporte TIC")
        winreg.SetValueEx(clave, "Publisher", 0, winreg.REG_SZ, "AmbIenTIC CSF")
        winreg.SetValueEx(clave, "UninstallString", 0, winreg.REG_SZ, f'"{exe}" --desinstalar')
        winreg.SetValueEx(clave, "DisplayIcon", 0, winreg.REG_SZ, exe)
        winreg.SetValueEx(clave, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(clave, "NoRepair", 0, winreg.REG_DWORD, 1)


def contrasena_admin():
    from config import PIN_ADMIN
    return str(PIN_ADMIN)


def pedir_contrasena_admin():
    """El dashboard no abre hasta que esta contraseña coincida. El estudiante no pasa por aquí."""
    import customtkinter as ctk
    from tkinter import messagebox

    resultado = {"ok": False}
    win = ctk.CTk()
    win.title("Administrador")
    win.geometry("400x250")
    win.resizable(False, False)
    win.configure(fg_color="#071018")
    ctk.CTkLabel(
        win, text="Contraseña de administrador",
        font=ctk.CTkFont("Arial", 18, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 8))
    ctk.CTkLabel(
        win, text="Escríbela para continuar. Si no coincide, este equipo no entra.",
        text_color="#8ea89a", wraplength=340,
    ).pack()
    clave = ctk.CTkEntry(win, show="*", justify="center", width=180, height=40)
    clave.pack(pady=16)

    def aceptar():
        if clave.get().strip() == contrasena_admin():
            resultado["ok"] = True
            win.destroy()
        else:
            messagebox.showerror("Soporte TIC", "Contraseña incorrecta. El dashboard no se abre.")
            clave.delete(0, "end")

    ctk.CTkButton(
        win, text="Entrar al dashboard", command=aceptar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        width=180, height=40,
    ).pack()
    clave.focus()
    win.mainloop()
    return resultado["ok"]


def pedir_pin_desinstalar():
    import customtkinter as ctk
    from tkinter import messagebox
    from config import PIN_DESINSTALAR
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    aceptado = {"ok": False}
    win = ctk.CTk()
    win.title("Desinstalar Soporte TIC")
    win.geometry("400x250")
    win.resizable(False, False)
    win.configure(fg_color="#071018")
    ctk.CTkLabel(
        win, text="Desinstalar Soporte TIC",
        font=ctk.CTkFont("Arial", 18, "bold"), text_color="#edf6f1",
    ).pack(pady=(28, 8))
    ctk.CTkLabel(
        win, text="Escribe el PIN para quitar el programa de Windows.",
        text_color="#8ea89a",
    ).pack()
    pin = ctk.CTkEntry(win, show="*", justify="center", width=180, height=40)
    pin.pack(pady=16)

    def aceptar():
        if pin.get().strip() == str(PIN_DESINSTALAR):
            aceptado["ok"] = True
            win.destroy()
        else:
            messagebox.showerror("Soporte TIC", "PIN incorrecto. El programa sigue instalado.")

    ctk.CTkButton(
        win, text="Desinstalar", command=aceptar,
        fg_color="#1f9a4d", hover_color="#187a3e", text_color="#06210f",
        width=180, height=40,
    ).pack()
    pin.focus()
    win.mainloop()
    return aceptado["ok"]


if __name__ == "__main__":
    if "--servidor" in sys.argv:
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if raiz not in sys.path:
            sys.path.insert(0, raiz)
        import servidor_tic
        servidor_tic.arrancar()
        sys.exit(0)

    if "--desinstalar" in sys.argv:
        if pedir_pin_desinstalar() and getattr(sys, "frozen", False):
            from ui import quitar_instalacion
            quitar_instalacion()
        sys.exit(0)

    registrar_entrada_windows()
    config = pedir_configuracion_inicial()

    if config:
        if config["tipo"] == "servidor":
            if not config.get("clave_ok") and not pedir_contrasena_admin():
                sys.exit(0)
            if not dejar_este_equipo_como_servidor():
                sys.exit(0)
            registrar_arranque(True)
        elif config["tipo"] == "admin":
            if not config.get("clave_ok") and not pedir_contrasena_admin():
                sys.exit(0)
            servidor = limpiar_ip(config.get("servidor") or "")
            if not servidor or not consultar_servidor(servidor, timeout=5):
                nuevo = pedir_ip_servidor(
                    "El servidor no respondió. Escribe la IP del computador que queda prendido."
                    if servidor else ""
                )
                if nuevo:
                    servidor = nuevo
            if not servidor:
                sys.exit(0)
            guardar_configuracion_avanzada(config["tipo"], config.get("salon") or "ADMIN", servidor, manual=True)
            import webview
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
            webview.create_window(
                "Panel de Control - Soporte TIC",
                url=f"http://{servidor}:5000/",
                width=1200,
                height=700,
            )
            webview.start()
        else:
            servidor = limpiar_ip(config.get("servidor") or "")
            if not servidor or not consultar_servidor(servidor, timeout=5):
                nuevo = pedir_ip_servidor(
                    "El servidor no respondió. Escribe la IP que muestra el panel del otro computador."
                    if servidor else ""
                )
                if nuevo:
                    servidor = nuevo
            if not servidor:
                sys.exit(0)
            guardar_configuracion_avanzada(config["tipo"], config["salon"], servidor, manual=True)
            registrar_arranque_estudiante()
            print(f"Iniciando globo de Soporte TIC para el ambiente: {config['salon']}")
            AplicativoTICWidget(None, servidor, config["salon"])
