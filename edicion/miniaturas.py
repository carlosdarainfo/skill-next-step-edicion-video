"""Hoja de miniaturas por clip (un cuadro cada N s) para que Claude VEA el material: encuadres, dónde está la cara
(centro del zoom), qué segundo usar de cada video de Malta y si hay pantalla verde.

Uso: python miniaturas.py "<carpeta del video>" [--cada 1]
Resultado: edicion/miniaturas/<clip>.jpg  (cuadrícula de 6 columnas; la casilla k es el segundo k*cada)
"""
import argparse, math, subprocess
from comun import rutas, videos, es_hdr, duracion, filtro_hdr

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--cada", type=float, default=1.0)
args = ap.parse_args()
R = rutas(args.video)
out = R["edicion"] / "miniaturas"
out.mkdir(exist_ok=True)
for v in videos(R["clips"]):
    cada = args.cada if duracion(v) <= 120 else max(args.cada, duracion(v) / 90)
    n = max(1, math.ceil(duracion(v) / cada))
    filas = math.ceil(n / 6)
    vf = f"fps=1/{cada}," + (filtro_hdr() + "," if es_hdr(v) else "") + f"scale=240:-2,tile=6x{filas}:padding=4:color=white"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(v), "-vf", vf, "-frames:v", "1", "-q:v", "4", str(out / f"{v.stem}.jpg")], check=True)
    print(f"{v.name}: {n} cuadros (uno cada {cada:g} s) -> miniaturas/{v.stem}.jpg")
