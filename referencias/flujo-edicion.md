# Flujo de edición (reels, TikTok, testimonios, aliados)

`<py>` = `<skill>/.venv/bin/python` (o `python3`). `<v>` = la carpeta del video. Los scripts están en `<skill>/edicion/`.

## Cómo organiza Giancarlo el material
Una carpeta por video (por ejemplo `Contenido/2027-01 Malta precios/`):
- **Quien habla:** `1.MOV`, `2.MOV`, `3.MOV`… en orden (una toma o idea por archivo). Si es una sola toma larga, `1.MOV` y listo.
- **Malta y apoyos:** cualquier nombre que diga qué es: `sliema playa.mp4`, `valletta noche.mov`, `apartamento.jpg`, `poster spiderman.jpg`, `captura visa.png`.
- Si te pasa los clips con otros nombres (IMG_4512.MOV), propón cómo renombrarlos según su contenido (mira las miniaturas) y hazlo al tener su sí.

## 1. Ver y escuchar (2 comandos)
```bash
<py> <skill>/edicion/transcribir.py "<v>"
<py> <skill>/edicion/miniaturas.py "<v>"
```
- `edicion/transcripcion.md`: el texto de cada clip, el **idioma** detectado y el segundo de cada palabra. ⚠ = Whisper no está seguro: revisa nombres propios (Sliema, Gżira, St Julian's, nombres de escuelas).
- `edicion/miniaturas/<clip>.jpg`: un cuadro por segundo (casilla k = segundo k). **Ábrelas** para ver encuadre, dónde está la cara (para `centro`), si hay tela verde y qué segundo de cada clip de Malta usar.

## 2. Borrador automático
```bash
<py> <skill>/edicion/autoplan.py "<v>"            # reel vertical (por defecto)
<py> <skill>/edicion/autoplan.py "<v>" --formato horizontal   # YouTube
```
Crea `edicion/video.json` con: silencios cortados (cada tramo hablado = un corte), zoom alterno, transiciones entre tomas distintas, subtítulos con el tiempo de cada palabra y un título de gancho provisional. Cada corte trae `_texto` (lo que dice) y `_idioma`.

## 3. Completar el plan (tu trabajo de editor)
Abre `video.json` y, siguiendo `estilo-next-step.md` (receta del tipo de video) y `plan-video-json.md` (todos los campos):
1. **Borra las tomas repetidas o malas** (cortes con el mismo `_texto` o frases a medias: se queda la última buena).
2. **Reescribe el gancho** (`titulo` del primer corte) con `guiones-y-ganchos.md`: concreto, que diga de qué trata, máx. ~7 palabras, una palabra en `*azul*`.
3. **Traduce** todas las frases `[EN] …` al español (ver abajo).
4. Marca en `*azul*` 1-2 palabras clave por frase en los subtítulos.
5. Agrega lo visual según la receta: fondo/texto detrás en la apertura, clips de Malta cuando se nombra un lugar, cifras cuando dice números, preguntas de sección, emoji, REC, CTA final. Todo a color (blanco y negro solo si Giancarlo lo pide).
6. Ajusta `centro` si la cara no está en [0.5, 0.3] (mira las miniaturas).
7. Golpes de zoom en las palabras fuertes.
Muéstrale a Giancarlo un resumen corto (tabla: segundo · qué se ve · qué texto) y sigue.

## 4. Preview liviano
```bash
<py> <skill>/edicion/renderizar.py "<v>"
```
Sale `edicion/preview.mp4` (mitad de tamaño) y `edicion/preview.html`. Tarda ~1,5 min por cada 20 s de video (más la primera vez que hay recorte con IA). Si `montar.py` dice "ARREGLA ESTO EN video.json", corrige lo que indica y vuelve a correr.
**Muéstraselo:** `open "<v>/edicion/preview.html"` y, si puedes publicar artifacts, publica `preview.html` (como index.html) + `preview.mp4` (archivo aparte) y pásale el link. Pregunta qué cambiar. Cambia solo `video.json` y vuelve a sacar el preview.
**Revísalo tú también antes de mostrarlo:** saca una hoja de cuadros del preview y mírala:
```bash
ffmpeg -v error -y -i "<v>/edicion/preview.mp4" -vf "fps=1,scale=270:-2,tile=6x5:padding=4" -frames:v 1 "<v>/edicion/revision.jpg"
```
Busca: textos que se tapan, subtítulos encima de la cara, recortes feos, cifras mal escritas.

## 5. Final (solo con su "aprobado")
```bash
<py> <skill>/edicion/renderizar.py "<v>" --final --nombre next-step-<tema-corto>
```
Sale en `<v>/Final/`: el MP4 (1080x1920, 30 fps) y el `.srt` con los subtítulos. Dale la ruta de la carpeta (`open "<v>/Final"`).

## 6. Guardar
En `CONTEXTO-NS.md`: video, ruta del final, cambios que pidió. Si una preferencia se repite ("siempre el CTA de WhatsApp", "menos emojis"), súbela a "Preferencias".

## Videos en inglés
- `transcribir.py` marca el idioma de cada clip. `autoplan.py` deja esas frases así: `["[EN] Malta is the best place to study English.", 0.0, 2.16]` (texto, inicio, fin).
- **Tú** reemplazas el texto por la traducción al español, manteniendo inicio y fin: `["*Malta* es el mejor lugar para estudiar inglés.", 0.0, 2.16]`. El renderizador reparte las palabras en grupos de 2-3 a lo largo de ese tiempo.
- Traduce natural (como lo diría un colombiano joven), corto (el español es ~20 % más largo: resume si hace falta), sin perder cifras ni nombres. Si una frase en inglés es muy larga, pártela en dos frases con tiempos intermedios (mira los tiempos de las palabras en `transcripcion.md`).
- `montar.py` no deja renderizar si queda algún `[EN]`.
- El `.srt` del final sale en español (sirve para subirlo a YouTube/Instagram).

## Pantalla verde y recorte con IA
- **Con tela verde:** en el corte pon `"fondo": {"modo": "chroma", "archivo": "…", "desde": …, "hasta": …}`. Limpio y rápido.
- **Sin tela verde:** `"modo": "ia"`. En Mac usa el recorte de Apple (Vision); si no, rembg. La primera vez tarda (≈0,3-1 s por cuadro); queda guardado en `edicion/trabajo/mascaras/` y el final ya no lo repite.
- Para que el recorte con IA salga bien: buena luz, fondo que contraste con la ropa, no taparse con objetos. Si queda un borde feo, prueba `"oscurecer": 0.25` en el fondo o usa texto detrás solo por 2-3 s.

## Si algo falla
- `No encuentro el archivo 'X'`: el nombre en `video.json` no coincide (mayúsculas y extensión no importan; revisa espacios).
- `tiene N palabras y M tiempos`: en una frase con tiempos por palabra, cada palabra (separada por espacio) necesita su tiempo. Los signos sueltos (¿ ? ,) pegados a una palabra cuentan como parte de ella; un signo suelto con espacios cuenta como palabra.
- `falta traducir`: queda un `[EN]`.
- Colores lavados en videos del iPhone: falta `zscale` en ffmpeg (`brew reinstall ffmpeg`).
- `No hay recortador de personas`: corre `bash <skill>/instalar.sh`.
- Los sonidos se regeneran con `<py> <skill>/edicion/sonidos.py <skill>/edicion/sonidos`.
- Para ver todos los estilos de texto: `<py> <skill>/edicion/textos.py muestra.png`.
