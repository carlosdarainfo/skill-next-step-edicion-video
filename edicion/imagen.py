"""Compone la imagen del video de Next Step cuadro por cuadro (lee edicion/trabajo/plan.json, que genera montar.py).

Uso: imagen.py <carpeta del video> <salida.mp4> <ancho> <alto> <crf> [escala]   (normalmente lo llama renderizar.py)
escala 0.5 = el preview se compone a la mitad del tamaño (4 veces más rápido); el final siempre a 1.

Capas, de abajo hacia arriba:
  1. Fondo: el video de quien habla, o un fondo nuevo (foto/video) con la persona recortada (pantalla verde o IA).
  2. Texto DETRÁS de la persona (tipo "detras"): necesita recorte.
  3. La persona.
  4. Video de apoyo según la capa: apoyo (pantalla completa), dividida, pip (recuadro), triple (tres apilados).
  5. Blanco y negro / visor REC / transiciones (destello, zoom, barrido).
  6. Elementos (título, pregunta, cifra, etiqueta, CTA, emoji, imagen, comparación, capítulo) y subtítulos.
Color: los clips HDR del iPhone se pasan a SDR (tonemap hable). Se compone siempre al tamaño final y se escala al pedido.
"""
import hashlib, json, math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from comun import rutas, es_hdr, es_imagen, tamano, filtro_hdr
import textos as T
from segmentar import Cache, mascara_chroma

VIDEO, SALIDA, OW, OH, CRF = sys.argv[1:6]
S = float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
R = rutas(VIDEO)
PLAN = json.load(open(R["trabajo"] / "plan.json", encoding="utf-8"))
FPS = PLAN["fps"]
FW, FH = PLAN["W"], PLAN["H"]
W, H, CY = int(PLAN["W"] * S) // 2 * 2, int(PLAN["H"] * S) // 2 * 2, int(PLAN["corte_y"] * S)
VERT = H > W
SUB = PLAN["sub"]
COLOR = "in_color_matrix=bt709:out_color_matrix=bt709:in_range=tv:out_range=tv"
HDRF = filtro_hdr()
_hdr = {}


def hdr(p):
    if p not in _hdr:
        _hdr[p] = (not es_imagen(p)) and es_hdr(p)
    return _hdr[p]


def lector(ruta, ss, dur):
    """Cuadros PIL RGB desde ss durante dur segundos. Las imágenes se repiten; si un video se acaba, se congela."""
    if es_imagen(ruta):
        img = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")
        while True:
            yield img
    w, h = tamano(ruta)
    if S < 1:   # preview: se lee el clip ya reducido (alcanza para zooms de hasta 2x)
        k = min(1.0, 2 * max(W, H) / max(w, h, 1))
        w, h = max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)
    vf = f"fps={FPS},{HDRF + ',' if hdr(ruta) else ''}scale={w}:{h}:{COLOR},format=rgb24"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(ss, 0):.3f}", "-t", f"{dur + 0.5:.3f}", "-i", ruta,
                          "-map", "0:v:0", "-vf", vf, "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    tam, ultimo = w * h * 3, None
    try:
        while True:
            b = p.stdout.read(tam)
            if len(b) < tam:
                break
            ultimo = Image.frombuffer("RGB", (w, h), b, "raw", "RGB", 0, 1)
            yield ultimo
        if ultimo is None:
            ultimo = Image.new("RGB", (w or W, h or H), (0, 0, 0))
        while True:
            yield ultimo
    finally:
        p.kill()
        p.wait()


CURVAS = {"lin": lambda u: u, "suave": lambda u: u * u * (3 - 2 * u), "entra": lambda u: u ** 3, "sale": lambda u: 1 - (1 - u) ** 3}


def escala(c, t):
    kf = c["zoom"]
    z = kf[0][1]
    if t > kf[0][0]:
        z = kf[-1][1]
        for (t0, z0, _), (t1, z1, curva) in zip(kf, kf[1:]):
            if t <= t1:
                z = z0 + (z1 - z0) * CURVAS.get(curva, CURVAS["lin"])((t - t0) / max(t1 - t0, 1e-6))
                break
    # transición "zoom": el clip que sale entra a 1.9x en 0,25 s y el que entra sale de 1.9x
    dur = c["cuadros"] / FPS
    if (c.get("salida") or {}).get("tipo") == "zoom" and t > dur - 0.25:
        z *= 1 + 0.9 * CURVAS["entra"]((t - (dur - 0.25)) / 0.25)
    if c.get("_entra_zoom") and t < 0.25:
        z *= 1 + 0.9 * CURVAS["sale"](1 - t / 0.25)
    return z


def caja(img, ow, oh, z, cx, cy, fijo=True):
    iw, ih = img.size
    s = max(ow / iw, oh / ih) * z
    w, h = ow / s, oh / s
    x0, y0 = (cx * iw - cx * w, cy * ih - cy * h) if fijo else (cx * iw - w / 2, cy * ih - h / 2)
    x0 = min(max(x0, 0), max(iw - w, 0))
    y0 = min(max(y0, 0), max(ih - h, 0))
    return (x0, y0, x0 + w, y0 + h)


def recorte(img, ow, oh, z, cx, cy, fijo=True):
    return np.asarray(img.resize((ow, oh), Image.BICUBIC, box=caja(img, ow, oh, z, cx, cy, fijo)), dtype=np.float32)


def recorte_masc(m, img_size, ow, oh, z, cx, cy):
    mi = Image.fromarray((m * 255).astype(np.uint8))
    if mi.size != img_size:
        mi = mi.resize(img_size, Image.BILINEAR)
    b = caja(mi, ow, oh, z, cx, cy)
    return np.asarray(mi.resize((ow, oh), Image.BILINEAR, box=b), dtype=np.float32)[..., None] / 255.0


def pegar(fondo, sprite, x, y, alfa=1.0):
    """Pega un sprite RGBA (PIL) sobre un arreglo float HxWx3, centrado en (x, y)."""
    if sprite is None or alfa <= 0:
        return
    bb = sprite.getbbox()
    if not bb:
        return
    if bb != (0, 0, sprite.width, sprite.height):
        x += (bb[0] + bb[2]) / 2 - sprite.width / 2
        y += (bb[1] + bb[3]) / 2 - sprite.height / 2
        sprite = sprite.crop(bb)
    s = np.asarray(sprite, dtype=np.float32)
    h, w = s.shape[:2]
    x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    a0, b0 = max(0, -x0), max(0, -y0)
    a1, b1 = min(w, fondo.shape[1] - x0), min(h, fondo.shape[0] - y0)
    if a1 <= a0 or b1 <= b0:
        return
    sub = s[b0:b1, a0:a1]
    al = sub[..., 3:4] / 255.0 * alfa
    reg = fondo[y0 + b0:y0 + b1, x0 + a0:x0 + a1]
    reg[:] = reg * (1 - al) + sub[..., :3] * al


def gris(f):
    g = f[..., 0] * 0.299 + f[..., 1] * 0.587 + f[..., 2] * 0.114
    return np.repeat(g[..., None], 3, axis=2)


def en_tramo(tramos, t):
    return any(a <= t < b for a, b in tramos)


# ---------------- Elementos ----------------
POS_V = {"titulo": (0.5, 0.17), "pregunta": (0.5, 0.18), "cifra": (0.5, 0.40), "etiqueta": (0.5, 0.82), "cta": (0.5, 0.78),
         "detras": (0.5, 0.22), "emoji": (0.76, 0.34), "imagen": (0.5, 0.30), "comparar": (0.5, 0.30)}
POS_H = {"titulo": (0.5, 0.15), "pregunta": (0.5, 0.15), "cifra": (0.5, 0.45), "etiqueta": (0.2, 0.82), "cta": (0.5, 0.80),
         "detras": (0.5, 0.35), "emoji": (0.8, 0.3), "imagen": (0.27, 0.42), "comparar": (0.5, 0.42)}
TAPA = {"cifra", "comparar", "capitulo", "cta"}
_sprites = {}


def sprite(e, k):
    if k in _sprites:
        return _sprites[k]
    t = e["tipo"]
    f = 1.0 if VERT else 0.8
    if t == "titulo":
        s = T.titulo(e["texto"], tam=e.get("tam", 76 * f), ancho=e.get("ancho", 0.80 * FW if VERT else 0.6 * FW))
    elif t == "pregunta":
        s = T.pregunta(e["texto"], tam=e.get("tam", 64 * f))
    elif t == "cifra":
        s = T.cifra(e["texto"], e.get("sub"), tam=e.get("tam", 150 * f), ancho=0.9 * FW)
    elif t == "etiqueta":
        s = T.etiqueta(e["texto"], e.get("sub"), tam=e.get("tam", 44 * f))
    elif t == "cta":
        s = T.cta(e["texto"], tam=e.get("tam", 62 * f))
    elif t == "detras":
        s = T.detras(e["texto"], tam=e.get("tam", 300 if VERT else 340), repetir=e.get("repetir", 1),
                     color=e.get("color", "blanco"), ancho=0.98 * FW)
    elif t == "emoji":
        s = T.emoji(e["texto"], tam=e.get("tam", 150))
    elif t == "imagen":
        s = T.tarjeta_imagen(e["archivo"], e.get("ancho", 0.72 * FW if VERT else 0.42 * FW), rot=e.get("rot", 0))
    elif t == "comparar":
        s = T.comparar(e["a"], e["b"], tam=e.get("tam", 46 * f))
    elif t == "capitulo":
        s = T.capitulo(e.get("numero", 1), e["texto"], W, H)
    else:
        s = None
    if s is not None and S != 1 and t != "capitulo":
        s = s.resize((max(1, int(s.width * S)), max(1, int(s.height * S))), Image.LANCZOS)
    _sprites[k] = s
    return s


def anim(e, t):
    """Devuelve (escala, alfa, dx, dy) del elemento e en el segundo t del video."""
    u, rest = t - e["t0"], e["t1"] - t
    sal = min(1.0, rest / 0.15) if e.get("salida", "fade") == "fade" else 1.0
    ent = e.get("entrada", {"etiqueta": "sube", "detras": "desliza", "capitulo": "fade"}.get(e["tipo"], "pop"))
    if ent == "pop" and u < 0.24:
        v = u / 0.24
        c1 = 1.9
        back = 1 + (c1 + 1) * (v - 1) ** 3 + c1 * (v - 1) ** 2
        return 0.55 + 0.45 * back, min(1, v * 3) * sal, 0, 0
    if ent == "sube" and u < 0.3:
        v = CURVAS["sale"](u / 0.3)
        return 1, v * sal, 0, (1 - v) * 60 * S
    if ent == "desliza" and u < 0.35:
        v = CURVAS["sale"](u / 0.35)
        return 1, v * sal, (1 - v) * -W * 0.6, 0
    if ent == "fade" and u < 0.25:
        return 1, (u / 0.25) * sal, 0, 0
    return 1, sal, 0, 0


def dibujar_elemento(f, e, t):
    s = sprite(e, id(e))
    if s is None:
        return
    esc, al, dx, dy = anim(e, t)
    if esc != 1:
        s = s.resize((max(1, int(s.width * esc)), max(1, int(s.height * esc))), Image.BILINEAR)
    if e["tipo"] == "capitulo":
        pegar(f, s, W / 2, H / 2, al)
        return
    px, py = (POS_V if VERT else POS_H)[e["tipo"]]
    pegar(f, s, e.get("x", px) * W + dx, e.get("y", py) * H + dy, al)


# ---------------- Subtítulos ----------------
_subs = {}


def dibujar_subs(f, t, capa_modo):
    if not SUB.get("activo", True):
        return
    for e in PLAN["elementos"]:
        if e["t0"] <= t < e["t1"] and (e.get("tapa_subs", e["tipo"] in TAPA)):
            return
    for k, s in enumerate(PLAN["subs"]):
        if s["t0"] <= t < s["t1"]:
            vis = len(s["palabras"]) if s["modo"] == "todo" else sum(1 for x in s["tiempos"] if x <= t + 1e-3)
            vis = max(vis, 1)
            key = (k, vis)
            if key not in _subs:
                _subs[key] = T.subtitulo([tuple(p) for p in s["palabras"]], vis, tam=SUB["tam"] * S, ancho=SUB["ancho"] * S)
            sp = _subs[key]
            u = t - s["t0"]
            if u < 0.1:   # pequeño "pop" al aparecer cada grupo
                e = 0.9 + 0.1 * (u / 0.1)
                sp = sp.resize((int(sp.width * e), int(sp.height * e)), Image.BILINEAR)
            y = SUB["y"] * H
            if capa_modo == "dividida" and VERT:
                y = CY + 0.62 * (H - CY)
            pegar(f, sp, W / 2, y + sp.height / 2 - 20 * S)
            return


# ---------------- Cortes ----------------
class Clip:
    def __init__(self, c, idx):
        self.c, self.idx = c, idx
        dur = c["cuadros"] / FPS
        self.hab = lector(c["ruta"], c["ini"], dur)
        self.tam_hab = None
        self.apoyos = {}
        for cp in c["capas"]:
            if cp[1] in ("apoyo", "dividida", "pip"):
                self.apoyos[cp[0]] = lector(cp[2], cp[3], dur - cp[0])
            elif cp[1] == "triple":
                self.apoyos[cp[0]] = [lector(a, s, dur - cp[0]) for a, s in zip(cp[2], cp[3])]
        self.fondo = None
        if c.get("fondo") and c["fondo"].get("archivo"):
            fo = c["fondo"]
            self.fondo = lector(fo["archivo"], fo.get("segundo", 0), dur)
        clave = hashlib.md5(c["ruta"].encode()).hexdigest()[:8]
        self.cache = Cache(R["trabajo"] / "mascaras" / clave)
        self.detras = [e for e in PLAN["elementos"] if e["tipo"] == "detras" and e["corte"] == idx]
        self.t_ini = PLAN["_inicio"][idx]

    def capa(self, t):
        actual = self.c["capas"][0]
        for cp in self.c["capas"]:
            if cp[0] <= t + 1e-6:
                actual = cp
        return actual

    def mascara(self, img, n, t, modo):
        if modo == "chroma":
            return None
        idx = int(round((self.c["ini"] + t) * FPS))
        return self.cache.obtener(idx, img)

    def cuadro(self, n):
        c = self.c
        t = n / FPS
        tg = self.t_ini + t
        hab = next(self.hab)
        cp = self.capa(t)
        ap = None
        if cp[0] in self.apoyos:
            g = self.apoyos[cp[0]]
            ap = [next(x) for x in g] if isinstance(g, list) else next(g)
        bg_img = next(self.fondo) if self.fondo else None
        fo = c.get("fondo")
        con_fondo = bool(fo) and fo["desde"] <= t < fo["hasta"]
        detras = [e for e in self.detras if e["t0"] <= tg < e["t1"]]
        z = escala(c, t)
        cx, cy = c["centro"]
        modo = cp[1]

        def persona(ow, oh):
            """Quien habla recortado a ow x oh, con fondo nuevo y/o texto detrás si toca."""
            f = recorte(hab, ow, oh, z, cx, cy)
            if not (con_fondo or detras):
                return f
            if con_fondo and fo.get("modo") == "chroma":
                a, limpio = mascara_chroma(f, fo.get("fuerza", 1.0))
                a, f = a[..., None], limpio
            else:
                m = self.mascara(hab, n, t, "ia")
                a = recorte_masc(m, hab.size, ow, oh, z, cx, cy)
            if con_fondo:
                if bg_img is not None:
                    u = (t - fo["desde"]) / max(fo["hasta"] - fo["desde"], 0.1)
                    base = recorte(bg_img, ow, oh, 1.0 + fo.get("zoom", 0.08) * u, 0.5, fo.get("centro_y", 0.5), fijo=False)
                else:
                    base = np.full_like(f, fo.get("color", 10))
                if fo.get("bn"):
                    base = gris(base)
                if fo.get("oscurecer"):
                    base *= 1 - fo["oscurecer"]
            else:
                base = f.copy()
            for e in detras:
                s = sprite(e, id(e))
                esc, al, dx, dy = anim(e, tg)
                px, py = (POS_V if VERT else POS_H)["detras"]
                pegar(base, s, e.get("x", px) * ow + dx, e.get("y", py) * oh + dy, al)
            return base * (1 - a) + f * a

        if modo == "full":
            out = persona(W, H)
        elif modo == "apoyo":
            u = min(1.0, (t - cp[0]) / 4.0)
            out = recorte(ap, W, H, 1.0 + 0.06 * u, 0.5, cp[4] if isinstance(cp[4], (int, float)) else 0.5, fijo=False)
        elif modo == "dividida":
            u = min(1.0, (t - cp[0]) / 3.0)
            cyy = cp[4] if isinstance(cp[4], (int, float)) else 0.5
            if VERT:
                arriba = recorte(ap, W, CY, 1.0 + 0.06 * u, 0.5, cyy, fijo=False)
                out = np.concatenate([arriba, persona(W, H - CY)], axis=0)
            else:
                izq = recorte(ap, CY, H, 1.0 + 0.06 * u, 0.5, cyy, fijo=False)
                out = np.concatenate([izq, persona(W - CY, H)], axis=1)
        elif modo == "pip":
            out = persona(W, H)
            op = cp[4] if isinstance(cp[4], dict) else {}
            ancho = int(op.get("ancho", 0.62 if VERT else 0.4) * W)
            alto = int(ancho * op.get("proporcion", 0.75 if VERT else 0.5625))
            u = min(1.0, (t - cp[0]) / 4.0)
            img = Image.fromarray(np.clip(recorte(ap, ancho, alto, 1.0 + 0.05 * u, 0.5, 0.5, fijo=False), 0, 255).astype(np.uint8))
            b = max(3, int(8 * S))
            card = Image.new("RGBA", (ancho + 2 * b, alto + 2 * b), (0, 0, 0, 0))
            ImageDraw.Draw(card).rounded_rectangle((0, 0, ancho + 2 * b - 1, alto + 2 * b - 1), int(30 * S), fill=(255, 255, 255, 255))
            mk = Image.new("L", (ancho, alto), 0)
            ImageDraw.Draw(mk).rounded_rectangle((0, 0, ancho - 1, alto - 1), int(24 * S), fill=255)
            card.paste(img, (b, b), mk)
            card = T.sombra(card, int(16 * S), 150, int(10 * S))
            pos = {"arriba": (0.5, 0.27), "abajo": (0.5, 0.62), "izq": (0.3, 0.3), "der": (0.7, 0.3)}.get(op.get("pos", "arriba"), (0.5, 0.27))
            v = min(1.0, (t - cp[0]) / 0.22)
            esc = 0.6 + 0.4 * CURVAS["sale"](v)
            if esc < 1:
                card = card.resize((int(card.width * esc), int(card.height * esc)), Image.BILINEAR)
            pegar(out, card, op.get("x", pos[0]) * W, op.get("y", pos[1]) * H, min(1, v * 2))
        elif modo == "triple":
            etiquetas = cp[4] if len(cp) > 4 else ["", "", ""]
            partes_ = []
            if VERT:
                hh = [H // 3, H // 3, H - 2 * (H // 3)]
                for k, a_ in enumerate(ap):
                    p = recorte(a_, W, hh[k], 1.0 + 0.05 * min(1, (t - cp[0]) / 4), 0.5, 0.5, fijo=False)
                    if etiquetas[k]:
                        pegar(p, T.etiqueta(etiquetas[k], tam=44 * S), W / 2, hh[k] * 0.78)
                    partes_.append(p)
                out = np.concatenate(partes_, axis=0)
            else:
                ww = [W // 3, W // 3, W - 2 * (W // 3)]
                for k, a_ in enumerate(ap):
                    p = recorte(a_, ww[k], H, 1.0 + 0.05 * min(1, (t - cp[0]) / 4), 0.5, 0.5, fijo=False)
                    if etiquetas[k]:
                        pegar(p, T.etiqueta(etiquetas[k], tam=40 * S), ww[k] / 2, H * 0.82)
                    partes_.append(p)
                out = np.concatenate(partes_, axis=1)
        else:
            out = persona(W, H)
        if en_tramo(c["bn"], t):
            out = gris(out)
        return out, modo

    def cerrar(self):
        gens = [self.hab] + ([self.fondo] if self.fondo else [])
        for g in self.apoyos.values():
            gens += g if isinstance(g, list) else [g]
        for g in gens:
            g.close()


def suave(u):
    return u * u * u * (u * (6 * u - 15) + 10)


def barrido(a, b, f0, f1, signo, sub=10):
    tira = np.concatenate([a, b] if signo > 0 else [b, a], axis=1)
    acum = np.zeros_like(a)
    for k in range(sub):
        u = suave(f0 + (f1 - f0) * (k + 0.5) / sub)
        x = int(round(u * W)) if signo > 0 else int(round((1 - u) * W))
        acum += tira[:, x: x + W]
    return acum / sub


def destello(f, fuerza):
    return f + (255 - f) * fuerza


# ---------------- Render ----------------
clips = PLAN["cortes"]
PLAN["_inicio"] = []
acum = 0.0
for i, c in enumerate(clips):
    PLAN["_inicio"].append(acum)
    acum += c["cuadros"] / FPS
    if i and (clips[i - 1].get("salida") or {}).get("tipo") == "zoom":
        c["_entra_zoom"] = True

enc = subprocess.Popen(
    ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
     "-vf", f"scale={OW}:{OH}:flags=lanczos:{COLOR},format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", CRF,
     "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", SALIDA],
    stdin=subprocess.PIPE)

D_SALE, D_ENTRA, D_CAPA = [0.25, 0.6], [0.85, 0.45, 0.18, 0.05], [0.5, 0.2, 0.06]
total, ultimo = 0, None
for i, c in enumerate(clips):
    entrada = clips[i - 1].get("salida") if i else None
    salida = c.get("salida")
    siguiente = None
    if salida and salida.get("tipo") == "barrido":
        k2 = Clip(clips[i + 1], i + 1)
        siguiente = k2.cuadro(0)[0]
        k2.cerrar()
    cambios = [round(cp[0] * FPS) for cp in c["capas"][1:]]
    k = Clip(c, i)
    f = None
    for n in range(c["cuadros"]):
        f, modo = k.cuadro(n)
        out = f
        resto = c["cuadros"] - 1 - n
        tipo_s, tipo_e = (salida or {}).get("tipo"), (entrada or {}).get("tipo")
        if tipo_s == "destello" and resto < len(D_SALE):
            out = destello(f, D_SALE[len(D_SALE) - 1 - resto])
        elif tipo_e == "destello" and n < len(D_ENTRA):
            out = destello(f, D_ENTRA[n])
        elif tipo_s == "barrido" and n >= c["cuadros"] - salida.get("cuadros", 9) // 2:
            N = salida.get("cuadros", 9)
            j = n - (c["cuadros"] - N // 2)
            out = barrido(f, siguiente, j / N, (j + 1) / N, salida.get("signo", 1))
        elif tipo_e == "barrido" and n < entrada.get("cuadros", 9) - entrada.get("cuadros", 9) // 2:
            N = entrada.get("cuadros", 9)
            out = barrido(ultimo, f, (N // 2 + n) / N, (N // 2 + n + 1) / N, entrada.get("signo", 1))
        else:
            for cn in cambios:
                if 0 <= n - cn < len(D_CAPA):
                    out = destello(f, D_CAPA[n - cn])
        t_local = n / FPS
        tg = PLAN["_inicio"][i] + t_local
        out = np.ascontiguousarray(out, dtype=np.float32)
        if en_tramo(c["rec"], t_local):
            pegar(out, T.visor_rec(W, H, t_local), W / 2, H / 2)
        activos = [e for e in PLAN["elementos"] if e["t0"] <= tg < e["t1"]]
        cap = [e for e in activos if e["tipo"] == "capitulo"]
        for e in activos:
            if e["tipo"] not in ("detras", "capitulo") or (e["tipo"] == "detras" and modo not in ("full", "dividida", "pip")):
                dibujar_elemento(out, e, tg)   # "detras" sin recorte posible (p. ej. sobre video de apoyo) va encima
        if cap:                                # la tarjeta de capítulo tapa todo (sin subtítulos)
            dibujar_elemento(out, cap[0], tg)
        else:
            dibujar_subs(out, tg, modo)
        enc.stdin.write(np.clip(out + 0.5, 0, 255).astype(np.uint8).tobytes())
    k.cerrar()
    ultimo = f
    total += c["cuadros"]
    print(f"corte {i + 1}/{len(clips)} listo", flush=True)
enc.stdin.close()
enc.wait()
print("listo:", total, "cuadros =", round(total / FPS, 2), "s", flush=True)
