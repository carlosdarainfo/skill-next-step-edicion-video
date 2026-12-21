"""Primer borrador de edicion/video.json a partir de la transcripción (para no armarlo a mano desde cero).

Uso: python autoplan.py "<carpeta del video>" [--formato vertical|horizontal] [--pausa 0.45] [--forzar]

Qué hace solo:
- Corta los silencios y las pausas largas (> --pausa s): cada tramo hablado queda como un corte ("jump cut").
- Arma los subtítulos con el tiempo de cada palabra. Si el clip está en inglés, deja las frases marcadas "[EN] ..."
  con su inicio y fin: Claude las TIENE que traducir al español antes de renderizar (montar.py no deja pasar un [EN]).
- Alterna el zoom entre cortes (1.0 / 1.14) para que el salto se vea intencional, y pone transiciones entre clips distintos.
- Pone un título de gancho en el primer corte con la primera frase (Claude lo reescribe con el método de ganchos).
Lo que NO hace (lo decide Claude con Giancarlo): quitar tomas repetidas, b-roll de Malta, fondos, textos detrás, cifras, CTA.
Cada corte trae "_texto" (lo que se dice) para que sea fácil borrar las tomas malas.
"""
import argparse, json, re
from comun import rutas

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--formato", default="vertical", choices=["vertical", "horizontal", "cuadrado", "4x5"])
ap.add_argument("--pausa", type=float, default=0.45)
ap.add_argument("--forzar", action="store_true")
args = ap.parse_args()
R = rutas(args.video)
tr = R["edicion"] / "transcripcion.json"
if not tr.is_file():
    raise SystemExit("Primero transcribe: python transcribir.py \"<carpeta>\"")
if R["config"].is_file() and not args.forzar:
    raise SystemExit(f"Ya existe {R['config']}. Usa --forzar para reemplazarlo (se pierde lo editado).")
datos = json.load(open(tr, encoding="utf-8"))
VERT = args.formato in ("vertical", "4x5")


def tramos(pal):
    out, cur = [], []
    for w in pal:
        if cur and w["ini"] - cur[-1]["fin"] > args.pausa:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    # un tramo muy corto (< 0,6 s) se pega al anterior
    unidos = []
    for t in out:
        if unidos and t[-1]["fin"] - t[0]["ini"] < 0.6 and t[0]["ini"] - unidos[-1][-1]["fin"] < 1.2:
            unidos[-1] += t
        else:
            unidos.append(t)
    return unidos


def frases(pal, idioma):
    out, cur = [], []
    for w in pal:
        cur.append(w)
        if re.search(r"[.?!…,;:]$", w["p"]) and len(cur) >= 3 or len(cur) >= 9:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    if idioma == "es":
        return [[" ".join(w["p"] for w in f), [w["ini"] for w in f]] for f in out]
    return [["[EN] " + " ".join(w["p"] for w in f), round(f[0]["ini"], 2), round(f[-1]["fin"], 2)] for f in out]


cortes = []
claves = sorted(datos, key=lambda k: (0, int(k)) if k.isdigit() else (1, k))
transiciones = [{"tipo": "destello"}, {"tipo": "zoom"}, {"tipo": "barrido", "cuadros": 9, "signo": 1},
                {"tipo": "destello"}, {"tipo": "barrido", "cuadros": 9, "signo": -1}]
for k in claves:
    d = datos[k]
    for tp in tramos(d["palabras"]):
        ini = round(max(0.0, tp[0]["ini"] - 0.18), 2)
        fin = round(min(d["duracion"], tp[-1]["fin"] + 0.22), 2)
        j = len(cortes)
        z0 = 1.0 if j % 2 == 0 else (1.14 if VERT else 1.1)
        cortes.append({
            "archivo": d["archivo"], "ini": ini, "fin": fin, "centro": [0.5, 0.3],
            "_texto": " ".join(w["p"] for w in tp), "_idioma": d["idioma"],
            "zoom": [[ini, z0, "lin"], [fin, z0 + (0.06 if VERT else 0.03), "suave"]],
            "capas": [[ini, "full"]],
            "frases": frases(tp, d["idioma"]),
            "elementos": [],
        })
# evitar que un corte pise al siguiente del mismo archivo
for a, b in zip(cortes, cortes[1:]):
    if a["archivo"] == b["archivo"] and a["fin"] > b["ini"]:
        a["fin"] = b["ini"]
        a["zoom"][-1][0] = a["fin"]
n_tr = 0
for a, b in zip(cortes, cortes[1:]):
    if VERT and a["archivo"] != b["archivo"]:
        a["salida"] = transiciones[n_tr % len(transiciones)]
        n_tr += 1
if cortes:
    primera = cortes[0]["frases"][0][0] if cortes[0]["frases"] else "GANCHO"
    cortes[0]["elementos"].append({"tipo": "titulo", "desde": cortes[0]["ini"], "hasta": min(cortes[0]["fin"], cortes[0]["ini"] + 3.5),
                                   "texto": primera.replace("[EN] ", ""), "_revisar": "Reescribir con referencias/guiones-y-ganchos.md"})
plan = {
    "_notas": "Borrador de autoplan.py. Revisar: tomas repetidas, gancho, traducciones [EN], b-roll, textos, CTA.",
    "formato": args.formato, "fps": 30,
    "cortes": cortes,
    "efectos": "auto",
}
R["config"].write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
dur = sum(c["fin"] - c["ini"] for c in cortes)
en = sum(1 for c in cortes if c["_idioma"] != "es")
print(f"Borrador: {R['config']}\n  {len(cortes)} cortes, {dur:.1f} s de video" + (f", {en} cortes en inglés por traducir" if en else ""))
