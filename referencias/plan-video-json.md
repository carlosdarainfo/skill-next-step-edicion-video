# El plan: `edicion/video.json` (todos los campos)

**Regla de oro de los tiempos:** todo lo que va dentro de un corte (zoom, capas, fondo, bn, rec, frases, elementos, efectos) se escribe en **segundos del clip original**, tal cual aparecen en `transcripcion.md`. No hay que calcular tiempos del video final.

Ejemplo completo y probado: `<skill>/edicion/ejemplos/ejemplo-reel.json`.

## Nivel superior
| Campo | Valores | Qué es |
|---|---|---|
| `formato` | `vertical` (1080x1920), `horizontal` (1920x1080), `cuadrado`, `4x5` | Reels/TikTok = vertical; YouTube = horizontal |
| `fps` | 30 | |
| `corte_y` | px (vertical: 760) | Dónde se divide la pantalla en `dividida` |
| `subtitulos` | `{"activo": true, "tam": 72, "y": 0.70, "max_palabras": 3}` | Opcional. `activo: false` para quitarlos (YouTube con .srt aparte) |
| `cortes` | lista | Un elemento por tramo, en el orden del video |
| `efectos` | `"auto"` (recomendado) o `{"auto": true, "extra": [...]}` | Sonidos automáticos según transiciones y textos |

## Cada corte
| Campo | Ejemplo | Qué es |
|---|---|---|
| `archivo` | `"1.MOV"` o `"1"` | Clip de quien habla |
| `ini`, `fin` | `0.68`, `5.02` | Segundos del clip que se usan |
| `centro` | `[0.5, 0.3]` | Punto (0-1) que el zoom mantiene quieto: la cara |
| `zoom` | `[[0.68, 1.0, "lin"], [5.02, 1.06, "suave"]]` | `[segundo, escala, curva]`. Curvas: `lin`, `suave`, `entra`, `sale`. Golpe: `[2.5,1.0,"lin"],[2.63,1.22,"sale"],[3.2,1.22,"lin"],[3.33,1.0,"sale"]` |
| `capas` | ver abajo | Qué se ve en cada momento |
| `fondo` | ver abajo | Cambiar el fondo detrás de la persona |
| `bn` | `[[0.68, 3.0]]` | Tramos en blanco y negro (al terminar: impacto + "explota" a color). **No usar salvo que Giancarlo lo pida** |
| `rec` | `[[0.76, 2.4]]` | Tramos con visor de cámara REC |
| `frases` | ver abajo | Subtítulos |
| `elementos` | ver abajo | Textos y gráficos |
| `salida` | `{"tipo": "destello"}`, `{"tipo": "zoom"}`, `{"tipo": "barrido", "cuadros": 9, "signo": 1}` | Transición al siguiente corte. Sin `salida` = corte seco (jump cut) |
| `volumen` | `3` | dB extra para la voz de este corte (opcional) |
| `efectos` | `[{"sonido": "boing", "en": 3.4, "db": -12}]` | Sonidos a mano en el segundo X del clip |

### Capas: `[segundo, modo, …]`
| Modo | Formato | Uso |
|---|---|---|
| `full` | `[0.7, "full"]` | Solo quien habla |
| `apoyo` | `[3.0, "apoyo", "sliema playa", 12.0, 0.5]` | Clip/foto de Malta a pantalla completa. `12.0` = segundo del clip de apoyo donde empieza; `0.5` = altura del encuadre (0 arriba, 1 abajo) |
| `pip` | `[3.5, "pip", "valletta", 3.0, {"pos": "arriba", "ancho": 0.62}]` | Recuadro con borde blanco sobre quien habla. `pos`: arriba, abajo, izq, der |
| `dividida` | `[7.4, "dividida", "malta calles", 2.0, 0.5]` | Vertical: apoyo arriba (hasta `corte_y`), persona abajo. Horizontal: apoyo izquierda, persona derecha |
| `triple` | `[5.5, "triple", ["a", "b", "c"], [2, 4, 3], ["Estudiar", "Trabajar", "Viajar"]]` | Tres clips apilados con etiqueta |
Los cambios de capa llevan un destello corto y un clic solos.

### Fondo (la persona recortada sobre otra imagen)
```json
"fondo": {"desde": 0.68, "hasta": 3.0, "modo": "ia", "archivo": "poster.jpg", "zoom": 0.08, "oscurecer": 0.2}
```
`modo`: `ia` (sin tela verde) o `chroma` (tela verde). `archivo`: foto o video (si es video, `"segundo": 4` dice desde dónde). `bn: true`: fondo en blanco y negro (solo si Giancarlo lo pide). `zoom`: acercamiento lento del fondo. `oscurecer`: 0-1 para que resalte la persona. Sin `archivo` = fondo negro.

### Frases (subtítulos)
- En español, con el tiempo de cada palabra (aparecen al ritmo de la voz): `["Esta máquina es una *giro cero,*", [1.14, 1.44, 1.84, 2.54, 2.74, 2.9]]` — tantos tiempos como palabras.
- Traducidas del inglés o de tiempo libre: `["*Malta* es el mejor lugar para estudiar inglés.", 0.0, 2.16]` — texto, inicio, fin.
- `*palabra*` = en azul. Los grupos de 2-3 palabras se arman solos.

### Elementos: `{"tipo": …, "desde": s, "hasta": s, …}`
| Tipo | Campos | Se ve |
|---|---|---|
| `titulo` | `texto` | Gancho: sticker blanco, letra negra, arriba |
| `pregunta` | `texto` | Caja azul (sección) |
| `cifra` | `texto`, `sub` | Número gigante + línea chica arriba. Oculta subtítulos |
| `etiqueta` | `texto`, `sub` | Rótulo negro (nombre/cargo, lugar) |
| `cta` | `texto` | Llamado a la acción al final. Oculta subtítulos |
| `detras` | `texto`, `repetir` (1-3), `color` (blanco/azul/negro), `y` | Texto gigante DETRÁS de la persona (recorte con IA o verde) |
| `emoji` | `texto` ("😱"), `x`, `y`, `tam` | Emoji del sistema con pop |
| `imagen` | `archivo`, `ancho` (px), `rot` | Foto, logo o captura como tarjeta |
| `comparar` | `a: ["Irlanda", "€1.200"]`, `b: ["Malta", "€750"]` | Dos tarjetas: gris vs azul. Oculta subtítulos |
| `capitulo` | `numero`, `texto` | Tarjeta negra a pantalla completa (YouTube) |

Opcionales en todos: `x`, `y` (0-1, centro del elemento), `tam`, `entrada` (`pop`, `sube`, `desliza`, `fade`), `sonido: false` (sin efecto), `tapa_subs` (true/false).
Posiciones por defecto (vertical): título y pregunta arriba (17 %), cifra al centro (40 %), etiqueta abajo (82 %), CTA (78 %), texto detrás arriba (22 %).

## Sonidos automáticos (`"efectos": "auto"`)
destello → clic + impacto · zoom → zoom + whoosh · barrido → whoosh · cambio de capa → clic · título → whoosh + impacto · pregunta → whoosh + clic · cifra → impacto + clic · etiqueta/emoji/imagen → pop · CTA → ding · detrás → whoosh · REC → clic · fin del blanco y negro → impacto.
Sonidos disponibles: `clic`, `impacto`, `zoom`, `whoosh1`, `whoosh2`, `pop`, `ding`, `boing`, `tecla`, `subida`. Volúmenes típicos: clic -9 a -13 dB, impacto -12 a -18, whoosh -13 a -16, pop -12 a -15.
