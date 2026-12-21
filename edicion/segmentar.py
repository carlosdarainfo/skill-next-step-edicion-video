"""Recorte de la persona (para cambiarle el fondo o poner texto DETRÁS de ella, como en el video de Spider-Man).

Dos formas:
  1. Pantalla verde (chroma): si Giancarlo grabó con tela verde detrás. Es lo más limpio. No necesita nada extra.
  2. Recorte con IA (sin tela verde): separa a la persona del fondo cuadro por cuadro.
     - En Mac usa el recorte de personas de Apple (Vision), que ya viene en macOS 12+ (pip install pyobjc-framework-Vision).
     - Si no está, usa rembg (pip install rembg onnxruntime), que funciona en Mac y Windows.

Las máscaras se guardan en edicion/trabajo/mascaras/ para que el final no las vuelva a calcular.
Prueba rápida: python segmentar.py "<imagen o video>"  -> guarda <nombre>_mascara.png al lado
"""
import os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

LADO = 640   # se recorta en pequeño (rápido) y la máscara se agranda


class _Vision:
    nombre = "Apple Vision"

    def __init__(self):
        import Vision, Quartz  # noqa: F401
        from Foundation import NSURL
        self.V, self.Q, self.NSURL = Vision, Quartz, NSURL
        self.tmp = Path(tempfile.mkdtemp(prefix="ns_vision_"))
        self.ctx = Quartz.CIContext.contextWithOptions_(None)

    def __call__(self, img):
        V, Q = self.V, self.Q
        ent, sal = self.tmp / "in.png", self.tmp / "out.png"
        img.save(ent)
        req = V.VNGeneratePersonSegmentationRequest.alloc().init()
        req.setQualityLevel_(V.VNGeneratePersonSegmentationRequestQualityLevelAccurate)
        req.setOutputPixelFormat_(getattr(Q, "kCVPixelFormatType_OneComponent8", 1278226488))
        h = V.VNImageRequestHandler.alloc().initWithURL_options_(self.NSURL.fileURLWithPath_(str(ent)), None)
        ok = h.performRequests_error_([req], None)
        if isinstance(ok, tuple):
            ok = ok[0]
        if not ok or not req.results():
            raise RuntimeError("Vision no devolvió máscara")
        ci = Q.CIImage.imageWithCVPixelBuffer_(req.results()[0].pixelBuffer())
        self.ctx.writePNGRepresentationOfImage_toURL_format_colorSpace_options_error_(
            ci, self.NSURL.fileURLWithPath_(str(sal)), Q.kCIFormatL8, Q.CGColorSpaceCreateDeviceGray(), {}, None)
        m = Image.open(sal).convert("L").resize(img.size, Image.BILINEAR)
        return np.asarray(m, np.float32) / 255.0


class _Rembg:
    nombre = "rembg"

    def __init__(self):
        from rembg import new_session, remove
        self.remove = remove
        self.s = new_session(os.environ.get("NS_MODELO_RECORTE", "u2net_human_seg"))

    def __call__(self, img):
        m = self.remove(img, session=self.s, only_mask=True, post_process_mask=False)
        return np.asarray(m.convert("L").resize(img.size, Image.BILINEAR), np.float32) / 255.0


_motor = None


def motor():
    """El mejor recortador disponible en este computador."""
    global _motor
    if _motor is None:
        errores = []
        for cls in ([_Vision] if sys.platform == "darwin" else []) + [_Rembg]:
            try:
                m = cls()
                m(Image.new("RGB", (64, 96), (128, 128, 128)))   # prueba
                _motor = m
                break
            except Exception as e:  # noqa
                errores.append(f"{cls.nombre}: {e}")
        if _motor is None:
            sys.exit("No hay recortador de personas instalado. En Mac: python -m pip install pyobjc-framework-Vision; "
                     "en cualquier sistema: python -m pip install rembg onnxruntime\n" + "\n".join(errores))
        print(f"Recorte de persona con: {_motor.nombre}", flush=True)
    return _motor


def mascara_ia(img):
    """img: PIL RGB de cualquier tamaño. Devuelve float32 HxW (1 = persona)."""
    w, h = img.size
    s = LADO / max(w, h)
    peq = img.resize((max(2, round(w * s)), max(2, round(h * s))), Image.BILINEAR) if s < 1 else img
    m = motor()(peq)
    mi = Image.fromarray((m * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))
    return np.asarray(mi, np.float32) / 255.0


def mascara_chroma(arr, fuerza=1.0):
    """arr: float32 HxWx3 (0-255). Pantalla verde -> máscara (1 = persona) y la imagen sin el reflejo verde."""
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    verde = g - np.maximum(r, b)
    a0, a1 = 18 / fuerza, 70 / fuerza
    alfa = 1 - np.clip((verde - a0) / (a1 - a0), 0, 1)
    limpio = arr.copy()
    limpio[..., 1] = np.minimum(g, np.maximum(r, b) + 8)   # quita el verde que rebota en la piel/ropa
    return alfa.astype(np.float32), limpio


class Cache:
    """Máscaras por cuadro del clip original, guardadas en disco y suavizadas en el tiempo (sin parpadeo)."""

    def __init__(self, carpeta):
        self.d = Path(carpeta)
        self.d.mkdir(parents=True, exist_ok=True)
        self.prev = None

    def obtener(self, idx, img):
        p = self.d / f"{idx:06d}.png"
        if p.is_file():
            m = np.asarray(Image.open(p).convert("L").resize(img.size, Image.BILINEAR), np.float32) / 255.0
        else:
            m = mascara_ia(img)
            if self.prev is not None and self.prev.shape == m.shape:
                m = 0.65 * m + 0.35 * self.prev
            Image.fromarray((m * 255).astype(np.uint8)).save(p)
        self.prev = m
        return m


if __name__ == "__main__":
    src = Path(sys.argv[1])
    if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        img = Image.open(src).convert("RGB")
    else:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(src), "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True, check=True).stdout
        import io
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    m = mascara_ia(img)
    out = src.with_name(src.stem + "_mascara.png")
    Image.fromarray((m * 255).astype(np.uint8)).save(out)
    print("Máscara:", out)
