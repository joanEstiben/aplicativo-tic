import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox


def carpeta_instalador():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def carpeta_aplicacion():
    return os.path.join(carpeta_instalador(), "aplicacion")


def instalar():
    origen = carpeta_aplicacion()
    exe_origen = os.path.join(origen, "AplicativoTIC.exe")
    if not os.path.isfile(exe_origen):
        raise FileNotFoundError(
            "No está la carpeta aplicacion junto a este instalador. "
            "Copia toda la carpeta de la USB, no solo el ejecutable."
        )

    destino = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Soporte TIC")
    if os.path.isdir(destino):
        shutil.rmtree(destino)
    shutil.copytree(origen, destino)

    exe = os.path.join(destino, "AplicativoTIC.exe")
    escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
    if not os.path.isdir(escritorio):
        escritorio = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
    acceso = os.path.join(escritorio, "Soporte TIC.lnk")
    crear_acceso(acceso, exe, destino)
    registrar_en_windows(exe)
    return destino, exe


def registrar_en_windows(exe):
    import winreg
    ruta = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SoporteTIC"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ruta) as clave:
        winreg.SetValueEx(clave, "DisplayName", 0, winreg.REG_SZ, "Soporte TIC")
        winreg.SetValueEx(clave, "Publisher", 0, winreg.REG_SZ, "AmbIenTIC CSF")
        winreg.SetValueEx(clave, "UninstallString", 0, winreg.REG_SZ, f'"{exe}" --desinstalar')
        winreg.SetValueEx(clave, "DisplayIcon", 0, winreg.REG_SZ, exe)
        winreg.SetValueEx(clave, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(clave, "NoRepair", 0, winreg.REG_DWORD, 1)


def crear_acceso(acceso, exe, carpeta):
    acceso = acceso.replace("'", "''")
    exe = exe.replace("'", "''")
    carpeta = carpeta.replace("'", "''")
    comando = (
        "$w = New-Object -ComObject WScript.Shell; "
        f"$s = $w.CreateShortcut('{acceso}'); "
        f"$s.TargetPath = '{exe}'; "
        f"$s.WorkingDirectory = '{carpeta}'; "
        "$s.Description = 'Soporte TIC'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", comando],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main():
    ventana = tk.Tk()
    ventana.title("Instalar Soporte TIC")
    ventana.geometry("460x280")
    ventana.resizable(False, False)
    ventana.configure(bg="#071018")

    tk.Label(
        ventana, text="Soporte TIC", bg="#071018", fg="#edf6f1",
        font=("Segoe UI", 20, "bold"),
    ).pack(pady=(28, 6))
    tk.Label(
        ventana,
        text="Instala el aplicativo en este equipo y deja\nun acceso en el escritorio.",
        bg="#071018", fg="#8ea89a", font=("Segoe UI", 11), justify="center",
    ).pack(pady=(0, 18))

    estado = tk.Label(ventana, text="", bg="#071018", fg="#8eeeb4", font=("Segoe UI", 10))
    estado.pack(pady=(0, 8))

    def al_instalar():
        boton.configure(state="disabled")
        estado.configure(text="Instalando...")
        ventana.update()
        try:
            destino, exe = instalar()
        except Exception as error:
            boton.configure(state="normal")
            estado.configure(text="")
            messagebox.showerror("No se pudo instalar", str(error))
            return
        estado.configure(text="Listo. El acceso quedó en el escritorio.")
        if messagebox.askyesno("Soporte TIC", "Instalación lista.\n\n¿Abrir el aplicativo ahora?"):
            subprocess.Popen([exe], cwd=destino)
        ventana.destroy()

    boton = tk.Button(
        ventana, text="Instalar", command=al_instalar,
        bg="#1f9a4d", fg="#06210f", activebackground="#187a3e",
        font=("Segoe UI", 12, "bold"), relief="flat", padx=18, pady=8,
    )
    boton.pack()
    ventana.mainloop()


if __name__ == "__main__":
    main()
