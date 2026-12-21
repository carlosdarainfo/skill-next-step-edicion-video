"""Revisa qué tiene el computador y qué le falta para editar videos de Next Step. No instala nada: dice qué hacer.

Uso: python verificar.py            (o: python verificar.py --json  para que lo lea instalar.sh)
"""
import importlib, json, platform, shutil, subprocess, sys
from comun import SONIDOS, FUENTES

MAC = sys.platform == "darwin"
estado = {"falta_pip": [], "falta_brew": [], "ok": True, "avisos": []}


def linea(bien, texto, arreglo="", critico=True):
    if not bien and critico:
        estado["ok"] = False
    if "--json" not in sys.argv:
        print(("  OK    " if bien else ("  FALTA " if critico else "  OPC.  ")) + texto + ("" if bien else f"\n          -> {arreglo}"))


def hay(mod):
    try:
        importlib.import_module(mod)
        return True
    except Exception:
        return False


if "--json" not in sys.argv:
    print(f"Sistema: {platform.system()} {platform.machine()} · Python {sys.version.split()[0]} ({sys.executable})")
linea(sys.version_info >= (3, 9), "Python 3.9 o más nuevo", "Instala Python: brew install python" if MAC else "winget install Python.Python.3.12")

for mod, pip in (("numpy", "numpy"), ("PIL", "pillow")):
    ok = hay(mod)
    linea(ok, f"módulo {pip}", f"python -m pip install {pip}")
    if not ok:
        estado["falta_pip"].append(pip)

whisper = [n for m, n in (("faster_whisper", "faster-whisper"), ("mlx_whisper", "mlx-whisper"), ("whisper", "openai-whisper")) if hay(m)]
linea(bool(whisper), "Whisper (" + (", ".join(whisper) if whisper else "ninguno") + ")",
      "python -m pip install faster-whisper" + ("   (o mlx-whisper, más rápido en Mac M1-M4)" if MAC else ""))
if not whisper:
    estado["falta_pip"].append("faster-whisper")

recorte = []
if MAC and hay("Vision") and hay("Quartz"):
    recorte.append("Apple Vision")
if hay("rembg") and hay("onnxruntime"):
    recorte.append("rembg")
linea(bool(recorte), "Recorte de persona con IA (" + (", ".join(recorte) if recorte else "ninguno") + ") — para fondos y texto detrás",
      ("python -m pip install pyobjc-framework-Vision pyobjc-framework-Quartz" if MAC else "python -m pip install rembg onnxruntime"),
      critico=False)
if not recorte:
    estado["falta_pip"] += ["pyobjc-framework-Vision", "pyobjc-framework-Quartz"] if MAC else ["rembg", "onnxruntime"]

ff = shutil.which("ffmpeg")
linea(bool(ff), "ffmpeg", "brew install ffmpeg" if MAC else "winget install Gyan.FFmpeg  (y cierra y abre la terminal)")
if not ff:
    estado["falta_brew"].append("ffmpeg")
else:
    filtros = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    linea("libx264" in enc, "ffmpeg con libx264", "brew reinstall ffmpeg" if MAC else "winget install Gyan.FFmpeg")
    linea(" loudnorm " in filtros, "ffmpeg con loudnorm", "brew reinstall ffmpeg")
    linea(" zscale " in filtros, "ffmpeg con zscale (color correcto en videos HDR del iPhone)",
          "brew reinstall ffmpeg  (la versión de Homebrew lo trae)", critico=False)
linea(bool(shutil.which("ffprobe")), "ffprobe", "viene con ffmpeg")

if MAC:
    linea(bool(shutil.which("brew")), "Homebrew", 'Instálalo desde https://brew.sh (pide la clave del Mac)', critico=not ff)

for s in ("clic", "impacto", "zoom", "whoosh1", "whoosh2", "pop", "ding", "boing", "tecla", "subida"):
    if not (SONIDOS / f"{s}.wav").is_file():
        linea(False, f"sonido {s}.wav", "python sonidos.py sonidos")
for f in ("Inter-Black.ttf", "Inter-ExtraBold.ttf", "Inter-Bold.ttf", "Inter-SemiBold.ttf"):
    if not (FUENTES / f).is_file():
        linea(False, f"fuente {f}", "Vuelve a bajar la skill (git pull)")

if "--json" in sys.argv:
    print(json.dumps(estado))
else:
    print("\nTodo listo para editar." if estado["ok"] else "\nArregla lo que dice FALTA y vuelve a correr este archivo.")
    sys.exit(0 if estado["ok"] else 1)
