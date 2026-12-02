import io
import json
import os
import re
import secrets
import socket
import sys
import threading
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
import psycopg2

app = Flask(__name__)
CORS(app)  # El panel se abre desde otros equipos y habla con este servidor


def carpeta_panel():
    """El panel viaja dentro del aplicativo. En desarrollo está en cliente.tic."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    aqui = os.path.dirname(os.path.abspath(__file__))
    panel = os.path.join(aqui, "cliente.tic")
    if os.path.isfile(os.path.join(panel, "dashboard.html")):
        return panel
    return aqui


def carpeta_datos_servidor():
    """Excel de instructores. En el aplicativo se guarda donde sí se puede escribir."""
    if getattr(sys, "frozen", False):
        carpeta = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Soporte TIC Servidor", "datos")
    else:
        carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


CARPETA_PANEL = carpeta_panel()
CARPETA_DATOS = carpeta_datos_servidor()
ARCHIVO_INSTRUCTORES = os.path.join(CARPETA_DATOS, "instructores.xlsx")
ARCHIVO_INSTRUCTORES_JSON = os.path.join(CARPETA_DATOS, "instructores.json")


@app.route("/")
def panel():
    respuesta = send_from_directory(CARPETA_PANEL, "dashboard.html")
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


@app.route("/logo.png")
def logo_panel():
    return send_from_directory(CARPETA_PANEL, "logo.png")


def _es_red_local(direccion):
    host = str(direccion).split(":")[0].strip().lower()
    if host.startswith("10.") or host.startswith("192.168.") or host.startswith("169.254.") or host in ("localhost", "127.0.0.1", ""):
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


def _ips_de_este_equipo():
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


def _direccion_en_archivo():
    rutas = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "servidor.json"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Soporte TIC Servidor", "servidor.json"),
    ]
    for ruta in rutas:
        if not ruta or not os.path.isfile(ruta):
            continue
        try:
            with open(ruta, encoding="utf-8") as archivo:
                guardado = json.load(archivo)
        except Exception:
            continue
        direccion = str(guardado.get("direccion") or "").strip()
        if direccion:
            return direccion
    return ""


_ip_equipo = ""


def _buscar_ip_publica():
    global _ip_equipo
    if _ip_equipo and not _es_red_local(_ip_equipo):
        return
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            with urllib.request.urlopen(url, timeout=4) as respuesta:
                ip = respuesta.read().decode().strip()
        except Exception:
            continue
        if ip and not _es_red_local(ip):
            _ip_equipo = ip
            return


@app.route("/api/servidor")
def info_servidor():
    """El equipo servidor se anuncia con su IP y el puerto 5000, no con la red del salón."""
    guardada = _direccion_en_archivo()
    publica = _ip_equipo if _ip_equipo and not _es_red_local(_ip_equipo) else ""
    if not publica and guardada and not _es_red_local(guardada):
        publica = guardada
    locales = [ip for ip in _ips_de_este_equipo() if _es_red_local(ip)]
    return jsonify({
        "nombre": socket.gethostname(),
        "direccion": publica,
        "locales": locales,
        "puerto": 5000,
    })


@app.route("/descargar/servidor")
def descargar_servidor():
    """Paquete para el único computador que va a recibir los casos de los salones."""
    base = os.path.dirname(os.path.abspath(__file__))
    bat = (
        "@echo off\r\n"
        "cd /d \"%~dp0\"\r\n"
        "where py >nul 2>&1 && (\r\n"
        "  py -3 instalar_servidor.py\r\n"
        "  exit /b\r\n"
        ")\r\n"
        "python instalar_servidor.py\r\n"
        "if errorlevel 1 (\r\n"
        "  echo Instala Python en este computador y vuelve a abrir este archivo.\r\n"
        "  pause\r\n"
        ")\r\n"
    )
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.write(os.path.join(CARPETA_PANEL, "instalar_servidor.py"), "Servidor/instalar_servidor.py")
        for nombre in ("servidor_tic.py", "requirements.txt"):
            paquete.write(os.path.join(base, nombre), f"Servidor/{nombre}")
        for nombre in ("dashboard.html", "logo.png"):
            paquete.write(os.path.join(CARPETA_PANEL, nombre), f"Servidor/cliente.tic/{nombre}")
        paquete.writestr("Servidor/Abrir Servidor.bat", bat)
    memoria.seek(0)
    return send_file(
        memoria,
        as_attachment=True,
        download_name="Servidor.zip",
        mimetype="application/zip",
    )

def configuracion_base():
    """La contraseña vive solo en este computador, en servidor.json. Si no hay archivo, sigue la de desarrollo."""
    datos = {
        "dbname": "PROYECTO.TIC",
        "user": "postgres",
        "password": "101606",
        "host": "localhost",
        "port": "5432",
    }
    rutas = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "servidor.json"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Soporte TIC Servidor", "servidor.json"),
    ]
    for ruta in rutas:
        if not ruta or not os.path.isfile(ruta):
            continue
        try:
            with open(ruta, encoding="utf-8") as archivo:
                guardado = json.load(archivo)
        except Exception:
            continue
        if guardado.get("db_password"):
            datos["password"] = str(guardado["db_password"])
        break
    return datos


DB_CONFIG = configuracion_base()

def conectar_db():
    return psycopg2.connect(**configuracion_base())


TABLAS_COPIA = ("usuarios_tic", "categorias_tic", "tickets", "agenda_tecnicos")


def _valor_copia(valor):
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    return valor


def ruta_copia_base():
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(os.path.join(os.path.dirname(sys.executable), "base_tic.json"))
        candidatos.append(os.path.join(getattr(sys, "_MEIPASS", ""), "base_tic.json"))
    else:
        candidatos.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cliente.tic", "base_tic.json"))
    for ruta in candidatos:
        if ruta and os.path.isfile(ruta):
            return ruta
    return ""


def exportar_copia_base(destino):
    conexion = conectar_db()
    cursor = conexion.cursor()
    paquete = {}
    for tabla in TABLAS_COPIA:
        cursor.execute(f"SELECT * FROM {tabla} ORDER BY id")
        columnas = [d[0] for d in cursor.description]
        filas = []
        for fila in cursor.fetchall():
            filas.append({columna: _valor_copia(valor) for columna, valor in zip(columnas, fila)})
        paquete[tabla] = filas
    cursor.close()
    conexion.close()
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as archivo:
        json.dump(paquete, archivo, ensure_ascii=False)
    return destino


def importar_copia_si_vacia():
    """Si este computador todavía no tiene cuentas, carga la base que vino con el aplicativo."""
    ruta = ruta_copia_base()
    if not ruta:
        return False
    with open(ruta, encoding="utf-8") as archivo:
        paquete = json.load(archivo)
    if not paquete.get("usuarios_tic"):
        return False
    conexion = conectar_db()
    cursor = conexion.cursor()
    cursor.execute("SELECT COUNT(*) FROM usuarios_tic")
    if cursor.fetchone()[0]:
        cursor.close()
        conexion.close()
        return False
    for tabla in TABLAS_COPIA:
        filas = paquete.get(tabla) or []
        if not filas:
            continue
        columnas = list(filas[0].keys())
        nombres = ", ".join(columnas)
        marcas = ", ".join(["%s"] * len(columnas))
        cursor.executemany(
            f"INSERT INTO {tabla} ({nombres}) VALUES ({marcas})",
            [tuple(fila.get(columna) for columna in columnas) for fila in filas],
        )
        cursor.execute(
            f"SELECT setval(pg_get_serial_sequence('{tabla}', 'id'), COALESCE((SELECT MAX(id) FROM {tabla}), 1))"
        )
    conexion.commit()
    cursor.close()
    conexion.close()
    return True


def asegurar_esquema():
    conexion = conectar_db()
    cursor = conexion.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id SERIAL PRIMARY KEY,
            codigo_ticket VARCHAR(20) UNIQUE NOT NULL,
            nombre_usuario VARCHAR(100) NOT NULL,
            equipo_hostname VARCHAR(100) NOT NULL,
            direccion_ip VARCHAR(45),
            salon VARCHAR(50) DEFAULT 'Sin especificar',
            categoria VARCHAR(50) NOT NULL,
            prioridad VARCHAR(20) DEFAULT 'Media',
            descripcion TEXT NOT NULL,
            estado VARCHAR(30) DEFAULT 'Pendiente',
            tecnico_asignado VARCHAR(100),
            fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            fecha_aceptacion TIMESTAMP,
            fecha_cierre TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios_tic (
            id SERIAL PRIMARY KEY,
            nombre VARCHAR(100) NOT NULL,
            correo VARCHAR(150) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            rol VARCHAR(30) NOT NULL,
            estado VARCHAR(30) DEFAULT 'Activo',
            fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agenda_tecnicos (
            id SERIAL PRIMARY KEY,
            tecnico_id INTEGER REFERENCES usuarios_tic(id),
            dia_semana VARCHAR(20),
            hora_inicio VARCHAR(10),
            hora_fin VARCHAR(10),
            sede VARCHAR(100),
            descripcion TEXT,
            creado_por VARCHAR(100)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categorias_tic (
            id SERIAL PRIMARY KEY,
            nombre VARCHAR(100),
            icono_base64 TEXT,
            color_principal VARCHAR(20),
            color_fondo VARCHAR(20)
        )
    """)
    cursor.execute("ALTER TABLE tickets ALTER COLUMN codigo_ticket TYPE VARCHAR(40)")
    cursor.execute("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS fecha_aceptacion TIMESTAMP")
    cursor.execute("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS fecha_cierre TIMESTAMP")
    cursor.execute("""
        UPDATE tickets
        SET fecha_cierre = COALESCE(fecha_aceptacion, fecha_creacion)
        WHERE estado = 'Resuelto' AND fecha_cierre IS NULL
    """)
    conexion.commit()
    cursor.close()
    conexion.close()
    importar_copia_si_vacia()


@app.route("/api/tickets", methods=["POST"])
def recibir_ticket():
    data = request.get_json()
    usuario = data.get("usuario")
    hostname = data.get("hostname")
    ip = data.get("ip")
    salon = data.get("salon", "Sin especificar")
    categoria = data.get("categoria")
    descripcion = data.get("descripcion")

    if not usuario or not categoria:
        return jsonify({"error": "Faltan datos obligatorios (usuario o categoría)"}), 400

    codigo_ticket = f"TIC-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"

    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        query = """
            INSERT INTO tickets (codigo_ticket, nombre_usuario, equipo_hostname, direccion_ip, salon, categoria, descripcion, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'Pendiente')
        """
        cursor.execute(query, (codigo_ticket, usuario, hostname, ip, salon, str(categoria), descripcion))
        conexion.commit()
        cursor.close()
        conexion.close()

        print(f"[NUEVO CASO] Ticket {codigo_ticket} recibido de {usuario} ({hostname}) via {request.remote_addr}")
        return jsonify({"mensaje": "Ticket registrado con éxito", "ticket": codigo_ticket}), 201
    except Exception as e:
        print(f"[ERROR DB TICKETS]: {e}")
        return jsonify({"error": "Error interno al guardar en la base de datos"}), 500


@app.route("/api/categorias", methods=["GET"])
def obtener_categorias():
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("SELECT id, nombre, icono_base64, color_principal, color_fondo FROM categorias_tic ORDER BY id ASC;")
        filas = cursor.fetchall()
        
        categorias = []
        for fila in filas:
            categorias.append({
                "id": fila[0],
                "nombre": fila[1],
                "icono_base64": fila[2],
                "color": fila[3],
                "bg": "#f0fdf4",
                "circle_bg": fila[4]
            })
        cursor.close()
        conexion.close()
        return jsonify(categorias), 200
    except Exception as e:
        print(f"[ERROR DB CATEGORIAS]: {e}")
        return jsonify({"error": "No se pudieron obtener las categorías"}), 500


@app.route("/api/dashboard/stats", methods=["GET"])
def obtener_estadisticas():
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("SELECT COUNT(*) FROM tickets;")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado = 'Pendiente';")
        pendientes = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado = 'En Proceso';")
        en_proceso = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado = 'Resuelto';")
        resueltos = cursor.fetchone()[0]
        cursor.close()
        conexion.close()
        
        return jsonify({"total": total, "pendientes": pendientes, "en_proceso": en_proceso, "resueltos": resueltos}), 200
    except Exception as e:
        print(f"[ERROR STATS]: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/dashboard/tickets", methods=["GET"])
def obtener_tickets_dashboard():
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id, codigo_ticket, salon, categoria, descripcion, estado, 
                   COALESCE(tecnico_asignado, 'Sin asignar'), 
                   TO_CHAR(fecha_creacion, 'YYYY-MM-DD HH24:MI:SS'),
                   TO_CHAR(fecha_aceptacion, 'YYYY-MM-DD HH24:MI:SS'),
                   TO_CHAR(fecha_cierre, 'YYYY-MM-DD HH24:MI:SS'),
                   COALESCE(nombre_usuario, '')
            FROM tickets ORDER BY id DESC;
        """)
        filas = cursor.fetchall()
        
        tickets = []
        for f in filas:
            tickets.append({
                "id": f[0],
                "codigo": f[1],
                "salon": f[2],
                "categoria": f[3],
                "descripcion": f[4] if f[4] else "Sin descripción adicional",
                "estado": f[5],
                "tecnico": f[6],
                "fecha": f[7] if f[7] else "Reciente",
                "fecha_aceptacion": f[8],
                "fecha_cierre": f[9],
                "usuario": f[10]
            })
        cursor.close()
        conexion.close()
        return jsonify(tickets), 200
    except Exception as e:
        print(f"[ERROR DASHBOARD TICKETS]: {e}")
        return jsonify({"error": "No se pudieron obtener los tickets"}), 500


@app.route("/api/dashboard/tickets", methods=["DELETE"])
def eliminar_tickets():
    data = request.get_json() or {}
    ids = []
    for valor in data.get("ids") or []:
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            continue
        if numero > 0:
            ids.append(numero)
    if not ids:
        return jsonify({"error": "Elige al menos un caso."}), 400
    conexion = None
    cursor = None
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute("DELETE FROM tickets WHERE id = ANY(%s)", (ids,))
        borrados = cursor.rowcount
        conexion.commit()
        return jsonify({"borrados": borrados}), 200
    except Exception as e:
        print(f"[ERROR ELIMINAR TICKETS]: {e}")
        if conexion:
            conexion.rollback()
        return jsonify({"error": "No se pudieron eliminar los casos"}), 500
    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()


def _texto_excel(valor):
    texto = "" if valor is None else str(valor)
    limpio = []
    for caracter in texto:
        codigo = ord(caracter)
        if caracter in "\t\n\r" or codigo >= 32:
            limpio.append(caracter)
    return (
        "".join(limpio)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _celda_excel(ref, valor, negrita=False):
    estilo = ' s="1"' if negrita else ""
    return (
        f'<c r="{ref}" t="inlineStr"{estilo}>'
        f'<is><t xml:space="preserve">{_texto_excel(valor)}</t></is></c>'
    )


def _hoja_casos(filas):
    columnas = [
        "Técnico que atendió", "Código", "Salón", "Categoría", "Descripción",
        "Estado", "Creado", "Aceptado", "Cerrado",
    ]
    anchos = [28, 16, 14, 18, 48, 14, 22, 22, 22]
    letras = "ABCDEFGHI"
    filas_xml = []
    encabezado = "".join(
        _celda_excel(f"{letras[i]}1", columnas[i], True) for i in range(len(columnas))
    )
    filas_xml.append(f'<row r="1">{encabezado}</row>')
    for numero, fila in enumerate(filas, start=2):
        celdas = "".join(
            _celda_excel(f"{letras[i]}{numero}", fila[i]) for i in range(len(fila))
        )
        filas_xml.append(f'<row r="{numero}">{celdas}</row>')
    ultima = len(filas) + 1
    columnas_xml = "".join(
        f'<col min="{i}" max="{i}" width="{anchos[i - 1]}" customWidth="1"/>'
        for i in range(1, 10)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<dimension ref="A1:I{ultima}"/>
<cols>{columnas_xml}</cols>
<sheetData>
{"".join(filas_xml)}
</sheetData>
<autoFilter ref="A1:I{ultima}"/>
</worksheet>"""


def _libro_excel(hoja_xml):
    tipos = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
    libro = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="Casos" sheetId="1" r:id="rId1"/></sheets>
</workbook>"""
    libro_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""
    estilos = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2">
<font><sz val="11"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><name val="Calibri"/></font>
</fonts>
<fills count="2">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
</fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="2">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
</cellXfs>
</styleSheet>"""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", compression=zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("[Content_Types].xml", tipos)
        paquete.writestr("_rels/.rels", rels)
        paquete.writestr("xl/workbook.xml", libro)
        paquete.writestr("xl/_rels/workbook.xml.rels", libro_rels)
        paquete.writestr("xl/styles.xml", estilos)
        paquete.writestr("xl/worksheets/sheet1.xml", hoja_xml)
    memoria.seek(0)
    return memoria


def _casos_informe(estado):
    if estado not in ("Pendiente", "En Proceso", "Resuelto"):
        estado = "todos"
    conexion = conectar_db()
    cursor = conexion.cursor()
    consulta = """
        SELECT COALESCE(NULLIF(TRIM(tecnico_asignado), ''), 'Sin asignar'),
               codigo_ticket, salon, categoria,
               COALESCE(NULLIF(TRIM(descripcion), ''), 'Sin descripción adicional'),
               estado,
               COALESCE(TO_CHAR(fecha_creacion, 'YYYY-MM-DD HH24:MI'), ''),
               COALESCE(TO_CHAR(fecha_aceptacion, 'YYYY-MM-DD HH24:MI'), ''),
               COALESCE(TO_CHAR(fecha_cierre, 'YYYY-MM-DD HH24:MI'), '')
        FROM tickets
    """
    parametros = ()
    if estado != "todos":
        consulta += " WHERE estado = %s"
        parametros = (estado,)
    consulta += """
        ORDER BY COALESCE(NULLIF(TRIM(tecnico_asignado), ''), 'Sin asignar'),
                 fecha_creacion DESC NULLS LAST, id DESC
    """
    cursor.execute(consulta, parametros)
    filas = cursor.fetchall()
    cursor.close()
    conexion.close()
    return estado, filas


def _carpeta_descargas():
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        ) as clave:
            return winreg.QueryValueEx(clave, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
    except Exception:
        return os.path.join(os.path.expanduser("~"), "Downloads")


@app.route("/api/dashboard/informe.xlsx")
def descargar_informe_excel():
    """Un caso por fila, ordenado por el técnico que lo atendió. El PDF no usa esta ruta."""
    try:
        estado, filas = _casos_informe((request.args.get("estado") or "todos").strip())
    except Exception as e:
        print(f"[ERROR EXCEL]: {e}")
        return jsonify({"error": "No se pudo armar el Excel"}), 500

    nombre = f"informe-casos-{datetime.now():%Y-%m-%d}.xlsx"
    print(f"[EXCEL] {len(filas)} casos, filtro {estado}", flush=True)
    respuesta = send_file(
        _libro_excel(_hoja_casos(filas)),
        as_attachment=True,
        download_name=nombre,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


@app.route("/api/dashboard/guardar-excel")
def guardar_excel_en_equipo():
    """La ventana de la aplicación bloquea las descargas. Este camino guarda el archivo y lo abre."""
    try:
        estado, filas = _casos_informe((request.args.get("estado") or "todos").strip())
    except Exception as e:
        print(f"[ERROR EXCEL]: {e}")
        return jsonify({"error": "No se pudo armar el Excel"}), 500

    carpeta = _carpeta_descargas()
    os.makedirs(carpeta, exist_ok=True)
    nombre = f"informe-casos-{datetime.now():%Y-%m-%d-%H%M%S}.xlsx"
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "wb") as archivo:
        archivo.write(_libro_excel(_hoja_casos(filas)).getvalue())
    try:
        os.startfile(ruta)
    except Exception as e:
        print(f"[ERROR AL ABRIR EXCEL]: {e}")
        return jsonify({"error": f"Se guardó en {ruta}, pero no se pudo abrir."}), 500
    print(f"[EXCEL] guardado {ruta} ({len(filas)} casos)", flush=True)
    return jsonify({"ok": True, "ruta": ruta, "casos": len(filas)})


def respuesta_caso_ocupado(tecnico, estado):
    quien = (tecnico or "").strip() or "otro técnico"
    if estado == "Resuelto":
        texto = f"Este caso ya lo cerró {quien}."
    else:
        texto = f"Este caso ya lo tomó {quien}."
    return jsonify({
        "mensaje": texto,
        "tomado": True,
        "tecnico": quien,
        "estado": estado
    }), 200


@app.route("/api/dashboard/actualizar/<int:ticket_id>", methods=["PUT"])
def actualizar_ticket(ticket_id):
    data = request.get_json() or {}
    nuevo_estado = (data.get("estado") or "").strip()
    nuevo_tecnico = (data.get("tecnico") or "").strip()
    estado_visto = (data.get("estado_visto") or "").strip()
    if nuevo_estado not in ("Pendiente", "En Proceso", "Resuelto"):
        return jsonify({"error": "El estado no es válido"}), 400

    conexion = None
    cursor = None
    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute(
            """SELECT estado, COALESCE(tecnico_asignado, '')
               FROM tickets WHERE id = %s FOR UPDATE""",
            (ticket_id,)
        )
        actual = cursor.fetchone()
        if not actual:
            conexion.rollback()
            return jsonify({"error": "No se encontró el caso"}), 404

        estado_actual = actual[0]
        tecnico_actual = (actual[1] or "").strip()
        otro_tecnico = (
            tecnico_actual
            and nuevo_tecnico.lower() != tecnico_actual.lower()
        )
        if estado_actual == "Resuelto" or (estado_visto and estado_visto != estado_actual and otro_tecnico):
            conexion.rollback()
            return respuesta_caso_ocupado(tecnico_actual, estado_actual)
        if estado_actual != "Pendiente" and otro_tecnico and estado_visto != estado_actual:
            conexion.rollback()
            return respuesta_caso_ocupado(tecnico_actual, estado_actual)

        if nuevo_estado == "Resuelto" and estado_actual == "Pendiente":
            query = """
                UPDATE tickets
                SET estado = %s, tecnico_asignado = %s,
                    fecha_aceptacion = CURRENT_TIMESTAMP,
                    fecha_cierre = CURRENT_TIMESTAMP
                WHERE id = %s AND estado = 'Pendiente'
            """
        elif nuevo_estado == "Resuelto":
            query = """
                UPDATE tickets
                SET estado = %s, tecnico_asignado = %s, fecha_cierre = CURRENT_TIMESTAMP
                WHERE id = %s AND estado <> 'Resuelto'
            """
        elif estado_actual == "Pendiente" and nuevo_estado == "En Proceso":
            query = """
                UPDATE tickets
                SET estado = %s, tecnico_asignado = %s, fecha_aceptacion = CURRENT_TIMESTAMP
                WHERE id = %s AND estado = 'Pendiente'
            """
        else:
            query = """
                UPDATE tickets
                SET estado = %s, tecnico_asignado = %s
                WHERE id = %s AND estado <> 'Resuelto'
            """
        cursor.execute(query, (nuevo_estado, nuevo_tecnico, ticket_id))
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT estado, COALESCE(tecnico_asignado, '') FROM tickets WHERE id = %s",
                (ticket_id,)
            )
            ocupado = cursor.fetchone()
            conexion.rollback()
            if not ocupado:
                return jsonify({"error": "No se encontró el caso"}), 404
            return respuesta_caso_ocupado(ocupado[1], ocupado[0])
        conexion.commit()
        return jsonify({
            "mensaje": "Ticket actualizado con éxito",
            "tomado": False,
            "tecnico": nuevo_tecnico,
            "estado": nuevo_estado
        }), 200
    except Exception as e:
        print(f"[ERROR ACTUALIZAR TICKET]: {e}")
        if conexion:
            conexion.rollback()
        return jsonify({"error": "No se pudo actualizar el ticket"}), 500
    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()


@app.route("/api/auth/login", methods=["POST"])
def login_usuario():
    data = request.get_json() or {}
    correo = (data.get("correo") or "").strip().lower()
    password = (data.get("password") or "").strip()

    try:
        conexion = conectar_db()
        cursor = conexion.cursor()
        cursor.execute(
            """SELECT id, nombre, rol, password_hash, COALESCE(estado, 'Activo')
               FROM usuarios_tic
               WHERE lower(btrim(correo)) = %s""",
            (correo,)
        )
        usuario = cursor.fetchone()
        cursor.close()
        conexion.close()

        if not usuario:
            return jsonify({"exito": False, "error": "No hay una cuenta con ese correo"}), 401

        if (usuario[4] or "").strip().lower() == "inactivo":
            return jsonify({"exito": False, "error": "Esta cuenta está inactiva"}), 401

        if (usuario[3] or "").strip() == password:
            return jsonify({
                "exito": True,
                "id": usuario[0],
                "nombre": usuario[1],
                "rol": usuario[2]
            }), 200
        else:
            return jsonify({"exito": False, "error": "La contraseña no coincide"}), 401
    except Exception as e:
        print(f"[ERROR LOGIN]: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/tecnicos", methods=["GET", "POST"])
def gestionar_tecnicos():
    conexion = conectar_db()
    cursor = conexion.cursor()

    if request.method == "POST":
        data = request.get_json() or {}
        nombre = (data.get("nombre") or "").strip()
        correo = (data.get("correo") or "").strip().lower()
        password = (data.get("password") or "").strip()

        try:
            cursor.execute(
                "INSERT INTO usuarios_tic (nombre, correo, password_hash, rol) VALUES (%s, %s, %s, 'tecnico')",
                (nombre, correo, password)
            )
            conexion.commit()
            cursor.close()
            conexion.close()
            return jsonify({"mensaje": "Técnico agregado con éxito"}), 201
        except Exception as e:
            conexion.rollback()
            cursor.close()
            conexion.close()
            return jsonify({"error": "El correo ya está registrado o faltan datos"}), 400

    elif request.method == "GET":
        cursor.execute("SELECT id, nombre, correo, rol, estado FROM usuarios_tic ORDER BY id ASC;")
        filas = cursor.fetchall()
        tecnicos = [{"id": f[0], "nombre": f[1], "correo": f[2], "rol": f[3], "estado": f[4]} for f in filas]
        cursor.close()
        conexion.close()
        return jsonify(tecnicos), 200


@app.route("/api/admin/tecnicos/<int:usuario_id>", methods=["PUT"])
def editar_perfil(usuario_id):
    data = request.get_json() or {}
    nombre = (data.get("nombre") or "").strip()
    correo = (data.get("correo") or "").strip().lower()
    password = (data.get("password") or "").strip()
    estado = (data.get("estado") or "Activo").strip()
    if estado not in ("Activo", "Inactivo"):
        return jsonify({"error": "El estado debe ser Activo o Inactivo"}), 400
    if not nombre or not correo:
        return jsonify({"error": "Nombre y correo son obligatorios"}), 400

    conexion = conectar_db()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT id, nombre FROM usuarios_tic WHERE id = %s", (usuario_id,))
        actual = cursor.fetchone()
        if not actual:
            cursor.close()
            conexion.close()
            return jsonify({"error": "No se encontró ese perfil"}), 404

        if password:
            cursor.execute(
                """UPDATE usuarios_tic
                   SET nombre = %s, correo = %s, password_hash = %s, estado = %s
                   WHERE id = %s""",
                (nombre, correo, password, estado, usuario_id)
            )
        else:
            cursor.execute(
                """UPDATE usuarios_tic
                   SET nombre = %s, correo = %s, estado = %s
                   WHERE id = %s""",
                (nombre, correo, estado, usuario_id)
            )
        if actual[1] != nombre:
            cursor.execute(
                "UPDATE tickets SET tecnico_asignado = %s WHERE tecnico_asignado = %s",
                (nombre, actual[1])
            )
        conexion.commit()
        cursor.close()
        conexion.close()
        return jsonify({
            "mensaje": "Perfil actualizado",
            "id": usuario_id,
            "nombre": nombre,
            "correo": correo,
            "estado": estado
        }), 200
    except Exception as e:
        print(f"[ERROR EDITAR PERFIL]: {e}")
        conexion.rollback()
        cursor.close()
        conexion.close()
        return jsonify({"error": "El correo ya está registrado o no se pudo guardar"}), 400


@app.route("/api/admin/agenda", methods=["GET", "POST", "PUT"])
def gestionar_agenda():
    conexion = conectar_db()
    cursor = conexion.cursor()

    if request.method == "PUT":
        data = request.get_json() or {}
        dias = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
        tecnico_id = data.get("tecnico_id")
        dia = (data.get("dia") or "").strip()
        inicio = (data.get("hora_inicio") or "").strip()
        fin = (data.get("hora_fin") or "").strip()
        sede = data.get("sede") if data.get("sede") in ("Principal", "Salitre") else "Principal"
        if not tecnico_id or dia not in dias:
            cursor.close()
            conexion.close()
            return jsonify({"error": "Falta el técnico o el día"}), 400
        try:
            cursor.execute(
                "DELETE FROM agenda_tecnicos WHERE tecnico_id = %s AND dia_semana = %s",
                (tecnico_id, dia),
            )
            if inicio and fin:
                cursor.execute(
                    """INSERT INTO agenda_tecnicos
                       (tecnico_id, dia_semana, hora_inicio, hora_fin, sede, descripcion, creado_por)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (tecnico_id, dia, inicio, fin, sede, "", data.get("creado_por") or "Super Admin"),
                )
            conexion.commit()
            cursor.close()
            conexion.close()
            return jsonify({"ok": True}), 200
        except Exception as e:
            print(f"[ERROR AGENDA PUT]: {e}")
            conexion.rollback()
            cursor.close()
            conexion.close()
            return jsonify({"error": "No se pudo guardar el horario"}), 400

    if request.method == "POST":
        data = request.get_json()
        try:
            cursor.execute(
                """INSERT INTO agenda_tecnicos (tecnico_id, dia_semana, hora_inicio, hora_fin, sede, descripcion, creado_por)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (data.get("tecnico_id"), data.get("dia"), data.get("hora_inicio"), 
                 data.get("hora_fin"), data.get("sede", "Principal"), 
                 data.get("descripcion"), data.get("creado_por", "Super Admin"))
            )
            conexion.commit()
            cursor.close()
            conexion.close()
            return jsonify({"mensaje": "Turno diario registrado correctamente"}), 201
        except Exception as e:
            print(f"[ERROR AGENDA POST]: {e}")
            conexion.rollback()
            cursor.close()
            conexion.close()
            return jsonify({"error": str(e)}), 400

    elif request.method == "GET":
        cursor.execute("""
            SELECT a.id, u.nombre, a.dia_semana, a.hora_inicio, a.hora_fin, 
                   COALESCE(a.sede, 'Principal'), a.descripcion, a.tecnico_id
            FROM agenda_tecnicos a
            JOIN usuarios_tic u ON a.tecnico_id = u.id
            ORDER BY a.id DESC;
        """)
        filas = cursor.fetchall()
        agenda = [{
            "id": f[0], "tecnico": f[1], "dia": f[2], "inicio": str(f[3] or ""),
            "fin": str(f[4] or ""), "sede": f[5], "descripcion": f[6],
            "tecnico_id": f[7]
        } for f in filas]
        cursor.close()
        conexion.close()
        return jsonify(agenda), 200


_NS_XLSX = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_DIAS_HORARIO = (
    ("lunes", "Lunes"),
    ("martes", "Martes"),
    ("miercoles", "Miércoles"),
    ("jueves", "Jueves"),
    ("viernes", "Viernes"),
    ("sabado", "Sábado"),
    ("domingo", "Domingo"),
)
_DIAS_CORTOS = {
    "lun": "Lunes", "mar": "Martes", "mie": "Miércoles", "jue": "Jueves",
    "vie": "Viernes", "sab": "Sábado", "dom": "Domingo",
}


def _sin_tilde(texto):
    cambio = str.maketrans("áéíóúüñ", "aeiouun")
    return str(texto or "").strip().lower().translate(cambio)


def _dia_de_encabezado(texto):
    limpio = re.sub(r"[^a-z]", "", _sin_tilde(texto))
    for clave, nombre in _DIAS_HORARIO:
        if limpio == clave or limpio.startswith(clave):
            return nombre
    return _DIAS_CORTOS.get(limpio, "")


def _es_columna_ambiente(texto):
    limpio = _sin_tilde(texto)
    return any(pista in limpio for pista in ("ambiente", "salon", "aula", "lugar"))


def _es_columna_instructor(texto):
    limpio = _sin_tilde(texto)
    return any(pista in limpio for pista in (
        "instructor", "docente", "formador", "nombre completo", "nombres completo", "nombres"
    ))


def _es_columna_dia(texto):
    limpio = re.sub(r"[^a-z ]", "", _sin_tilde(texto)).strip()
    return limpio in ("dia", "dias")


def _nombre_en_celda(texto):
    partes = []
    for linea in re.split(r"[\n\r;]+", str(texto or "")):
        linea = re.sub(r"\s+", " ", linea).strip(" -/")
        linea = re.sub(r"^\d{1,2}[:.]\d{2}\s*[-a]\s*\d{1,2}[:.]\d{2}\s*", "", linea, flags=re.I).strip(" -")
        if re.search(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ]{3,}", linea):
            partes.append(linea)
    vistos = []
    for parte in partes:
        if parte not in vistos and _sin_tilde(parte) not in ("instructor", "docente", "nombre", "nombres"):
            vistos.append(parte)
    return " / ".join(vistos)


def _coord_xlsx(ref):
    letras = "".join(c for c in ref if c.isalpha())
    numeros = "".join(c for c in ref if c.isdigit())
    columna = 0
    for letra in letras:
        columna = columna * 26 + (ord(letra.upper()) - 64)
    return int(numeros or 0), columna


def _texto_nodo(nodo):
    if nodo is None:
        return ""
    return "".join((item.text or "") for item in nodo.findall(".//m:t", _NS_XLSX))


def _hojas_xlsx(contenido):
    hojas = []
    with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
        compartidas = []
        if "xl/sharedStrings.xml" in libro.namelist():
            raiz = ET.fromstring(libro.read("xl/sharedStrings.xml"))
            for item in raiz.findall("m:si", _NS_XLSX):
                compartidas.append(_texto_nodo(item))
        nombres = sorted(
            nombre for nombre in libro.namelist()
            if nombre.startswith("xl/worksheets/sheet") and nombre.endswith(".xml")
        )
        for nombre in nombres:
            raiz = ET.fromstring(libro.read(nombre))
            celdas = {}
            for celda in raiz.findall(".//m:sheetData/m:row/m:c", _NS_XLSX):
                ref = celda.attrib.get("r")
                if not ref:
                    continue
                tipo = celda.attrib.get("t")
                if tipo == "inlineStr":
                    valor = _texto_nodo(celda.find("m:is", _NS_XLSX))
                else:
                    nodo = celda.find("m:v", _NS_XLSX)
                    valor = (nodo.text or "") if nodo is not None else ""
                    if tipo == "s" and valor.isdigit() and int(valor) < len(compartidas):
                        valor = compartidas[int(valor)]
                celdas[_coord_xlsx(ref)] = str(valor).strip()
            for fusion in raiz.findall(".//m:mergeCell", _NS_XLSX):
                rango = fusion.attrib.get("ref", "")
                if ":" not in rango:
                    continue
                inicio, fin = rango.split(":")
                fila_a, col_a = _coord_xlsx(inicio)
                fila_b, col_b = _coord_xlsx(fin)
                valor = celdas.get((fila_a, col_a), "")
                if not valor:
                    continue
                for fila in range(fila_a, fila_b + 1):
                    for col in range(col_a, col_b + 1):
                        celdas.setdefault((fila, col), valor)
            if not celdas:
                continue
            max_fila = max(fila for fila, _col in celdas)
            max_col = max(col for _fila, col in celdas)
            tabla = [
                [celdas.get((fila, col), "") for col in range(1, max_col + 1)]
                for fila in range(1, max_fila + 1)
            ]
            hojas.append(tabla)
    return hojas


def _unir_horario(destino, ambiente, dias):
    clave = _sin_tilde(ambiente)
    if not clave:
        return
    actual = next((fila for fila in destino if _sin_tilde(fila["ambiente"]) == clave), None)
    if actual is None:
        destino.append({"ambiente": ambiente.strip(), "dias": {dia: "" for _clave, dia in _DIAS_HORARIO}})
        actual = destino[-1]
    for dia, nombre in dias.items():
        if not nombre:
            continue
        previo = actual["dias"].get(dia, "")
        if not previo:
            actual["dias"][dia] = nombre
        elif nombre not in previo.split(" / "):
            actual["dias"][dia] = f"{previo} / {nombre}"


def _horario_de_tabla(tabla):
    resultado = []
    limite = min(len(tabla), 25)
    for indice, fila in enumerate(tabla[:limite]):
        dias = {}
        ambiente_col = None
        instructor_col = None
        dia_col = None
        for col, texto in enumerate(fila):
            dia = _dia_de_encabezado(texto)
            if dia:
                dias[col] = dia
            elif _es_columna_ambiente(texto):
                ambiente_col = col
            elif _es_columna_dia(texto):
                dia_col = col
            elif _es_columna_instructor(texto):
                instructor_col = col
        if len(dias) >= 2:
            if ambiente_col is None:
                candidatos = [col for col in range(len(fila)) if col not in dias]
                ambiente_col = candidatos[0] if candidatos else None
            if ambiente_col is None:
                continue
            for datos in tabla[indice + 1:]:
                if ambiente_col >= len(datos):
                    continue
                ambiente = str(datos[ambiente_col] or "").strip()
                if not ambiente or _es_columna_ambiente(ambiente) or _dia_de_encabezado(ambiente):
                    continue
                mapa = {}
                for col, dia in dias.items():
                    if col < len(datos):
                        mapa[dia] = _nombre_en_celda(datos[col])
                if any(mapa.values()):
                    _unir_horario(resultado, ambiente, mapa)
            if resultado:
                return resultado
            continue
        if ambiente_col is not None and instructor_col is not None and dia_col is not None:
            for datos in tabla[indice + 1:]:
                if max(ambiente_col, instructor_col, dia_col) >= len(datos):
                    continue
                ambiente = str(datos[ambiente_col] or "").strip()
                dia = _dia_de_encabezado(datos[dia_col])
                nombre = _nombre_en_celda(datos[instructor_col])
                if ambiente and dia and nombre:
                    _unir_horario(resultado, ambiente, {dia: nombre})
            if resultado:
                return resultado
    return resultado


def _anio_del_archivo(nombre):
    hallado = re.search(r"(20\d{2})", nombre or "")
    return int(hallado.group(1)) if hallado else datetime.now().year


def _celdas_xlsx(contenido, max_col=220):
    hojas = []
    with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
        compartidas = []
        if "xl/sharedStrings.xml" in libro.namelist():
            raiz = ET.fromstring(libro.read("xl/sharedStrings.xml"))
            for item in raiz.findall("m:si", _NS_XLSX):
                compartidas.append(_texto_nodo(item))
        hojas_xml = sorted(
            nombre for nombre in libro.namelist()
            if nombre.startswith("xl/worksheets/sheet") and nombre.endswith(".xml")
        )
        for nombre in hojas_xml:
            raiz = ET.fromstring(libro.read(nombre))
            celdas = {}
            for celda in raiz.findall(".//m:sheetData/m:row/m:c", _NS_XLSX):
                ref = celda.attrib.get("r")
                if not ref:
                    continue
                fila, col = _coord_xlsx(ref)
                if col < 1 or col > max_col or fila < 1:
                    continue
                tipo = celda.attrib.get("t")
                if tipo == "inlineStr":
                    valor = _texto_nodo(celda.find("m:is", _NS_XLSX))
                else:
                    nodo = celda.find("m:v", _NS_XLSX)
                    valor = (nodo.text or "") if nodo is not None else ""
                    if tipo == "s" and valor.isdigit() and int(valor) < len(compartidas):
                        valor = compartidas[int(valor)]
                celdas[(fila, col)] = str(valor).strip()
            hojas.append(celdas)
    return hojas


_MESES_PROGRAMA = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9,
    "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def _programacion_de_celdas(celdas, anio):
    por_fila = {}
    for (fila, col), valor in celdas.items():
        por_fila.setdefault(fila, {})[col] = valor
    encabezado = None
    for fila in sorted(por_fila)[:25]:
        textos = {col: _sin_tilde(valor) for col, valor in por_fila[fila].items()}
        if not any(valor == "ambiente" for valor in textos.values()):
            continue
        if not any("instructor" in valor for valor in textos.values()):
            continue
        ambiente_col = next(col for col, valor in textos.items() if valor == "ambiente")
        instructor_col = next(col for col, valor in textos.items() if "instructor" in valor)
        hora_col = next((col for col, valor in textos.items() if valor == "hora"), None)
        encabezado = (fila, ambiente_col, instructor_col, hora_col)
        break
    if not encabezado:
        return []
    fila_enc, ambiente_col, instructor_col, hora_col = encabezado
    fila_mes = None
    mejor = 0
    for fila, columnas in por_fila.items():
        if fila >= fila_enc:
            continue
        cantidad = sum(1 for valor in columnas.values() if _sin_tilde(valor) in _MESES_PROGRAMA)
        if cantidad > mejor:
            mejor = cantidad
            fila_mes = fila
    mes_por_col = {}
    mes_actual = None
    if fila_mes is not None:
        for col in range(1, 221):
            nombre = _sin_tilde(por_fila.get(fila_mes, {}).get(col, ""))
            if nombre in _MESES_PROGRAMA:
                mes_actual = _MESES_PROGRAMA[nombre]
            if mes_actual:
                mes_por_col[col] = mes_actual
    fechas = {}
    limite = max(ambiente_col, instructor_col, hora_col or 0)
    for col, valor in por_fila.get(fila_enc, {}).items():
        if col <= limite or not str(valor).isdigit() or col not in mes_por_col:
            continue
        dia = int(valor)
        if not 1 <= dia <= 31:
            continue
        try:
            datetime(anio, mes_por_col[col], dia)
        except ValueError:
            continue
        fechas[col] = f"{anio:04d}-{mes_por_col[col]:02d}-{dia:02d}"
    if not fechas:
        return []
    grupos = {}
    for fila in sorted(por_fila):
        if fila <= fila_enc:
            continue
        columnas = por_fila[fila]
        ambiente = str(columnas.get(ambiente_col, "")).strip()
        instructor = _nombre_en_celda(columnas.get(instructor_col, ""))
        hora = str(columnas.get(hora_col, "")).strip() if hora_col else ""
        if not ambiente or not instructor or _sin_tilde(ambiente) == "ambiente":
            continue
        for col, fecha in fechas.items():
            if not str(columnas.get(col, "")).strip():
                continue
            grupos.setdefault((ambiente, instructor, hora), set()).add(fecha)
    filas = []
    for (ambiente, instructor, hora), dias in grupos.items():
        filas.append({
            "ambiente": ambiente,
            "instructor": instructor,
            "hora": hora,
            "fechas": sorted(dias),
        })
    filas.sort(key=lambda fila: (_sin_tilde(fila["ambiente"]), fila["hora"], _sin_tilde(fila["instructor"])))
    return filas


def _programacion_desde_xlsx(contenido, anio):
    mejor = []
    for celdas in _celdas_xlsx(contenido):
        filas = _programacion_de_celdas(celdas, anio)
        if len(filas) > len(mejor):
            mejor = filas
    return mejor


def _horario_desde_xlsx(contenido, nombre=""):
    anio = _anio_del_archivo(nombre)
    programacion = _programacion_desde_xlsx(contenido, anio)
    if programacion:
        fechas = [fecha for fila in programacion for fecha in fila["fechas"]]
        return {
            "formato": "programacion",
            "desde": min(fechas) if fechas else "",
            "hasta": max(fechas) if fechas else "",
            "filas": programacion,
        }
    filas = []
    for tabla in _hojas_xlsx(contenido):
        for fila in _horario_de_tabla(tabla):
            _unir_horario(filas, fila["ambiente"], fila["dias"])
    return {
        "formato": "semana",
        "desde": "",
        "hasta": "",
        "filas": [fila for fila in filas if any(fila["dias"].values())],
    }


def _leer_instructores():
    if not os.path.exists(ARCHIVO_INSTRUCTORES_JSON):
        return {"nombre": "", "actualizado": "", "filas": []}
    try:
        with open(ARCHIVO_INSTRUCTORES_JSON, encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, json.JSONDecodeError):
        return {"nombre": "", "actualizado": "", "filas": []}
    datos.setdefault("filas", [])
    return datos


@app.route("/api/admin/instructores", methods=["GET", "POST"])
def gestionar_instructores():
    if request.method == "GET":
        return jsonify(_leer_instructores()), 200

    archivo = request.files.get("archivo")
    if archivo is None or not archivo.filename:
        return jsonify({"error": "Elige el Excel del horario de instructores."}), 400
    if not archivo.filename.lower().endswith(".xlsx"):
        return jsonify({"error": "El horario tiene que ser un Excel .xlsx."}), 400
    contenido = archivo.read()
    if not contenido or len(contenido) > 8 * 1024 * 1024:
        return jsonify({"error": "El archivo está vacío o pesa más de 8 MB."}), 400
    if contenido[:2] != b"PK":
        return jsonify({"error": "Ese archivo no es un Excel .xlsx válido."}), 400
    try:
        leido = _horario_desde_xlsx(contenido, archivo.filename)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError):
        return jsonify({"error": "No pude leer ese Excel. Revisa que sea la programación del trimestre."}), 400
    if not leido["filas"]:
        return jsonify({
            "error": "No encontré la programación. La hoja tiene que traer ambiente, instructor y los días del mes marcados."
        }), 400
    os.makedirs(CARPETA_DATOS, exist_ok=True)
    with open(ARCHIVO_INSTRUCTORES, "wb") as destino:
        destino.write(contenido)
    datos = {
        "nombre": os.path.basename(archivo.filename),
        "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "formato": leido["formato"],
        "desde": leido["desde"],
        "hasta": leido["hasta"],
        "filas": leido["filas"],
    }
    with open(ARCHIVO_INSTRUCTORES_JSON, "w", encoding="utf-8") as destino:
        json.dump(datos, destino, ensure_ascii=False)
    return jsonify(datos), 200


def _abrir_puerto_firewall():
    try:
        aqui = os.path.dirname(os.path.abspath(__file__))
        for candidato in (aqui, os.path.join(aqui, "cliente.tic")):
            if os.path.isfile(os.path.join(candidato, "instalar_servidor.py")) and candidato not in sys.path:
                sys.path.insert(0, candidato)
        from instalar_servidor import abrir_puerto
        if abrir_puerto():
            print("Puerto 5000 abierto para los otros computadores.", flush=True)
        else:
            print("El firewall sigue cerrado en el puerto 5000. El otro computador no va a poder mandar casos.", flush=True)
    except Exception as error:
        print(f"No se pudo abrir el puerto 5000: {error}", flush=True)


def arrancar():
    print("Preparando la base de datos...", flush=True)
    asegurar_esquema()
    _abrir_puerto_firewall()
    threading.Thread(target=_buscar_ip_publica, daemon=True).start()
    print("Servidor listo en http://127.0.0.1:5000/  (escucha en todas las redes, puerto 5000)", flush=True)
    print("Deja esta ventana abierta. Si la cierras, el servidor se apaga.", flush=True)
    try:
        from waitress import serve
        serve(
            app,
            host="0.0.0.0",
            port=5000,
            threads=64,
            connection_limit=2000,
            backlog=1024,
            channel_timeout=30,
        )
    except OSError:
        print("El puerto 5000 ya está en uso. El servidor ya estaba encendido.", flush=True)
    except ImportError:
        app.run(host="0.0.0.0", port=5000, threaded=True)


if __name__ == "__main__":
    arrancar()