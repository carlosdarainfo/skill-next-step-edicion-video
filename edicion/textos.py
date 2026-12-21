"""Dibuja los textos y gráficos de Next Step como imágenes con transparencia (los pone imagen.py encima del video).

Firma visual (ver referencias/estilo-next-step.md): blanco y negro + azul eléctrico #1E9BFF, letra Inter
(equivalente libre de la Helvetica del manual de marca). En los textos, *palabra* = palabra en azul.
"""
import math, sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from comun import ESTILO, fuente

BLANCO, NEGRO, AZUL = ESTILO["blanco"], ESTILO["negro"], ESTILO["azul"]


@lru_cache(maxsize=64)
def F(nombre, tam):
    return ImageFont.truetype(fuente(ESTILO[nombre] if nombre in ESTILO else nombre), int(tam))


def partes(texto):
    """'hola *Malta* linda' -> [('hola', False), ('Malta', True), ('linda', False)]"""
    out = []
    for p in texto.split():
        acento = p.startswith("*") or p.endswith("*") or p.strip("¿?¡!.,:;").startswith("*")
        out.append((p.replace("*", ""), acento))
    return out


def lineas(palabras, fnt, ancho):
    filas, cur = [], []
    for p in palabras:
        prueba = " ".join(x[0] for x in cur + [p])
        if cur and fnt.getlength(prueba) > ancho:
            filas.append(cur)
            cur = []
        cur.append(p)
    if cur:
        filas.append(cur)
    return filas


def sombra(img, radio=10, opac=150, dy=6):
    """Sombra suave debajo de img. Agrega margen para que la sombra no se corte en rectángulo."""
    m = int(radio * 3 + abs(dy))
    W, H = img.width + 2 * m, img.height + 2 * m
    a = Image.new("L", (W, H), 0)
    a.paste(img.split()[-1].point(lambda v: v * opac // 255), (m, m + dy))
    a = a.filter(ImageFilter.GaussianBlur(radio))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.putalpha(a)
    base.alpha_composite(img, (m, m))
    return base


def _texto_filas(filas, fnt, color, color_acento, borde=0, color_borde=NEGRO, interlinea=1.08, alinear="centro",
                 visibles=None):
    """Dibuja filas de (palabra, acento). visibles = cuántas palabras mostrar (las demás no se ven pero ocupan lugar)."""
    asc, desc = fnt.getmetrics()
    alto_l = int((asc + desc) * interlinea)
    anchos = [fnt.getlength(" ".join(p for p, _ in f)) for f in filas]
    W = int(max(anchos) + 2 * borde + 8)
    H = int(alto_l * len(filas) + 2 * borde + 8)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    esp = fnt.getlength(" ")
    k = 0
    for i, f in enumerate(filas):
        x = (W - anchos[i]) / 2 if alinear == "centro" else borde + 4
        y = borde + 4 + i * alto_l
        for p, ac in f:
            if visibles is None or k < visibles:
                d.text((x, y), p, font=fnt, fill=color_acento if ac else color,
                       stroke_width=borde, stroke_fill=color_borde)
            x += fnt.getlength(p) + esp
            k += 1
    return img


# ---------------- Subtítulos ----------------
def subtitulo(palabras, visibles, tam=72, ancho=900):
    """palabras: [(texto, acento)]. Aparecen una a una (visibles). Blanco con borde negro fino y sombra; acentos en azul."""
    fnt = F("fuente_sub", tam)
    filas = lineas(palabras, fnt, ancho)
    img = _texto_filas(filas, fnt, BLANCO, AZUL, borde=max(3, tam // 14), visibles=visibles)
    return sombra(img, radio=8, opac=140, dy=4)


# ---------------- Elementos ----------------
def _caja(contenido, fondo, pad=(34, 22), radio=22, rot=0.0):
    W, H = contenido.width + 2 * pad[0], contenido.height + 2 * pad[1]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, W - 1, H - 1), radio, fill=fondo)
    img.alpha_composite(contenido, (pad[0], pad[1]))
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    return sombra(img, radio=14, opac=120, dy=8)


def titulo(texto, tam=76, ancho=860, rot=-2.0):
    """Gancho: caja blanca con letra negra (como sticker), palabras *acento* en azul."""
    fnt = F("fuente_titulo", tam)
    filas = lineas(partes(texto.upper()), fnt, ancho)
    return _caja(_texto_filas(filas, fnt, NEGRO, AZUL, interlinea=1.02), BLANCO + (255,), rot=rot)


def pregunta(texto, tam=64, ancho=820):
    """Encabezado de sección (estilo '¿Cuánto cuesta…?'): caja azul con letra blanca."""
    fnt = F("fuente_titulo", tam)
    filas = lineas(partes(texto.upper()), fnt, ancho)
    return _caja(_texto_filas(filas, fnt, BLANCO, NEGRO, interlinea=1.02), AZUL + (255,), rot=1.5)


def cifra(texto, sub=None, tam=150, ancho=980):
    """Número o dato gigante ('€6 POR MES'), con una línea chica arriba ('menos de')."""
    fnt = F("fuente_titulo", tam)
    filas = lineas(partes(texto.upper()), fnt, ancho)
    grande = _texto_filas(filas, fnt, BLANCO, AZUL, borde=max(4, tam // 20), interlinea=0.98)
    if not sub:
        return sombra(grande, 16, 170, 8)
    fs = F("fuente_suave", tam * 0.32)
    chico = _texto_filas(lineas(partes(sub), fs, ancho), fs, BLANCO, AZUL, borde=3)
    W = max(grande.width, chico.width)
    img = Image.new("RGBA", (W, grande.height + chico.height), (0, 0, 0, 0))
    img.alpha_composite(chico, ((W - chico.width) // 2, 0))
    img.alpha_composite(grande, ((W - grande.width) // 2, chico.height - 6))
    return sombra(img, 16, 170, 8)


def etiqueta(texto, sub=None, tam=44):
    """Rótulo chico (nombre de quien habla, lugar): caja negra, letra blanca, rayita azul."""
    fnt = F("fuente_texto", tam)
    a = _texto_filas([partes(texto)], fnt, BLANCO, AZUL)
    if sub:
        fs = F("fuente_suave", tam * 0.7)
        b = _texto_filas([partes(sub)], fs, (200, 200, 200), AZUL)
        c = Image.new("RGBA", (max(a.width, b.width), a.height + b.height - 4), (0, 0, 0, 0))
        c.alpha_composite(a, (0, 0))
        c.alpha_composite(b, (0, a.height - 4))
        a = c
    caja = Image.new("RGBA", (a.width + 56, a.height + 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(caja)
    d.rounded_rectangle((0, 0, caja.width - 1, caja.height - 1), 14, fill=NEGRO + (235,))
    d.rectangle((0, 10, 8, caja.height - 11), fill=AZUL)
    caja.alpha_composite(a, (32, 14))
    return sombra(caja, 10, 110, 5)


def cta(texto, tam=62, ancho=860):
    """Llamado a la acción: caja negra, letra blanca, barra azul abajo."""
    fnt = F("fuente_titulo", tam)
    filas = lineas(partes(texto.upper()), fnt, ancho)
    c = _texto_filas(filas, fnt, BLANCO, AZUL, interlinea=1.02)
    W, H = c.width + 70, c.height + 56
    img = Image.new("RGBA", (W, H + 14), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, W - 1, H - 1), 20, fill=NEGRO + (255,))
    d.rounded_rectangle((W * 0.18, H - 6, W * 0.82, H + 10), 8, fill=AZUL)
    img.alpha_composite(c, (35, 28))
    return sombra(img, 14, 130, 8)


def detras(texto, tam=300, repetir=1, color="blanco", ancho=1060):
    """Texto gigante que va DETRÁS de la persona (necesita recorte). repetir=3 -> 'MALTA' tres veces apilado."""
    fnt = F("fuente_titulo", tam)
    col = AZUL if color == "azul" else (NEGRO if color == "negro" else BLANCO)
    t = texto.upper().replace("*", "")
    while fnt.getlength(t) > ancho and tam > 60:
        tam = int(tam * 0.92)
        fnt = F("fuente_titulo", tam)
    filas = [[(t, False)]] * max(1, repetir)
    return _texto_filas(filas, fnt, col, col, interlinea=0.86)


def comparar(a, b, tam=46):
    """Dos tarjetas lado a lado: a = [título, valor] (gris), b = [título, valor] (azul, la de Next Step / Malta)."""
    def tarjeta(tit, val, fondo, txt):
        ft, fv = F("fuente_texto", tam * 0.75), F("fuente_titulo", tam * 1.5)
        t = _texto_filas([partes(tit)], ft, txt, txt)
        v = _texto_filas([partes(val)], fv, txt, txt)
        W = max(t.width, v.width, 300) + 50
        img = Image.new("RGBA", (W, t.height + v.height + 50), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((0, 0, img.width - 1, img.height - 1), 22, fill=fondo)
        img.alpha_composite(t, ((W - t.width) // 2, 18))
        img.alpha_composite(v, ((W - v.width) // 2, 18 + t.height))
        return img
    A = tarjeta(a[0], a[1], (235, 235, 235, 255), NEGRO)
    B = tarjeta(b[0], b[1], AZUL + (255,), BLANCO)
    img = Image.new("RGBA", (A.width + B.width + 30, max(A.height, B.height)), (0, 0, 0, 0))
    img.alpha_composite(A, (0, 0))
    img.alpha_composite(B, (A.width + 30, 0))
    return sombra(img, 14, 130, 8)


def capitulo(numero, texto, W, H):
    """Tarjeta de capítulo para YouTube largo: fondo negro, número azul, título blanco."""
    img = Image.new("RGBA", (W, H), NEGRO + (255,))
    d = ImageDraw.Draw(img)
    fn, ft = F("fuente_titulo", H * 0.16), F("fuente_titulo", H * 0.075)
    n = f"{int(numero):02d}" if str(numero).isdigit() else str(numero)
    d.text((W / 2, H * 0.40), n, font=fn, fill=AZUL, anchor="mm")
    filas = lineas(partes(texto.upper()), ft, W * 0.8)
    for i, f in enumerate(filas):
        d.text((W / 2, H * 0.58 + i * H * 0.09), " ".join(p for p, _ in f), font=ft, fill=BLANCO, anchor="mm")
    return img


def tarjeta_imagen(ruta, ancho, borde=10, radio=26, rot=0.0):
    """Foto, logo o captura como tarjeta con borde blanco, esquinas redondas y sombra."""
    im = ImageOps.exif_transpose(Image.open(ruta)).convert("RGBA")
    h = int(im.height * ancho / im.width)
    im = im.resize((int(ancho), h), Image.LANCZOS)
    W, H = im.width + 2 * borde, im.height + 2 * borde
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, W - 1, H - 1), radio + borde, fill=BLANCO + (255,))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radio, fill=255)
    card.paste(im, (borde, borde), m)
    if rot:
        card = card.rotate(rot, resample=Image.BICUBIC, expand=True)
    return sombra(card, 16, 140, 10)


_EMOJI = None


def emoji(caracter, tam=150):
    """Emoji del sistema (Apple Color Emoji en Mac, Segoe UI Emoji en Windows). Si no hay fuente, devuelve None."""
    global _EMOJI
    if _EMOJI is None:
        _EMOJI = False
        for p, s in (("/System/Library/Fonts/Apple Color Emoji.ttc", 160), ("C:/Windows/Fonts/seguiemj.ttf", 109),
                     ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)):
            if Path(p).is_file():
                try:
                    _EMOJI = (ImageFont.truetype(p, s), s)
                    break
                except Exception:
                    pass
    if not _EMOJI:
        return None
    fnt, s = _EMOJI
    img = Image.new("RGBA", (int(s * 1.4), int(s * 1.4)), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((img.width / 2, img.height / 2), caracter, font=fnt, embedded_color=True, anchor="mm")
    bb = img.getbbox()
    if bb:
        img = img.crop(bb)
    img = img.resize((tam, int(tam * img.height / max(1, img.width))), Image.LANCZOS)
    return sombra(img, 8, 100, 5)


def visor_rec(W, H, segundos):
    """Marco de cámara grabando (esquinas, REC rojo y contador), como en la referencia de Praga."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m, L, g = int(W * 0.06), int(W * 0.09), max(4, W // 200)
    for (x, y, sx, sy) in ((m, m * 1.6, 1, 1), (W - m, m * 1.6, -1, 1), (m, H - m * 1.6, 1, -1), (W - m, H - m * 1.6, -1, -1)):
        d.line((x, y, x + sx * L, y), fill=BLANCO, width=g)
        d.line((x, y, x, y + sy * L), fill=BLANCO, width=g)
    f = F("fuente_texto", W * 0.035)
    if int(segundos * 2) % 2 == 0:
        d.ellipse((m + 10, m * 1.6 + 22, m + 10 + W * 0.025, m * 1.6 + 22 + W * 0.025), fill=ESTILO["rojo_rec"])
    d.text((m + 20 + W * 0.03, m * 1.6 + 14), "REC", font=f, fill=BLANCO)
    s = int(segundos)
    d.text((W / 2, H - m * 1.6 - 10), f"00:{s // 60:02d}:{s % 60:02d}:{int((segundos % 1) * 30):02d}", font=f, fill=BLANCO, anchor="mb")
    cx, cy, r = W / 2, H / 2, W * 0.04
    d.line((cx - r, cy, cx + r, cy), fill=BLANCO + (180,), width=2)
    d.line((cx, cy - r, cx, cy + r), fill=BLANCO + (180,), width=2)
    return img


if __name__ == "__main__":
    # Hoja de muestra de todos los estilos: python textos.py muestra.png
    out = sys.argv[1] if len(sys.argv) > 1 else "muestra_textos.png"
    lienzo = Image.new("RGBA", (1080, 1920), (90, 110, 130, 255))
    y = 40
    for el in (titulo("Lo que nadie te dice de *Malta*"), pregunta("¿Cuánto cuesta vivir?"), cifra("€6 al mes", "transporte por"),
               etiqueta("Giancarlo", "Fundador · Next Step"), comparar(["Irlanda", "€1.200"], ["Malta", "€750"]),
               subtitulo(partes("y lo más *loco* es que"), 99), cta("Escríbenos por *WhatsApp*")):
        lienzo.alpha_composite(el, ((1080 - el.width) // 2, y))
        y += el.height + 30
    d = detras("Malta", repetir=2, color="azul")
    lienzo.alpha_composite(d.resize((d.width // 2, d.height // 2)), (20, y))
    lienzo.convert("RGB").save(out)
    print("Muestra:", out)
