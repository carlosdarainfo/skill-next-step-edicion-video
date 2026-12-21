"""Utilidades compartidas por los scripts de edición de Next Step.

Estructura de un video:
    <carpeta del video>/            clips crudos: 1.MOV, 2.MOV ... (quien habla) y los de apoyo (cualquier nombre:
                                    "malta playa.mp4", "poster spiderman.jpg", "logo uni.png")
    <carpeta del video>/edicion/    video.json (el plan), transcripcion.json/.md, miniaturas/, preview.mp4, preview.html
    <carpeta del video>/edicion/trabajo/   temporales del render (máscaras de recorte, audio, etc.)
    <carpeta del video>/Final/      el MP4 final (y el .srt de subtítulos)
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SONIDOS = AQUI / "sonidos"
FUENTES = AQUI / "fuentes"
EXT_VIDEO = {".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm"}
EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".heic"}

# Estilo Next Step (sale del manual de marca: blanco y negro + azul eléctrico, letra tipo Helvetica -> Inter)
ESTILO = {
    "blanco": (255, 255, 255),
    "negro": (10, 10, 10),
    "azul": (30, 155, 255),       # #1E9BFF, el azul de los indicadores de tono del manual
    "rojo_rec": (235, 40, 40),
    "fuente_sub": "Inter-ExtraBold.ttf",
    "fuente_titulo": "Inter-Black.ttf",
    "fuente_texto": "Inter-Bold.ttf",
    "fuente_suave": "Inter-SemiBold.ttf",
}

FORMATOS = {
    "vertical": (1080, 1920),     # Reels, TikTok, Shorts
    "horizontal": (1920, 1080),   # YouTube largo, VSL
    "cuadrado": (1080, 1080),
    "4x5": (1080, 1350),          # feed / pauta
}

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def rutas(video_dir):
    v = Path(video_dir).expanduser().resolve()
    if not v.is_dir():
        sys.exit(f"No existe la carpeta del video: {v}")
    r = {"clips": v, "edicion": v / "edicion", "trabajo": v / "edicion" / "trabajo",
         "config": v / "edicion" / "video.json", "final": v / "Final"}
    r["edicion"].mkdir(exist_ok=True)
    r["trabajo"].mkdir(exist_ok=True)
    return r


def _orden(p):
    return (0, int(p.stem)) if p.stem.isdigit() else (1, p.stem.lower())


def videos(carpeta):
    return sorted([p for p in Path(carpeta).iterdir() if p.is_file() and p.suffix.lower() in EXT_VIDEO], key=_orden)


def medios(carpeta):
    return sorted([p for p in Path(carpeta).iterdir() if p.is_file() and p.suffix.lower() in EXT_VIDEO | EXT_IMAGEN], key=_orden)


def buscar_clip(carpeta, nombre):
    """Encuentra un archivo (video o imagen) por nombre exacto o sin extensión (sin importar mayúsculas)."""
    nombre = str(nombre)
    p = Path(carpeta) / nombre
    if p.is_file():
        return p
    for v in medios(carpeta):
        if v.stem.lower() == Path(nombre).stem.lower() or v.name.lower() == nombre.lower():
            return v
    sys.exit(f"No encuentro el archivo '{nombre}' en {carpeta}")


def es_imagen(p):
    return Path(p).suffix.lower() in EXT_IMAGEN


def probe(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,color_transfer,r_frame_rate:stream_side_data=rotation:format=duration",
                          "-of", "json", str(ruta)], capture_output=True, text=True, encoding="utf-8").stdout
    return json.loads(out or "{}")


def es_hdr(ruta):
    """Los .MOV del iPhone vienen en HDR (HLG/Dolby Vision). Se detecta por la curva de transferencia."""
    s = (probe(ruta).get("streams") or [{}])[0]
    return s.get("color_transfer") in ("arib-std-b67", "smpte2084")


def tamano(ruta):
    """Ancho y alto ya rotados (como se ve el video)."""
    s = (probe(ruta).get("streams") or [{}])[0]
    w, h = s.get("width", 0), s.get("height", 0)
    if any(abs(sd.get("rotation", 0)) == 90 for sd in s.get("side_data_list", [])):
        w, h = h, w
    return w, h


def duracion(ruta):
    return float(probe(ruta).get("format", {}).get("duration", 0) or 0)


def tiene_audio(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(ruta)],
                         capture_output=True, text=True).stdout
    return bool(out.strip())


def fuente(nombre):
    p = FUENTES / nombre
    if not p.is_file():
        sys.exit(f"Falta la fuente {p}. Vuelve a bajar la skill.")
    return str(p)


def hay_zscale():
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return " zscale " in r.stdout


TONEMAP_ZSCALE = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"


def filtro_hdr():
    """HDR del iPhone -> SDR. Con zscale (ffmpeg completo) se hace bien; si no, una conversión simple."""
    return TONEMAP_ZSCALE if hay_zscale() else "colorspace=all=bt709:iall=bt2020:fast=1"


def python_skill():
    return sys.executable


def es_mac():
    return sys.platform == "darwin"
