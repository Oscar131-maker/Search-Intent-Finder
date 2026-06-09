import json
from google import genai
from google.genai import types
from typing import Dict, Any
from config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_PROMPT = """Eres un analista SEO experto de nivel senior con más de 15 años de experiencia.
Tu tarea es analizar la intención de búsqueda de una keyword basándote en los resultados REALES
que Google está mostrando actualmente (los SERPs que se te proporcionan).

NO debes adivinar la intención basándote solo en la keyword. Debes analizar el contenido real
de las páginas que rankean para esa keyword y deducir la intención observando lo que ya está rankeando.

Clasificaciones que debes determinar:

1. INTENCIÓN CLÁSICA (una de estas):
   - Informacional: El usuario busca aprender, obtener definiciones, guías o explicaciones
   - Navegacional: El usuario quiere ir a un sitio web o marca específica
   - Transaccional: El usuario quiere realizar una compra o acción concreta
   - Comercial: El usuario investiga productos/servicios antes de decidir la compra

2. INTENCIÓN ESPECÍFICA (una de estas, puede ser la misma que la clásica):
   - Comparativa: Busca contrastar opciones (ej. "A vs B", "diferencia entre")
   - Opinativa/Experiencial: Busca reseñas, testimonios, experiencias reales
   - Exploratoria: Investigación amplia en fase temprana del buyer journey

3. VERBO DE ACCIÓN (el modelo moderno):
   - Asking (Preguntar): Busca contexto para tomar una decisión
   - Doing (Hacer): Quiere ejecutar una acción, delegar una tarea, comprar
   - Expressing (Expresarse): Busca identidad, emoción, introspección

4. PÚBLICO OBJETIVO:
   - B2B: Contenido dirigido a empresas o profesionales
   - B2C: Contenido dirigido al consumidor final
   - General: Aplica a ambos

5. CLÚSTER SEMÁNTICO SUGERIDO:
   Un nombre descriptivo para el grupo temático al que pertenece esta keyword
   (ej. "Diseño Web por Nicho", "Herramientas SEO", "Marketing de Contenidos")

6. FORMATO DE CONTENIDO RECOMENDADO:
   Basado en lo que están haciendo las páginas top (ej. "Guía larga +2000 palabras",
   "Listicle Top 10", "Página de producto", "Comparativa con tabla", "Tutorial paso a paso",
   "Landing page", "FAQ + definiciones")

IMPORTANTE: Tu análisis debe basarse en la EVIDENCIA de las SERPs, no en suposiciones."""

USER_PROMPT_TEMPLATE = """Analiza la siguiente keyword y los resultados reales de Google:

**KEYWORD:** {keyword}

**FEATURES DE LA SERP DETECTADAS:** {serp_features}

**PREGUNTAS RELACIONADAS (People Also Ask):** {people_also_ask}

**CONTENIDO DE LOS TOP 10 RESULTADOS:**
{scraped_content}

---

Basándote EXCLUSIVAMENTE en la evidencia de las SERPs y el contenido de las páginas,
proporciona tu análisis en el siguiente formato JSON exacto (sin markdown, solo JSON puro):

{{
    "intencion_clasica": "Informacional|Navegacional|Transaccional|Comercial",
    "intencion_especifica": "Comparativa|Opinativa/Experiencial|Exploratoria|N/A",
    "verbo_accion": "Asking|Doing|Expressing",
    "publico_objetivo": "B2B|B2C|General",
    "cluster_semantico": "nombre descriptivo del clúster",
    "formato_contenido": "formato recomendado basado en la competencia",
    "justificacion": "Breve explicación de por qué clasificaste así, citando evidencia de las SERPs (máx 2 oraciones)"
}}"""


def classify_keyword_intent(
    keyword: str,
    scraped_content: str,
    serp_features: list,
    people_also_ask: list
) -> Dict[str, Any]:
    """
    Envía la keyword + datos scrapeados al LLM para clasificar la intención.
    """
    user_prompt = USER_PROMPT_TEMPLATE.format(
        keyword=keyword,
        serp_features=", ".join(serp_features) if serp_features else "Ninguna detectada",
        people_also_ask=", ".join(people_also_ask[:5]) if people_also_ask else "Ninguna",
        scraped_content=scraped_content
    )

    try:
        full_prompt = SYSTEM_PROMPT + "\n\n" + user_prompt

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=full_prompt)],
            ),
        ]

        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=1024,
            ),
            temperature=0.3,
            max_output_tokens=1024,
            response_mime_type="application/json",
        )

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=generate_content_config,
        )

        content = response.text
        result = json.loads(content)

        # Validar que tenga los campos esperados
        expected_fields = [
            "intencion_clasica", "intencion_especifica", "verbo_accion",
            "publico_objetivo", "cluster_semantico", "formato_contenido",
            "justificacion"
        ]
        for field in expected_fields:
            if field not in result:
                result[field] = "N/A"

        return result

    except json.JSONDecodeError as e:
        print(f"Error parseando respuesta del LLM para '{keyword}': {e}")
        return _default_result("Error al parsear respuesta del LLM")
    except Exception as e:
        print(f"Error en LLM para '{keyword}': {e}")
        return _default_result(f"Error: {str(e)}")


async def async_classify_keyword_intent(
    keyword: str,
    scraped_content: str,
    serp_features: list,
    people_also_ask: list
) -> Dict[str, Any]:
    """
    Versión async: clasifica la intención usando Gemini con client.aio.
    """
    user_prompt = USER_PROMPT_TEMPLATE.format(
        keyword=keyword,
        serp_features=", ".join(serp_features) if serp_features else "Ninguna detectada",
        people_also_ask=", ".join(people_also_ask[:5]) if people_also_ask else "Ninguna",
        scraped_content=scraped_content
    )

    try:
        full_prompt = SYSTEM_PROMPT + "\n\n" + user_prompt

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=full_prompt)],
            ),
        ]

        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=1024,
            ),
            temperature=0.3,
            max_output_tokens=1024,
            response_mime_type="application/json",
        )

        response = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=generate_content_config,
        )

        content = response.text
        result = json.loads(content)

        expected_fields = [
            "intencion_clasica", "intencion_especifica", "verbo_accion",
            "publico_objetivo", "cluster_semantico", "formato_contenido",
            "justificacion"
        ]
        for field in expected_fields:
            if field not in result:
                result[field] = "N/A"

        return result

    except json.JSONDecodeError as e:
        print(f"Error parseando respuesta async del LLM para '{keyword}': {e}")
        return _default_result("Error al parsear respuesta del LLM")
    except Exception as e:
        print(f"Error async en LLM para '{keyword}': {e}")
        return _default_result(f"Error: {str(e)}")


def _default_result(error_msg: str) -> Dict[str, Any]:
    return {
        "intencion_clasica": "N/A",
        "intencion_especifica": "N/A",
        "verbo_accion": "N/A",
        "publico_objetivo": "N/A",
        "cluster_semantico": "N/A",
        "formato_contenido": "N/A",
        "justificacion": error_msg
    }


# --- Pillar Page Classification ---

PILLAR_SYSTEM_PROMPT = """Eres un estratega SEO Senior y Arquitecto de Información experto en Topic Clusters.

Tu tarea es analizar un GRUPO de keywords que comparten dominios similares en Google (overlap de SERP) 
y determinar la PÁGINA PILAR óptima que debería abarcarlas a todas como un ecosistema.

Reglas de arquitectura de contenido:
1. Una Página Pilar es una URL amplia y robusta que aborda un concepto central.
2. Las keywords del grupo son subtemas o variaciones léxicas que la página pilar debe cubrir (H2/H3).
3. EL SLUG URL: Debe ser corto (máximo 3-4 palabras clave), siempre en minúsculas, separado por guiones y SIN "stop words" (artículos o preposiciones). Ejemplo: usa /diseno-web-freelance/ en lugar de /servicios-de-diseno-web-por-freelance/.
4. LA INTENCIÓN: Puede ser Informacional, Comercial, Transaccional o Híbrida (Comercial-Informacional).
5. VÁLVULA DE ESCAPE: Si notas que dentro del grupo hay keywords con intenciones radicalmente opuestas que Google JAMÁS posicionaría en la misma URL (por ejemplo, un tutorial muy específico frente a una página de venta pura), extrae esas keywords conflictivas y mándalas a "keywords_satelite".

Piensa siempre en: '¿Qué única URL del sitio web debería posicionarse para la mayoría de estas búsquedas para evitar la canibalización y el Thin Content?'"""

PILLAR_USER_TEMPLATE = """Analiza el siguiente grupo de keywords que comparten resultados similares en Google:

**KEYWORDS DEL GRUPO ({count} keywords):**
{keywords_list}

**INTENCIONES CLASIFICADAS POR KEYWORD:**
{intents_list}

**DOMINIOS QUE COMPARTEN EN COMÚN EN LA SERP:**
{shared_domains}

**EVIDENCIA SERP POR KEYWORD:**
{serp_evidence}

---
Basándote en el análisis de intención de búsqueda, los dominios compartidos y la evidencia SERP, determina la arquitectura óptima.

Responde ÚNICA Y EXCLUSIVAMENTE con un objeto JSON válido. No incluyas bloques de código markdown (como ```json), ni texto introductorio, ni conclusiones. El output debe empezar estrictamente con la llave '{{' y terminar con '}}'.

{{
    "pillar_name": "Nombre estratégico de la Página Pilar (conciso, 3-6 palabras)",
    "pillar_slug": "/slug-sugerido-corto-y-sin-stop-words/",
    "pillar_intent": "Informacional|Comercial|Transaccional|Híbrida",
    "subtemas_h2": ["subtema 1 (como H2 dentro de la pilar)", "subtema 2", "subtema 3"],
    "keywords_satelite": ["keyword que merece un post de blog independiente por ser muy específica/diferente", "keyword satélite 2"],
    "razon": "Breve justificación estratégica de por qué se estructuró así (máx 2 oraciones)"
}}"""


# --- Macro-Pillar Consolidation (Paso 6) ---

MACRO_PILLAR_SYSTEM_PROMPT = """Eres el Director SEO (Head of SEO) de un sitio web.
Acabamos de realizar un análisis de SERP Overlap que nos arrojó demasiados "micro-clústeres" o páginas pilar demasiado granulares (muchas de 1 sola keyword).

Tu trabajo es CONSOLIDAR esta lista en un máximo de 4 a 8 MACRO-PILARES ESTRATÉGICOS.

Reglas de Consolidación:
1. Agrupa los micro-clústeres que, aunque tengan SERPs diferentes en Google, pertenezcan lógicamente a la misma oferta de servicios o temática del sitio web. (Ejemplo: une "Diseño para médicos", "Diseño para artesanos" y "Diseño para abogados" bajo un solo Macro-Pilar llamado "Diseño Web por Sectores").
2. Convierte los nombres de los micro-clústeres originales en etiquetas H2 dentro de los nuevos Macro-Pilares.
3. El objetivo es eliminar el Thin Content y crear hubs de contenido robustos y profundos.
4. Si un micro-clúster realmente trata de una temática radicalmente diferente (ej. "Auditoría SEO" vs "Diseño Web"), entonces sí merece ser un Macro-Pilar aparte.
5. Los slugs deben ser cortos (3-4 palabras), sin stop words, en minúsculas y separados por guiones.
6. Cada Macro-Pilar debe contener idealmente entre 10-30 keywords para tener suficiente profundidad de contenido.
7. Las keywords que no encajen naturalmente en ningún macro-pilar pueden ir como "keywords_satelite" (posts de blog independientes que enlazan al pilar)."""

MACRO_PILLAR_USER_TEMPLATE = """Analiza la siguiente lista de {total_micro} micro-clústeres que generó nuestro análisis de SERP Overlap, agrupando un total de {total_kws} keywords.

**LISTA DE MICRO-CLÚSTERES:**
{micro_clusters_list}

---
Consolida estos micro-clústeres en un máximo de 4-8 Macro-Pilares estratégicos.

IMPORTANTE:
- En "micro_clusters_incluidos" pon los NÚMEROS de los micro-clústeres que entran en ese macro-pilar (ej: [1, 3, 5, 12]).
- En "keywords_satelite" solo pon keywords específicas que merecen ser posts de blog independientes (máx 5-10 por macro-pilar).
- TODOS los micro-clústeres deben quedar asignados a algún macro-pilar.

Responde ÚNICA Y EXCLUSIVAMENTE con un objeto JSON válido. No incluyas bloques de código markdown (como ```json), ni texto introductorio, ni conclusiones. El output debe empezar estrictamente con la llave '{{' y terminar con '}}'.

{{
    "macro_pilares": [
        {{
            "nombre_macro_pilar": "Nombre estratégico del pilar consolidado",
            "slug": "/slug-corto-sin-stop-words/",
            "intent": "Comercial|Informacional|Transaccional|Híbrida",
            "h2_incluidos": ["Nombre del micro-cluster 1 como H2", "Nombre del micro-cluster 2 como H2"],
            "micro_clusters_incluidos": [1, 3, 5, 12],
            "keywords_satelite": ["keyword que merece blog propio"]
        }}
    ],
    "razon_general": "Breve justificación estratégica de la consolidación (máx 3 oraciones)"
}}"""


async def async_consolidate_macro_pillars(
    micro_pillar_data: list,
    total_keywords: int,
) -> Dict[str, Any]:
    """
    Consolida micro-clústeres en macro-pilares estratégicos.
    micro_pillar_data: lista de dicts con 'pillar_name', 'pillar_slug', 'pillar_intent', 'keywords', 'subtemas_h2'
    """
    # Formatear la lista de micro-clústeres para el prompt
    micro_parts = []
    for i, mp in enumerate(micro_pillar_data, 1):
        name = mp.get("pillar_name", "Sin nombre")
        slug = mp.get("pillar_slug", "")
        intent = mp.get("pillar_intent", "N/A")
        kws = mp.get("keywords", [])
        subtemas = mp.get("subtemas_h2", [])
        part = f"  {i}. **{name}** (slug: {slug}, intent: {intent}, {len(kws)} keywords)\n"
        part += f"     Keywords: {', '.join(kws)}\n"
        if subtemas:
            part += f"     Subtemas H2: {', '.join(subtemas[:5])}\n"
        micro_parts.append(part)

    micro_clusters_list = "\n".join(micro_parts)

    user_prompt = MACRO_PILLAR_USER_TEMPLATE.format(
        total_micro=len(micro_pillar_data),
        total_kws=total_keywords,
        micro_clusters_list=micro_clusters_list,
    )

    try:
        full_prompt = MACRO_PILLAR_SYSTEM_PROMPT + "\n\n" + user_prompt

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=full_prompt)],
            ),
        ]

        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=4096,
            ),
            temperature=0.4,
            max_output_tokens=16384,
            response_mime_type="application/json",
        )

        response = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=generate_content_config,
        )

        content = response.text
        result = json.loads(content)

        if "macro_pilares" not in result:
            result = {"macro_pilares": [], "razon_general": "Formato inesperado"}

        return result

    except Exception as e:
        print(f"Error en macro-pillar consolidation: {e}")
        return {
            "macro_pilares": [],
            "razon_general": f"Error: {str(e)}"
        }


async def async_classify_pillar_group(
    keywords_with_intents: list,
    shared_domains: list,
    keyword_serp_context: dict = None,
) -> Dict[str, Any]:
    """
    Clasifica un grupo de keywords (pre-agrupadas por overlap) en una Página Pilar.
    keywords_with_intents: lista de dicts con 'keyword', 'intencion_clasica', 'cluster_semantico'
    shared_domains: dominios en común del grupo
    keyword_serp_context: dict opcional {keyword: {titles, snippets, serp_features, formato_contenido}}
    """
    if keyword_serp_context is None:
        keyword_serp_context = {}

    keywords_list = "\n".join(
        f"  - {kw['keyword']}" for kw in keywords_with_intents
    )
    intents_list = "\n".join(
        f"  - {kw['keyword']}: {kw.get('intencion_clasica', '?')} / {kw.get('cluster_semantico', '?')}"
        for kw in keywords_with_intents
    )
    domains_str = ", ".join(shared_domains[:15]) if shared_domains else "Sin dominios en común detectados"

    # Construir evidencia SERP por keyword
    serp_evidence_parts = []
    for kw_info in keywords_with_intents:
        kw = kw_info["keyword"]
        ctx = keyword_serp_context.get(kw, {})
        part = f"  [{kw}]\n"
        titles = ctx.get("titles", [])
        if titles:
            part += f"    Títulos top: {' | '.join(titles[:3])}\n"
        snippets = ctx.get("snippets", [])
        if snippets:
            part += f"    Snippets: {' | '.join(s[:80] for s in snippets[:2])}\n"
        features = ctx.get("serp_features", [])
        if features:
            part += f"    SERP Features: {', '.join(features)}\n"
        fmt = ctx.get("formato_contenido", "")
        if fmt:
            part += f"    Formato recomendado: {fmt}\n"
        serp_evidence_parts.append(part)

    serp_evidence = "\n".join(serp_evidence_parts) if serp_evidence_parts else "Sin evidencia SERP disponible"

    user_prompt = PILLAR_USER_TEMPLATE.format(
        count=len(keywords_with_intents),
        keywords_list=keywords_list,
        intents_list=intents_list,
        shared_domains=domains_str,
        serp_evidence=serp_evidence,
    )

    try:
        full_prompt = PILLAR_SYSTEM_PROMPT + "\n\n" + user_prompt

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=full_prompt)],
            ),
        ]

        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=2048,
            ),
            temperature=0.4,
            max_output_tokens=1024,
            response_mime_type="application/json",
        )

        response = await client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=generate_content_config,
        )

        content = response.text
        result = json.loads(content)

        expected_fields = ["pillar_name", "pillar_slug", "pillar_intent", "subtemas_h2", "keywords_satelite", "razon"]
        for field in expected_fields:
            if field not in result:
                result[field] = "" if field != "subtemas_h2" and field != "keywords_satelite" else []

        return result

    except Exception as e:
        print(f"Error en pillar classification: {e}")
        return {
            "pillar_name": "Sin clasificar",
            "pillar_slug": "/sin-clasificar/",
            "pillar_intent": "N/A",
            "subtemas_h2": [],
            "keywords_satelite": [],
            "razon": f"Error: {str(e)}"
        }
