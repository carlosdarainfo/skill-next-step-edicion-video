# Investigar ideas con Perplexity (Reddit y más) para tener contenido todo el tiempo

La idea: cuando Giancarlo pida "dame ideas", "qué está preguntando la gente", "investiga X" o "contenido para esta semana", tú buscas con Perplexity lo que la gente real pregunta y se queja (sobre todo en Reddit), y lo conviertes en ganchos y guiones con `guiones-y-ganchos.md`.

## 1. Conectar Perplexity (una sola vez, en su Mac)
**Opción A, recomendada (sin API key, inicia sesión con su cuenta de Perplexity).** Que la corra en la Terminal:
```bash
claude mcp add --scope user --transport http perplexity https://api.perplexity.ai/mcp
```
Después, en Claude: escribir `/mcp`, elegir **perplexity** y **Authenticate**. Se abre el navegador para iniciar sesión en Perplexity (lo hace él; tú no escribas su clave).

**Opción B (con API key de Perplexity, de su cuenta en perplexity.ai → API).** Necesita Node (`brew install node`):
```bash
claude mcp add --scope user perplexity --env PERPLEXITY_API_KEY="SU_API_KEY" -- npx -y @perplexity-ai/mcp-server
```
La API key la pega él en la Terminal; nunca la guardes en archivos de la skill ni en el chat.

**Probar:** reiniciar Claude y preguntar "¿qué herramientas de Perplexity tienes?". Deben aparecer herramientas de búsqueda / ask / research / reason. Si no aparecen, revisar con `claude mcp list`.
Si la conexión cambió, la guía oficial está en docs.perplexity.ai (Integrations → MCP server / Claude Code).

## 2. Cómo investigar
- **Usa la herramienta de investigación profunda** (la de "research") para temas amplios; la de búsqueda para datos puntuales.
- **Pide fuentes de Reddit explícitamente** y pide citas textuales con link. Ejemplos de consultas:
  - "Busca en reddit.com (r/malta, r/expats, r/IWantOut, r/digitalnomad, r/languagelearning, r/colombia, r/vzla, r/mexico) las preguntas y quejas más repetidas de 2026 sobre mudarse a Malta para estudiar inglés y trabajar. Dame 15 citas textuales con link, agrupadas por tema (costos, alojamiento, trabajo, visa, clima, soledad, estafas de agencias)."
  - "¿Qué cuesta realmente vivir en Malta en 2026 para un estudiante (arriendo compartido, comida, transporte, salidas)? Solo fuentes de los últimos 12 meses, con link."
  - "¿Qué les sorprendió más a los latinos que se fueron a Malta? Busca en Reddit, TikTok y foros. Cosas graciosas, raras y duras."
  - "Errores más comunes de quienes se fueron a estudiar a Europa con agencia; qué les prometieron y no se cumplió."
  - "Comparación Malta vs Irlanda vs España para estudiar inglés y trabajar en 2026: costos, permiso de trabajo, salario mínimo, facilidad de visa. Fuentes oficiales."
- **Para datos que van a salir en pantalla** (precios, reglas de visa, horas de trabajo permitidas): exige fuente oficial (gobierno de Malta, Identità, Jobsplus, embajada) y fecha. Si no hay fuente oficial reciente, dilo y pide confirmación a Giancarlo. Las reglas de visa cambian: nunca las des por seguras.

## 3. De la investigación al contenido
Entrega siempre en este formato (en un archivo `ideas/AAAA-MM-DD-tema.md` de su carpeta de trabajo):
1. **Lo que encontramos:** 5-10 hallazgos con cita y link.
2. **Ideas de video por pilar** (1. "No quiero que la cagues", 2. "Unos tragos y hablar paja", 3. "Tú no sabes esto, peeero…"): 3-5 por pilar, cada una con gancho + formato (a cámara, Spider-Man, testimonio, comparación) + qué clips de Malta necesita.
3. **El mejor guion completo** (con marcas de edición) + caption.
4. **Preguntas de la gente para responder** en formato "esta pregunta es muy buena" (ideal para retargeting).

## 4. Rutina sugerida (si la quiere)
"Dame el contenido de la semana": investigación en Reddit de lo último del mes → 7 ideas (2 por pilar + 1 testimonio) → 2 guiones completos → captions. Él graba; cuando suba los clips, la edición sigue el guion.

## Sin Perplexity
Si no está conectado, usa la búsqueda web que tengas disponible con las mismas consultas, y dile cómo conectarlo (sección 1).
