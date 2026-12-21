"""Renderiza un video de Next Step: montar (línea de tiempo, subtítulos, audio) -> volumen a -14 LUFS -> imagen -> unir.

Uso:
  python renderizar.py "<carpeta del video>"            PREVIEW liviano (mitad de tamaño) -> edicion/preview.mp4 + preview.html
  python renderizar.py "<carpeta del video>" --final    FINAL (1080x1920 o 1920x1080, 30 fps) -> Final/<nombre>.mp4 + .srt
      [--nombre next-step-malta-precios]                nombre del archivo final (por defecto, el de la carpeta)

Siempre se aprueba primero el preview y después se saca el final.
"""
import argparse, html, json, re, shutil, subprocess, sys, time
from pathlib import Path
from comun import rutas, FORMATOS

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--final", action="store_true")
ap.add_argument("--nombre")
args = ap.parse_args()
R = rutas(args.video)
T = R["trabajo"]
cfg = json.load(open(R["config"], encoding="utf-8"))
FW, FH = FORMATOS[cfg.get("formato", "vertical")]
if args.final:
    W, H, CRF, AK = FW, FH, "18", "192"
    R["final"].mkdir(exist_ok=True)
    nombre = args.nombre or re.sub(r"[^a-z0-9]+", "-", f"next-step-{R['clips'].name}".lower()).strip("-")
    OUT = R["final"] / f"{nombre}.mp4"
else:
    W, H, CRF, AK = FW // 2, FH // 2, "26", "128"
    OUT = R["edicion"] / "preview.mp4"
t0 = time.time()


def correr(cmd):
    r = subprocess.run([str(x) for x in cmd])
    if r.returncode:
        sys.exit(f"Falló el paso: {Path(str(cmd[1])).name if len(cmd) > 1 else cmd[0]}")


print("1/4 Armando la línea de tiempo, subtítulos y audio...", flush=True)
correr([sys.executable, AQUI / "montar.py", R["clips"]])

print("2/4 Normalizando el volumen a -14 LUFS...", flush=True)
cruda, mezcla = T / "mezcla_cruda.wav", T / "mezcla.wav"
med = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(cruda), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                      "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8").stderr
m = json.loads(med[med.rindex("{"):med.rindex("}") + 1])
if m["input_i"] in ("-inf", "inf"):
    af = "aresample=48000"
else:
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
correr(["ffmpeg", "-v", "error", "-y", "-i", cruda, "-af", af, "-c:a", "pcm_s16le", mezcla])

print(f"3/4 Componiendo la imagen ({W}x{H})... es lo que más tarda (los recortes con IA, la primera vez, más)", flush=True)
solo = T / "video_solo.mp4"
correr([sys.executable, AQUI / "imagen.py", R["clips"], solo, W, H, CRF, 1 if args.final else 0.5])

print("4/4 Uniendo imagen y audio...", flush=True)
correr(["ffmpeg", "-v", "error", "-y", "-i", solo, "-i", mezcla, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", f"{AK}k", "-shortest", "-movflags", "+faststart", OUT])
srt = T / "subtitulos.srt"
if args.final:
    shutil.copy2(srt, OUT.with_suffix(".srt"))
    print(f"Listo en {time.time() - t0:.0f} s: {OUT}\nSubtítulos aparte (para YouTube): {OUT.with_suffix('.srt')}")
else:
    plan = json.load(open(T / "plan.json", encoding="utf-8"))
    filas = "".join(f"<li><b>{e['tipo']}</b> {html.escape(str(e.get('texto', e.get('a', ''))))} "
                    f"<span>{e['t0']:.1f}–{e['t1']:.1f} s</span></li>" for e in plan["elementos"])
    ancho = 360 if FH > FW else 720
    (R["edicion"] / "preview.html").write_text(f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Preview · {html.escape(R['clips'].name)}</title>
<style>body{{margin:0;background:#0a0a0a;color:#fff;font-family:-apple-system,Inter,Helvetica,Arial,sans-serif;display:flex;
gap:32px;padding:32px;flex-wrap:wrap;justify-content:center}}video{{width:{ancho}px;max-width:100%;border-radius:18px;background:#000}}
h1{{font-size:22px;margin:0 0 6px}}p{{color:#aaa;margin:0 0 18px}}ul{{padding:0;list-style:none;max-width:420px}}
li{{padding:8px 0;border-bottom:1px solid #222;font-size:14px}}li b{{color:#1E9BFF;text-transform:uppercase;font-size:11px;
letter-spacing:.04em;margin-right:8px}}span{{color:#777;float:right}}</style></head><body>
<video src="preview.mp4" controls playsinline autoplay></video><div><h1>{html.escape(R['clips'].name)}</h1>
<p>Preview liviano · {plan['total']:.1f} s · {len(plan['cortes'])} cortes · formato {plan['formato']}</p>
<ul>{filas or '<li>Sin elementos gráficos</li>'}</ul><p>¿Qué cambiamos? Dilo en el chat (segundo + qué).</p></div></body></html>""",
                                                encoding="utf-8")
    print(f"Listo en {time.time() - t0:.0f} s: {OUT}\nPágina para verlo: {R['edicion'] / 'preview.html'}")
