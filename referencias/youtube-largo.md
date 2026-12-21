# YouTube largo y VSL (formato horizontal)

Para los videos de YouTube y el VSL (video de ventas, previsto para ~febrero 2027). Mismo motor, otro ritmo.

## Cómo grabar (decírselo a Giancarlo antes)
- **Horizontal** (celular acostado o cámara), 1080p o 4K, 30 fps. Luz de frente, micrófono de solapa.
- Puede grabar **todo en una toma larga** y repetir las frases que le salgan mal: el borrador corta los silencios y tú quitas las repeticiones.
- B-roll de Malta en horizontal también, y capturas de pantalla (costos, mapas, páginas oficiales) en PNG.

## Flujo
```bash
<py> <skill>/edicion/transcribir.py "<v>"
<py> <skill>/edicion/autoplan.py "<v>" --formato horizontal --pausa 0.6
```
- En horizontal el borrador no pone transiciones (en YouTube se ve mejor el corte seco) y el zoom alterno es más suave (1.0 / 1.1).
- **Quita las tomas repetidas** con cuidado: en un video largo hay muchas. Busca `_texto` casi iguales seguidos y deja el último.
- **Capítulos:** un elemento `capitulo` (1-1,5 s, pantalla negra con número azul y título) al empezar cada parte. Anota también los minutos para la descripción de YouTube.
- **Ritmo:** algo visual cada 5-10 s (no cada 2-4 como en reels): clip de Malta en `pip` (a un lado), una cifra, una comparación, una etiqueta con el lugar, una captura con `imagen`.
- **Subtítulos:** en YouTube normalmente se suben aparte. Pon `"subtitulos": {"activo": false}` y sube el `.srt` que sale en `Final/`. Si es un clip para redes, déjalos.
- El render es más largo (≈4-5 min de preview por cada 5 min de video). Córrelo en segundo plano. Para un video de más de 10 min, sácale primero un preview de los primeros 2-3 minutos (copia el plan dejando solo esos cortes) para aprobar el estilo.

## VSL (video de ventas)
Estructura recomendada (adaptarla al guion que se escriba con `guiones-y-ganchos.md`):
1. **Gancho con el conflicto** (0-15 s): el dolor del que quiere irse y no sabe cómo, o el que se fue mal asesorado.
2. **El final al principio:** cómo se ve la vida en Malta cuando sale bien (b-roll real, testimonios cortos).
3. **Quién es Giancarlo** (migrante, familia de migrantes: "somos la ayuda que nos hubiera gustado recibir").
4. **Las 3-5 verdades incómodas** (capítulos), cada una con prueba (cifras, capturas, testimonio).
5. **La oferta y el acompañamiento** ("We got you all the way").
6. **CTA único** (WhatsApp / agenda), repetido al final con `cta`.
Cada parte = un capítulo. Testimonios en inglés → subtítulos en español aunque el VSL no los lleve en el resto.

## Miniatura (thumbnail)
Si la pide: saca un cuadro del video con buena expresión (`ffmpeg -ss <s> -i clip -frames:v 1 cara.jpg`), y compón con `textos.py` (función `titulo` o `cifra`) sobre fondo recortado: 3-4 palabras máximo, una en azul.
