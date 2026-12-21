# Skill de Claude: edición de video Next Step

Skill para Claude Code que edita los videos de **Next Step** (reels, TikTok, testimonios, aliados, YouTube largo y VSL) con su estilo de marca, y escribe ideas, ganchos, guiones y captions con el método de storytelling de Carlos Araujo. Puede investigar temas en Reddit con Perplexity.

## Instalar (un solo comando, en la Terminal del Mac)
```bash
curl -fsSL https://raw.githubusercontent.com/carlosdarainfo/skill-next-step-edicion-video/main/instalar.sh | bash
```
Revisa lo que ya tienes (Python, Whisper, ffmpeg) e instala solo lo que falta. Para actualizar, se corre el mismo comando.

**Si se lo pides a Claude:** pégale este link y dile "instala esta skill". Claude: corre el comando de arriba (o, si ya clonaste el repo, `bash instalar.sh`) y después `python3 ~/.claude/skills/next-step-edicion-video/edicion/verificar.py`.

## Qué hace
- **Edita solo:** transcribe con Whisper, corta silencios y tomas repetidas, pone subtítulos al ritmo de la voz, zooms, transiciones, efectos de sonido y textos con la firma Next Step (blanco/negro/azul #1E9BFF, letra Inter).
- **Videos en inglés → subtítulos en español.**
- **Efectos de agencia grande:** cambiar el fondo detrás de la persona (tela verde o recorte con IA), texto gigante detrás de la persona, clips de Malta en recuadro, pantalla completa, dividida o triple, cifras gigantes, comparaciones de precios, visor REC, blanco y negro → color, CTA.
- **Formatos:** vertical (Reels/TikTok/Shorts), horizontal (YouTube/VSL con capítulos y .srt), cuadrado y 4:5.
- **Preview liviano** para aprobar (página local y, si está disponible, artifact de Claude) y luego el **final** 1080x1920 / 1920x1080.
- **Contenido:** ideas, ganchos, guiones con marcas de edición, captions y anuncios.

## Uso
Abre Claude (pestaña Code) en tu carpeta de Next Step y pide en palabras normales. Ver `GUIA-DE-PROMPTS.md`.

## Estructura
- `SKILL.md`: instrucciones para Claude.
- `referencias/`: estilo de marca, flujo de edición, formato del plan, YouTube, guiones, Perplexity y análisis de la competencia.
- `edicion/`: los scripts (Python + ffmpeg), fuentes Inter (licencia OFL) y efectos de sonido propios.
- `plantillas/CONTEXTO-NS.md`: memoria de trabajo que se crea en tu carpeta.

Hecha por Carlos Araujo para Next Step. Los efectos de sonido son sintetizados (sin derechos de terceros). Inter © The Inter Project Authors (SIL Open Font License).
