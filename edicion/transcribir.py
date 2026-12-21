"""Transcribe los clips de un video con Whisper y saca el tiempo de cada palabra. Detecta el idioma de cada clip.

Uso: python transcribir.py "<carpeta del video>" [--modelo large-v3-turbo] [--todos] [--idioma es|en]

- Por defecto transcribe los clips con nombre de número (1.MOV, 2.MOV...), que son los de quien habla.
  Si no hay ninguno con número, transcribe todos los videos. Con --todos, siempre todos.
- Idioma: se detecta solo por clip. Los clips en inglés quedan marcados "en" y Claude escribe los
  subtítulos en español (ver referencias/flujo-edicion.md, "Videos en inglés").
- Escribe edicion/transcripcion.json (datos) y edicion/transcripcion.md (para leer y armar el plan).

Funciona con cualquiera de estos Whisper (usa el primero que encuentre):
  1. faster-whisper  (pip install faster-whisper)
  2. mlx-whisper     (Mac con chip M1-M4: pip install mlx-whisper, el más rápido en Mac)
  3. openai-whisper  (pip install openai-whisper)
Nota: el audio se decodifica con ffmpeg a 16 kHz mono y se le pasa a Whisper como arreglo (evita el choque de PyAV).
"""
import argparse, json, subprocess
import numpy as np
from comun import rutas, videos, duracion, tiene_audio

SR = 16000
PISTA = ("Next Step, Malta, La Valeta, Sliema, St Julian's, Gozo, Europa, visa, inglés, estudiar, trabajar, "
         "agencia, migrar, Giancarlo, estudiantes, curso, escuela, alojamiento.")
CORRECCION = 0.10   # Whisper marca el inicio de las palabras ~0,1 s antes de cuando se oyen


def audio(ruta):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


class Motor:
    def __init__(self, modelo):
        self.tipo = None
        try:
            from faster_whisper import WhisperModel
            print(f"Whisper: faster-whisper {modelo} (la primera vez descarga el modelo, ~1,5 GB)...", flush=True)
            self.m = WhisperModel(modelo, device="auto", compute_type="int8")
            self.tipo = "faster"
            return
        except ImportError:
            pass
        try:
            import mlx_whisper  # noqa
            self.m = mlx_whisper
            self.repo = {"large-v3-turbo": "mlx-community/whisper-large-v3-turbo", "large-v3": "mlx-community/whisper-large-v3-mlx",
                         "medium": "mlx-community/whisper-medium-mlx", "small": "mlx-community/whisper-small-mlx"}.get(modelo, modelo)
            self.tipo = "mlx"
            print(f"Whisper: mlx-whisper {self.repo}", flush=True)
            return
        except ImportError:
            pass
        try:
            import whisper
            nombre = "turbo" if modelo == "large-v3-turbo" else modelo
            print(f"Whisper: openai-whisper {nombre}", flush=True)
            self.m = whisper.load_model(nombre)
            self.tipo = "openai"
            return
        except ImportError:
            raise SystemExit("No hay Whisper instalado. Corre: python verificar.py  (te dice cómo instalarlo)")

    def transcribir(self, x, idioma):
        """Devuelve (idioma, [ {p, ini, fin, prob} ])."""
        pal = []
        if self.tipo == "faster":
            segs, info = self.m.transcribe(x, language=idioma, word_timestamps=True,
                                           initial_prompt=PISTA if (idioma or "es") == "es" else None, vad_filter=False)
            for s in segs:
                for w in s.words or []:
                    pal.append((w.word, w.start, w.end, w.probability))
            return info.language, pal
        kw = {"word_timestamps": True}
        if idioma:
            kw["language"] = idioma
        if self.tipo == "mlx":
            r = self.m.transcribe(x, path_or_hf_repo=self.repo, **kw)
        else:
            r = self.m.transcribe(x, fp16=False, **kw)
        for s in r.get("segments", []):
            for w in s.get("words", []):
                pal.append((w["word"], w["start"], w["end"], w.get("probability", 1.0)))
        return r.get("language", idioma or "es"), pal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--modelo", default="large-v3-turbo")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--idioma", default=None, help="Forzar idioma (es / en). Por defecto se detecta por clip.")
    args = ap.parse_args()
    R = rutas(args.video)
    todos = videos(R["clips"])
    clips = [v for v in todos if args.todos or v.stem.isdigit()] or todos
    clips = [v for v in clips if tiene_audio(v)]
    if not clips:
        raise SystemExit("No hay clips con audio en la carpeta.")

    motor = Motor(args.modelo)
    datos, md = {}, ["# Transcripción", "", "Tiempos en segundos desde el inicio de cada clip (ya afinados). ⚠ = Whisper no está seguro.", ""]
    for v in clips:
        print(f"Transcribiendo {v.name}...", flush=True)
        idioma, crudo = motor.transcribir(audio(v), args.idioma)
        palabras = []
        for p, a, b, pr in crudo:
            p = p.strip()
            if p:
                a2 = round(min(a + CORRECCION, max(b - 0.05, a)), 2)
                palabras.append({"p": p, "ini": a2, "fin": round(b, 2), "prob": round(float(pr), 2)})
        datos[v.stem] = {"archivo": v.name, "idioma": idioma, "duracion": round(duracion(v), 2), "palabras": palabras}
        aviso = "  **EN INGLÉS: los subtítulos van traducidos al español**" if idioma != "es" else ""
        md += [f"## Clip {v.stem} ({v.name}, {datos[v.stem]['duracion']} s, idioma: {idioma}){aviso}", "",
               "> " + " ".join(w["p"] for w in palabras), "",
               "| ini | fin | palabra | seguridad |", "|---|---|---|---|"]
        md += [f"| {w['ini']:.2f} | {w['fin']:.2f} | {w['p']} | {'⚠ ' if w['prob'] < 0.6 else ''}{w['prob']} |" for w in palabras]
        md.append("")
    (R["edicion"] / "transcripcion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    (R["edicion"] / "transcripcion.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Listo: {R['edicion'] / 'transcripcion.md'}")
    for k, d in datos.items():
        print(f"  clip {k}: {d['idioma']}, {len(d['palabras'])} palabras")


if __name__ == "__main__":
    main()
