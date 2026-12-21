"""Arma la línea de tiempo de un video de Next Step a partir de edicion/video.json y genera en edicion/trabajo/:
plan.json (para imagen.py), subtitulos.srt y mezcla_cruda.wav (voz + efectos).

Uso: python montar.py "<carpeta del video>"   (normalmente lo llama renderizar.py)

REGLA DE TIEMPOS: todo lo que va dentro de un corte (zoom, capas, fondo, bn, rec, frases, elementos, efectos "en")
se escribe en SEGUNDOS DEL CLIP ORIGINAL, tal como salen en transcripcion.md. El formato completo de video.json
está en referencias/plan-video-json.md.
"""
import json, re, subprocess, sys, wave
import numpy as np
from comun import rutas, buscar_clip, es_imagen, tiene_audio, FORMATOS, SONIDOS
from textos import partes, F, lineas

R = rutas(sys.argv[1])
if not R["config"].is_file():
    sys.exit(f"Falta el plan: {R['config']}  (créalo con autoplan.py o a mano)")
try:
    CFG = json.load(open(R["config"], encoding="utf-8"))
except json.JSONDecodeError as e:
    sys.exit(f"video.json tiene un error de formato (línea {e.lineno}, columna {e.colno}): {e.msg}")

SR = 48000
FPS = CFG.get("fps", 30)
FORMATO = CFG.get("formato", "vertical")
W, H = FORMATOS[FORMATO]
VERT = H > W
SUB = {"activo": True, "tam": 72 if VERT else 58, "y": 0.70 if VERT else 0.82, "max_palabras": 3 if VERT else 5,
       "ancho": 900 if VERT else 1500}
SUB.update(CFG.get("subtitulos", {}))
CORTE_Y = CFG.get("corte_y", 760 if VERT else W // 2)
errores = []

# ---------- Cortes ----------
CORTES = CFG["cortes"]
inicio, t = [], 0.0
for i, c in enumerate(CORTES):
    c.setdefault("archivo", str(c.get("n", i + 1)))
    c["_ruta"] = str(buscar_clip(R["clips"], c["archivo"]))
    c.setdefault("centro", [0.5, 0.3])
    c.setdefault("zoom", [[c["ini"], 1.0, "lin"]])
    c.setdefault("capas", [[c["ini"], "full"]])
    c["cuadros"] = int(round((c["fin"] - c["ini"]) * FPS))
    if c["cuadros"] <= 0:
        errores.append(f"Corte {i}: 'fin' ({c['fin']}) tiene que ser mayor que 'ini' ({c['ini']})")
    c["fin"] = round(c["ini"] + c["cuadros"] / FPS, 4)
    inicio.append(t)
    t += c["cuadros"] / FPS
TOTAL = t


def rel(c, x):
    """Segundo del clip original -> segundo dentro del corte (desde 0)."""
    return round(float(x) - c["ini"], 4)


def abs_t(i, x):
    """Segundo del clip original del corte i -> segundo en el video final."""
    return inicio[i] + float(x) - CORTES[i]["ini"]


plan_cortes = []
for i, c in enumerate(CORTES):
    capas = []
    for cp in c["capas"]:
        cp = list(cp)
        cp[0] = rel(c, cp[0])
        if cp[1] in ("apoyo", "dividida", "pip"):
            cp[2] = str(buscar_clip(R["clips"], cp[2]))
            if len(cp) < 4:
                cp.append(0.0)
            if len(cp) < 5:
                cp.append(0.5 if cp[1] != "pip" else {})
        elif cp[1] == "triple":
            cp[2] = [str(buscar_clip(R["clips"], x)) for x in cp[2]]
            if len(cp) < 4:
                cp.append([0.0] * 3)
            if len(cp) < 5:
                cp.append(["", "", ""])
        elif cp[1] != "full":
            errores.append(f"Corte {i}: capa '{cp[1]}' no existe (usa full, apoyo, dividida, pip o triple)")
        capas.append(cp)
    fondo = None
    if c.get("fondo"):
        f = dict(c["fondo"])
        f["desde"] = rel(c, f.get("desde", c["ini"]))
        f["hasta"] = rel(c, f.get("hasta", c["fin"]))
        if f.get("archivo"):
            f["archivo"] = str(buscar_clip(R["clips"], f["archivo"]))
        f.setdefault("modo", "ia")
        fondo = f
    plan_cortes.append({
        "ruta": c["_ruta"], "ini": c["ini"], "cuadros": c["cuadros"], "centro": c["centro"],
        "zoom": [[rel(c, k[0]), k[1], k[2] if len(k) > 2 else "lin"] for k in c["zoom"]],
        "capas": capas, "fondo": fondo,
        "bn": [[rel(c, a), rel(c, b)] for a, b in c.get("bn", [])],
        "rec": [[rel(c, a), rel(c, b)] for a, b in c.get("rec", [])],
        "salida": c.get("salida") if i < len(CORTES) - 1 else None,
    })

# ---------- Elementos (titulo, pregunta, cifra, etiqueta, cta, detras, emoji, imagen, comparar, capitulo) ----------
TIPOS = {"titulo", "pregunta", "cifra", "etiqueta", "cta", "detras", "emoji", "imagen", "comparar", "capitulo"}
elementos = []
for i, c in enumerate(CORTES):
    for e in c.get("elementos", []):
        e = dict(e)
        if e.get("tipo") not in TIPOS:
            errores.append(f"Corte {i}: elemento '{e.get('tipo')}' no existe ({', '.join(sorted(TIPOS))})")
            continue
        e["t0"] = abs_t(i, e.get("desde", c["ini"]))
        e["t1"] = abs_t(i, e.get("hasta", c["fin"]))
        e["corte"] = i
        if e["tipo"] == "imagen":
            e["archivo"] = str(buscar_clip(R["clips"], e["archivo"]))
        if e["tipo"] == "detras" and not c.get("fondo") and e.get("recorte", True):
            e["recorte"] = True
        elementos.append(e)
for e in CFG.get("elementos", []):         # elementos con tiempo absoluto del video final (opcional)
    e = dict(e)
    e["t0"], e["t1"] = float(e["desde"]), float(e["hasta"])
    e["corte"] = max([k for k in range(len(CORTES)) if inicio[k] <= e["t0"]] or [0])
    if e["tipo"] == "imagen":
        e["archivo"] = str(buscar_clip(R["clips"], e["archivo"]))
    elementos.append(e)

# ---------- Subtítulos ----------
subs, srt = [], []
fnt = F("fuente_sub", SUB["tam"])


def trozos(pal, tiempos):
    """Parte una frase en grupos cortos (máx. max_palabras y 2 líneas), cortando también en los signos."""
    grupos, cur = [], []
    for k, (p, ac) in enumerate(pal):
        if cur and len(lineas([pal[j] for j in cur + [k]], fnt, SUB["ancho"])) > 2:
            grupos.append(cur)
            cur = []
        cur.append(k)
        if len(cur) >= SUB["max_palabras"] or re.search(r"[.,;:?!…]$", p):
            grupos.append(cur)
            cur = []
    if cur:
        grupos.append(cur)
    return grupos


for i, c in enumerate(CORTES):
    frases = c.get("frases", [])
    for fi, fr in enumerate(frases):
        texto = fr[0]
        pal = partes(texto)
        if len(fr) == 2:                       # [texto, [tiempo de cada palabra]] -> aparecen palabra por palabra
            tiempos = [float(x) for x in fr[1]]
            if len(tiempos) != len(pal):
                errores.append(f"Corte {i}: '{texto}' tiene {len(pal)} palabras y {len(tiempos)} tiempos")
                continue
            modo = "palabras"
            fin_fr = None
        elif len(fr) == 3:                     # [texto, ini, fin] -> traducciones: el grupo sale completo
            a, b = float(fr[1]), float(fr[2])
            largos = np.cumsum([0] + [len(p) + 1 for p, _ in pal])
            tiempos = [a + (b - a) * largos[k] / largos[-1] for k in range(len(pal))]
            modo = "todo"
            fin_fr = b
        else:
            errores.append(f"Corte {i}: frase mal escrita {fr}")
            continue
        if fr[0].strip().upper() == "TRADUCIR" or "[EN]" in texto:
            errores.append(f"Corte {i}: falta traducir al español la frase '{texto}'")
        sig = frases[fi + 1] if fi + 1 < len(frases) else None
        t_sig = (sig[1][0] if len(sig) == 2 else sig[1]) if sig else None
        limite = min(c["fin"], t_sig if t_sig is not None else c["fin"])
        if fin_fr is not None:
            limite = min(limite, fin_fr + 0.15)
        grupos = trozos(pal, tiempos)
        for gi, g in enumerate(grupos):
            g0 = tiempos[g[0]]
            g1 = tiempos[grupos[gi + 1][0]] if gi + 1 < len(grupos) else min(limite, (tiempos[g[-1]] + 1.2) if modo == "palabras" else limite)
            if g1 <= g0:
                continue
            subs.append({"t0": abs_t(i, g0) - 0.03, "t1": abs_t(i, g1) - 0.03, "palabras": [pal[k] for k in g],
                         "tiempos": [abs_t(i, tiempos[k]) - 0.03 for k in g], "modo": modo, "corte": i})
        a_srt = abs_t(i, tiempos[0])
        b_srt = abs_t(i, limite if modo == "todo" else min(limite, tiempos[-1] + 0.6))
        srt.append((a_srt, b_srt, texto.replace("*", "")))

if errores:
    print("ARREGLA ESTO EN video.json:")
    for e in errores:
        print("  -", e)
    sys.exit(1)


def t_srt(x):
    ms = int(round(max(x, 0) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


(R["trabajo"] / "subtitulos.srt").write_text(
    "\n".join(f"{k + 1}\n{t_srt(a)} --> {t_srt(b)}\n{tx}\n" for k, (a, b, tx) in enumerate(srt)), encoding="utf-8")

json.dump({"fps": FPS, "W": W, "H": H, "formato": FORMATO, "corte_y": CORTE_Y, "sub": SUB,
           "cortes": plan_cortes, "elementos": elementos, "subs": subs, "total": TOTAL},
          open(R["trabajo"] / "plan.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)


# ---------- Audio ----------
def leer(ruta, extra=(), mono=False):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), *extra, "-f", "f32le", "-ac", "1" if mono else "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    return x.copy() if mono else x.reshape(-1, 2).copy()


def db(v):
    return 10 ** (v / 20)


voz = np.zeros(int(TOTAL * SR) + SR)
pos = 0
_cache_audio = {}
for c in CORTES:
    m = int(round(c["cuadros"] / FPS * SR))
    x = np.zeros(m)
    if not es_imagen(c["_ruta"]) and tiene_audio(c["_ruta"]):
        if c["_ruta"] not in _cache_audio:
            _cache_audio[c["_ruta"]] = leer(c["_ruta"], ("-map", "0:a:0"), mono=True)
        todo = _cache_audio[c["_ruta"]]
        a = int(round(c["ini"] * SR))
        x = todo[a:a + m].copy()
        if len(x) < m:
            x = np.pad(x, (0, m - len(x)))
        ven = 2400
        if len(x) > 2 * ven:
            rms = np.array([np.sqrt((x[k:k + ven] ** 2).mean()) for k in range(0, len(x) - ven, ven)])
            habla = rms[rms > np.percentile(rms, 60)]
            x *= 0.10 / max(np.sqrt((habla ** 2).mean()), 1e-6) * db(c.get("volumen", 0))
        f = int(0.010 * SR)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
    voz[pos:pos + m] = x
    pos += m

mezcla = np.stack([voz, voz], 1)
_fx = {}


def fx(nombre):
    if nombre not in _fx:
        p = SONIDOS / f"{nombre}.wav"
        if not p.is_file():
            sys.exit(f"No existe el sonido '{nombre}'. Hay: {', '.join(x.stem for x in SONIDOS.glob('*.wav'))}")
        _fx[nombre] = leer(p)
    return _fx[nombre]


def poner(x, t0, gain=0.0):
    x = x * db(gain)
    a = int(round(t0 * SR))
    if a < 0:
        x, a = x[-a:], 0
    k = min(len(x), len(mezcla) - a)
    if k > 0:
        mezcla[a:a + k] += x[:k]


SFX_ELEMENTO = {"titulo": [("whoosh1", -15, 0.3), ("impacto", -17, 0)], "pregunta": [("whoosh2", -14, 0.28), ("clic", -11, 0.01)],
                "cifra": [("impacto", -13, 0), ("clic", -12, 0.01)], "etiqueta": [("pop", -15, 0)], "cta": [("ding", -15, 0)],
                "detras": [("whoosh1", -15, 0.3)], "emoji": [("pop", -12, 0)], "imagen": [("pop", -12, 0), ("whoosh2", -18, 0.28)],
                "comparar": [("pop", -12, 0), ("clic", -12, 0.01)], "capitulo": [("impacto", -14, 0)]}


def efectos_auto():
    ef, w = [], 0
    for i in range(1, len(CORTES)):
        sal = (CORTES[i - 1].get("salida") or {}).get("tipo")
        t = inicio[i]
        if sal == "destello":
            ef += [{"sonido": "clic", "t": t, "adelanto": 0.012, "db": -9}, {"sonido": "impacto", "t": t, "db": -12}]
        elif sal == "zoom":
            ef += [{"sonido": "zoom", "t": t, "termina": True, "db": -11}, {"sonido": "whoosh2", "t": t, "adelanto": 0.28, "db": -16}]
        elif sal == "barrido":
            ef.append({"sonido": "whoosh1" if w % 2 == 0 else "whoosh2", "t": t, "adelanto": 0.3, "db": -14})
            w += 1
    for i, c in enumerate(CORTES):
        for cp in c["capas"][1:]:
            ef.append({"sonido": "clic", "t": abs_t(i, cp[0]), "adelanto": 0.01, "db": -13})
        for a, b in c.get("rec", []):
            ef.append({"sonido": "clic", "t": abs_t(i, a), "adelanto": 0.01, "db": -9})
        for a, b in c.get("bn", []):
            if b < c["fin"] - 0.05:
                ef += [{"sonido": "impacto", "t": abs_t(i, b), "db": -14}, {"sonido": "clic", "t": abs_t(i, b), "adelanto": 0.01, "db": -11}]
    for e in elementos:
        if e.get("sonido") is False:
            continue
        for s, g, adel in SFX_ELEMENTO.get(e["tipo"], []):
            ef.append({"sonido": s, "t": e["t0"], "adelanto": adel, "db": g})
    return ef


EFECTOS = CFG.get("efectos", "auto")
lista = efectos_auto() if EFECTOS in ("auto", None) else []
if isinstance(EFECTOS, dict):          # {"auto": true, "extra": [...], "quitar_tipos": [...]}
    if EFECTOS.get("auto", True):
        lista = efectos_auto()
    lista += EFECTOS.get("extra", [])
elif isinstance(EFECTOS, list):
    lista = EFECTOS
for i, c in enumerate(CORTES):          # efectos puestos a mano dentro de un corte: {"sonido": "boing", "en": 3.4}
    for e in c.get("efectos", []):
        e = dict(e)
        e["t"] = abs_t(i, e.pop("en"))
        lista.append(e)
for e in lista:
    s = fx(e["sonido"])
    t0 = e["t"] - (len(s) / SR if e.get("termina") else e.get("adelanto", 0))
    poner(s, t0, e.get("db", -12))
json.dump(lista, open(R["trabajo"] / "efectos_usados.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)

mezcla = mezcla[:int(round(TOTAL * SR))]
pcm = (np.clip(mezcla, -1, 1) * 32767).astype(np.int16)
with wave.open(str(R["trabajo"] / "mezcla_cruda.wav"), "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes(pcm.tobytes())
print(f"Línea de tiempo: {TOTAL:.2f} s, {len(CORTES)} cortes, {len(elementos)} elementos, {len(subs)} subtítulos, {len(lista)} efectos")
