import ctypes
import glob
import json
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from icoextract import IconExtractor
from PIL import Image, ImageOps, ImageTk

AUTOR = ""  # escribe tu nombre entre las comillas si quieres que aparezca

NOMBRES = ["sm64coopdx", "sm64ex", "dolphin", "cemu", "citra", "azahar", "lime3ds",
           "melonds", "desmume", "retroarch", "fceux", "nestopia", "snes9x",
           "project64", "mgba", "visualboy", "emulationstation", "bluestacks",
           "ldplayer", "emulador",
           "steam", "epic games", "minecraft", "roblox"]

USUARIO = os.path.expanduser("~")
CONFIG = os.path.join(USUARIO, "4ds_config.json")
CARPETAS = [
    os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu"),
    os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu"),
    os.path.expandvars(r"%PUBLIC%\Desktop"),
    os.path.join(USUARIO, "Desktop"),
    os.path.join(USUARIO, "OneDrive", "Escritorio"),
    os.path.join(USUARIO, "Downloads"),
]
ANCHO, ALTO = 800, 480

datos = {"fondo": "", "manuales": [], "musica": "", "volumen": 50}
try:
    with open(CONFIG, encoding="utf-8") as f:
        datos.update(json.load(f))
except (OSError, ValueError):
    pass


def recurso(nombre):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nombre)


def guardar():
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(datos, f)


def carpeta_steam():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as clave:
            return os.path.normpath(winreg.QueryValueEx(clave, "SteamPath")[0])
    except (ImportError, OSError):
        return ""


def leer(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def juegos_steam():
    """Juegos de Steam instalados, en todos los discos que use Steam."""
    steam = carpeta_steam()
    if not steam:
        return {}
    bibliotecas = [steam]
    texto = leer(os.path.join(steam, "steamapps", "libraryfolders.vdf"))
    for ruta in re.findall(r'"path"\s+"([^"]+)"', texto):
        bibliotecas.append(os.path.normpath(ruta.replace("\\\\", "\\")))
    juegos = {}
    for biblioteca in bibliotecas:
        patron = os.path.join(glob.escape(biblioteca), "steamapps", "appmanifest_*.acf")
        for manifiesto in glob.glob(patron):
            texto = leer(manifiesto)
            numero = re.search(r'"appid"\s+"(\d+)"', texto)
            nombre = re.search(r'"name"\s+"([^"]+)"', texto)
            if not numero or not nombre:
                continue
            if nombre[1].startswith(("Steamworks", "Proton", "Steam Linux")):
                continue
            juegos[nombre[1]] = "steam://rungameid/" + numero[1]
    return juegos


def imagen_steam(numero):
    """Portada que Steam ya tiene guardada en el PC."""
    cache = os.path.join(glob.escape(carpeta_steam()), "appcache", "librarycache")
    for nombre in ("library_600x900.jpg", "library_header.jpg", "header.jpg"):
        encontradas = (glob.glob(os.path.join(cache, numero, "**", nombre), recursive=True)
                       + glob.glob(os.path.join(cache, f"{numero}_{nombre}")))
        if encontradas:
            return encontradas[0]
    return ""


def detectar():
    encontrados = {}
    for carpeta in CARPETAS:
        for raiz, subcarpetas, archivos in os.walk(carpeta):
            if raiz[len(carpeta):].count(os.sep) >= 3:
                subcarpetas.clear()
            for archivo in archivos:
                nombre, tipo = os.path.splitext(archivo)
                texto = nombre.lower()
                if tipo.lower() not in (".lnk", ".url", ".exe"):
                    continue
                if any(x in texto for x in ("uninstall", "desinstalar", "setup", "install")):
                    continue
                if any(n in texto for n in NOMBRES):
                    encontrados.setdefault(nombre, os.path.join(raiz, archivo))
    encontrados.update(juegos_steam())
    for ruta in datos["manuales"]:
        if os.path.exists(ruta):
            encontrados[os.path.splitext(os.path.basename(ruta))[0]] = ruta
    return sorted(encontrados.items())


def leer_acceso(ruta):
    """Devuelve el programa y el icono a los que apunta un acceso directo."""
    orden = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
             "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ACCESO);"
             "$s.TargetPath; $s.IconLocation")
    salida = subprocess.run(
        ["powershell", "-NoProfile", "-Command", orden],
        env={**os.environ, "ACCESO": ruta}, capture_output=True,
        stdin=subprocess.DEVNULL, timeout=10,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout.decode("utf-8", "ignore").splitlines()
    programa = salida[0] if salida else ""
    icono = salida[1].rsplit(",", 1)[0] if len(salida) > 1 else ""
    return programa, icono


def imagen_de(ruta, lado=192):
    try:
        candidatos = [ruta]
        if ruta.startswith("steam://"):
            candidatos = [imagen_steam(ruta.rsplit("/", 1)[1])]
        elif ruta.lower().endswith(".url"):
            with open(ruta, encoding="utf-8", errors="ignore") as f:
                candidatos = [l[9:].strip() for l in f if l.startswith("IconFile=")]
        if ruta.lower().endswith(".lnk"):
            programa, icono = leer_acceso(ruta)
            candidatos = [icono, programa]
        for archivo in candidatos:
            archivo = os.path.expandvars(archivo)
            if not os.path.isfile(archivo):
                continue
            if archivo.lower().endswith((".ico", ".jpg", ".png")):
                foto = Image.open(archivo)
            else:
                foto = Image.open(IconExtractor(archivo).get_icon())
            foto = ImageOps.contain(foto.convert("RGBA"), (lado, lado), Image.LANCZOS)
            return ImageTk.PhotoImage(foto)
    except Exception:
        pass  # si no se puede sacar la imagen, se muestra solo el nombre
    return None


def lanzar(ruta):
    try:
        os.startfile(ruta, cwd=os.path.dirname(ruta))
    except (OSError, TypeError):
        try:
            os.startfile(ruta)
        except OSError as error:
            messagebox.showerror("4ds", f"No se pudo abrir:\n{error}")


def mci(orden):
    """Reproductor de sonido que ya viene con Windows."""
    try:
        return ctypes.windll.winmm.mciSendStringW(orden, None, 0, None)
    except AttributeError:
        return 1


sonando = False


def poner_musica():
    global sonando
    mci("close musica")
    sonando = False
    if not os.path.isfile(datos["musica"]):
        return True
    if mci(f'open "{datos["musica"]}" type mpegvideo alias musica'):
        return False
    mci(f'setaudio musica volume to {datos["volumen"] * 10}')
    sonando = mci("play musica repeat") == 0
    return sonando


def cuidar_musica():
    """La música suena solo cuando el 4ds está al frente, no durante un juego."""
    global sonando
    try:
        numero = ctypes.c_ulong()
        al_frente = ctypes.windll.user32.GetForegroundWindow()
        ctypes.windll.user32.GetWindowThreadProcessId(
            ctypes.c_void_p(al_frente), ctypes.byref(numero))
        al_frente = numero.value == os.getpid()
    except AttributeError:
        al_frente = True
    if os.path.isfile(datos["musica"]) and al_frente != sonando:
        mci("resume musica" if al_frente else "pause musica")
        sonando = al_frente
    ventana.after(500, cuidar_musica)


def elegir_musica():
    ruta = filedialog.askopenfilename(filetypes=[("Música", "*.mp3 *.wav")])
    if ruta:
        datos["musica"] = ruta
        guardar()
        if not poner_musica():
            messagebox.showerror("4ds", "No pude reproducir ese archivo. Prueba con otro MP3.")


def quitar_musica():
    datos["musica"] = ""
    guardar()
    poner_musica()


def quitar_fondo():
    datos["fondo"] = ""
    guardar()
    poner_fondo()


def cambiar_volumen(valor):
    datos["volumen"] = int(float(valor))
    mci(f'setaudio musica volume to {datos["volumen"] * 10}')


def abrir_opciones():
    opciones = tk.Toplevel(ventana)
    opciones.title("Opciones")
    opciones.transient(ventana)
    opciones.geometry(f"320x360+{ANCHO // 2 - 160}+{ALTO // 2 - 180}")

    def cerrar():
        guardar()
        opciones.destroy()

    for texto, accion in (("Poner o cambiar música", elegir_musica),
                          ("Quitar música", quitar_musica),
                          ("Cambiar fondo", elegir_fondo),
                          ("Quitar fondo", quitar_fondo)):
        tk.Button(opciones, text=texto, width=26, height=2, command=accion).pack(pady=4)
    volumen = tk.Scale(opciones, from_=0, to=100, orient="horizontal",
                       label="Volumen", length=220)
    volumen.set(datos["volumen"])
    volumen.configure(command=cambiar_volumen)
    volumen.pack()
    tk.Button(opciones, text="Cerrar", command=cerrar).pack(pady=6)
    opciones.bind("<Escape>", lambda e: cerrar())
    opciones.protocol("WM_DELETE_WINDOW", cerrar)
    opciones.focus_force()


def poner_fondo():
    global imagen
    canvas.delete("fondo")
    if os.path.exists(datos["fondo"]):
        foto = Image.open(datos["fondo"]).convert("RGB")
        imagen = ImageTk.PhotoImage(ImageOps.fit(foto, (ANCHO, ALTO)))
        canvas.create_image(0, 0, image=imagen, anchor="nw", tags="fondo")
        canvas.tag_lower("fondo")


def elegir_fondo():
    ruta = filedialog.askopenfilename(filetypes=[("Imágenes", "*.png *.jpg *.jpeg")])
    if ruta:
        datos["fondo"] = ruta
        guardar()
        poner_fondo()


def agregar_manual():
    ruta = filedialog.askopenfilename(filetypes=[("Programas", "*.exe *.lnk")])
    if ruta:
        datos["manuales"].append(ruta)
        guardar()
        mostrar()


lista = []
todo = []
indice = 0
animando = False
abriendo = False
iconos = {}


def dibujar(x, etiqueta):
    """Dibuja la tarjeta de la app elegida, centrada en la posición x."""
    y = ALTO // 2
    if not lista:
        canvas.create_text(x, y, text="No encontré nada", fill="white",
                           font=("Arial", 18), tags=(etiqueta, "juego"))
        return
    nombre, ruta = lista[indice]
    if ruta not in iconos:
        iconos[ruta] = imagen_de(ruta, round(192 * K)) or sin_imagen
    canvas.create_rectangle(x - 170 * K, y - 150 * K, x + 170 * K, y + 155 * K,
                            fill="#14142b", outline="#aa00b2", width=4,
                            tags=(etiqueta, "juego", "tarjeta"))
    canvas.create_image(x, y - 25 * K, image=iconos[ruta],
                        tags=(etiqueta, "juego", "tarjeta"))
    corto = nombre if len(nombre) <= 24 else nombre[:22] + "..."
    canvas.create_text(x, y + 115 * K, text=corto, fill="white",
                       font=("Arial", -round(24 * K), "bold"),
                       tags=(etiqueta, "juego", "tarjeta"))


def redibujar():
    canvas.delete("juego")
    dibujar(ANCHO // 2, "actual")


def mover(paso):
    """paso = 1 va a la siguiente app, -1 a la anterior."""
    global indice, animando
    if ventana.focus_get() == buscador:
        return  # se está escribiendo en el buscador
    if animando or len(lista) < 2:
        return
    animando = True
    indice = (indice + paso) % len(lista)
    dibujar(ANCHO // 2 + paso * ANCHO, "nueva")
    cuadros = 18

    def animar(n, recorrido):
        global animando
        avance = 1 - (1 - n / cuadros) ** 3  # empieza rápido y frena suave
        total = round(ANCHO * avance)
        if not canvas.find_withtag("nueva"):
            animando = False
            return
        canvas.move("juego", -paso * (total - recorrido), 0)
        if n < cuadros:
            ventana.after(15, animar, n + 1, total)
        else:
            canvas.delete("actual")
            canvas.addtag_withtag("actual", "nueva")
            canvas.dtag("nueva", "nueva")
            animando = False

    animar(1, 0)


def abrir_actual(evento=None):
    global abriendo
    if abriendo or animando or not lista:
        return
    abriendo = True

    def listo():
        global abriendo
        abriendo = False

    lanzar(lista[indice][1])
    ventana.after(3000, listo)


def filtrar():
    """Deja en el carrusel solo lo que coincide con el buscador."""
    global lista, indice, animando
    elegida = lista[indice][0] if lista else None
    escrito = texto_buscado.get().strip().lower()
    lista = [par for par in todo if escrito in par[0].lower()]
    nombres = [nombre for nombre, _ in lista]
    indice = nombres.index(elegida) if elegida in nombres else 0
    redibujar()


def mostrar():
    global todo
    if animando:
        return
    nueva = detectar()
    if nueva == todo and canvas.find_withtag("juego"):
        return
    todo = nueva
    filtrar()


def terminar_busqueda(evento):
    canvas.focus_set()
    return "break"  # así Enter no abre el juego al mismo tiempo


def borrar_busqueda(evento):
    texto_buscado.set("")
    canvas.focus_set()
    return "break"  # así Esc no cierra el programa


def revisar():
    mostrar()
    ventana.after(5000, revisar)


try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)  # para que no se vea borroso
except (AttributeError, OSError):
    pass

ventana = tk.Tk()
ventana.title("4ds")
ANCHO, ALTO = ventana.winfo_screenwidth(), ventana.winfo_screenheight()
K = max(0.8, min(ANCHO / 800, ALTO / 480, 1.5))  # tamaño según la pantalla
ventana.geometry(f"{ANCHO}x{ALTO}")
ventana.attributes("-fullscreen", True)
ventana.bind("<Escape>", lambda e: ventana.destroy())
if os.path.exists(recurso("icono.ico")):
    ventana.iconbitmap(default=recurso("icono.ico"))

canvas = tk.Canvas(ventana, width=ANCHO, height=ALTO, bg="#202040",
                   highlightthickness=0)
canvas.pack()

canvas.create_window(ANCHO // 2, 35, window=tk.Label(
    canvas, text="4ds", font=("Arial", 20, "bold"), padx=20))
if AUTOR:
    canvas.create_window(ANCHO // 2, 72, window=tk.Label(canvas, text=f"Hecho por {AUTOR}"))
canvas.create_window(ANCHO // 2 - 150, ALTO - 50, window=tk.Button(
    canvas, text="Opciones", command=abrir_opciones))
canvas.create_window(ANCHO // 2 + 20, ALTO - 50, window=tk.Button(
    canvas, text="Agregar otro", command=agregar_manual))

sin_imagen = tk.PhotoImage(width=192, height=192)
canvas.create_window(ANCHO // 2 + 160, ALTO - 50, window=tk.Button(
    canvas, text="Salir", command=ventana.destroy))
for texto, x, paso in (("◀", 100, -1), ("▶", ANCHO - 100, 1)):
    canvas.create_window(x, ALTO // 2, window=tk.Button(
        canvas, text=texto, font=("Arial", 22), command=lambda p=paso: mover(p)))
for tecla, paso in (("a", -1), ("A", -1), ("<Left>", -1),
                    ("d", 1), ("D", 1), ("<Right>", 1)):
    ventana.bind(tecla, lambda e, p=paso: mover(p))
ventana.bind("<Return>", abrir_actual)
canvas.tag_bind("tarjeta", "<Button-1>", abrir_actual)
texto_buscado = tk.StringVar()
caja = tk.Frame(canvas, padx=6, pady=4)
tk.Label(caja, text="Buscar:").pack(side="left")
buscador = tk.Entry(caja, textvariable=texto_buscado, width=18, font=("Arial", 13))
buscador.pack(side="left")
canvas.create_window(ANCHO - 20, 20, anchor="ne", window=caja)
buscador.bind("<Return>", terminar_busqueda)
buscador.bind("<Escape>", borrar_busqueda)
canvas.bind("<Button-1>", lambda e: canvas.focus_set())
texto_buscado.trace_add("write", lambda *a: filtrar())

poner_fondo()
revisar()
poner_musica()
cuidar_musica()
ventana.mainloop()
