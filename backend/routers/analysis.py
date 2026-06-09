import os
import json
import uuid
import asyncio
import time
import datetime
import httpx
import pandas as pd
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse
from sse_starlette.sse import EventSourceResponse
from typing import Dict, Any, Optional, Tuple
import re as _re
import unicodedata

from config import UPLOAD_DIR, RESULTS_DIR
from deps import get_current_user
from services.serper_service import async_search_and_extract, get_key_manager
from services.scraper_service import async_scrape_top_results, format_scraped_for_llm
from services.llm_service import async_classify_keyword_intent, async_classify_pillar_group, async_consolidate_macro_pillars
from services.clustering_service import assign_overlap_groups, cluster_for_pillars_tiered
from services.history_service import save_analysis, list_history, get_analysis, rename_analysis, delete_analysis, get_serp_for_keyword, get_analysis_logs

SERP_CONCURRENCY = 5
SCRAPE_CONCURRENCY = 20
LLM_CONCURRENCY = 10

router = APIRouter(prefix="/api", tags=["analysis"], dependencies=[Depends(get_current_user)])

# In-memory store for job progress
jobs: Dict[str, Dict[str, Any]] = {}

MAX_LOGS = 200

# --- Logging (stdout only, Railway captures it) ---


def add_log(job: dict, level: str, message: str):
    """Agrega un log al job + archivo. level: info, warn, error, success"""
    entry = {
        "time": datetime.datetime.now().strftime("%H:%M:%S"),
        "level": level,
        "message": message,
    }
    if "logs" not in job:
        job["logs"] = []
    job["logs"].append(entry)
    if len(job["logs"]) > MAX_LOGS:
        job["logs"] = job["logs"][-MAX_LOGS:]

    log_line = f"[{level.upper()}] {message}"
    try:
        print(f"[{entry['time']}] {log_line}")
    except UnicodeEncodeError:
        print(f"[{entry['time']}] {log_line}".encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


def _normalize(text: str) -> str:
    """Normaliza texto: minúsculas, sin acentos, sin espacios extra, sin caracteres especiales."""
    text = str(text).lower().strip()
    # Eliminar acentos
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    # Eliminar caracteres no alfanuméricos excepto espacios
    text = _re.sub(r"[^a-z0-9\s]", " ", text)
    # Colapsar espacios
    text = _re.sub(r"\s+", " ", text).strip()
    return text


def _smart_detect_column(columns: list, patterns: list[str]) -> Optional[str]:
    """
    Detecta inteligentemente una columna comparando nombres normalizados contra patrones.
    Retorna el nombre original de la columna encontrada o None.
    """
    for col in columns:
        norm = _normalize(col)
        for pattern in patterns:
            if pattern == norm or pattern in norm:
                return col
    return None


# Patrones de detección inteligente de columnas
KEYWORD_PATTERNS = [
    "keyword", "keywords", "key word", "key words",
    "palabra clave", "palabras clave", "palabrasclave", "palabra", "palabras",
    "termino de busqueda", "terminos de busqueda", "termino busqueda", "terminos busqueda",
    "search term", "search terms", "search query", "search queries",
    "query", "queries", "consulta", "consultas",
    "kw", "kws", "terme", "terme de recherche",
    "busqueda", "busquedas",
]

VOLUME_PATTERNS = [
    "volume", "volumen", "vol",
    "search volume", "volumen de busqueda", "volumen busqueda",
    "avg searches", "avg monthly searches", "average searches",
    "monthly searches", "busquedas mensuales",
    "searches", "busquedas",
    "traffic", "trafico", "trafic",
    "search vol", "avg search volume",
    "impressions", "impresiones",
    "msv",
]

CPC_PATTERNS = [
    "cpc", "coste por clic", "costo por clic", "costo por click", "coste por click",
    "cost per click", "cost click",
    "ppc", "bid", "puja",
    "cpc usd", "cpc eur",
    "avg cpc", "average cpc",
    "top of page bid", "top page bid",
    "suggested bid", "puja sugerida",
]


def _detect_excel_columns(df: pd.DataFrame) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Detecta columnas de keyword, volumen y CPC del DataFrame.
    Retorna (keyword_col, volume_col, cpc_col). keyword_col siempre tendrá valor.
    """
    columns = list(df.columns)

    keyword_col = _smart_detect_column(columns, KEYWORD_PATTERNS)
    if keyword_col is None:
        keyword_col = columns[0]  # Fallback: primera columna

    volume_col = _smart_detect_column(columns, VOLUME_PATTERNS)
    cpc_col = _smart_detect_column(columns, CPC_PATTERNS)

    return keyword_col, volume_col, cpc_col


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Sube un archivo Excel y extrae las keywords."""
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Solo se aceptan archivos .xlsx o .xls")

    # Guardar archivo
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.xlsx")
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Leer keywords del Excel con detección inteligente de columnas
    try:
        df = pd.read_excel(file_path)
        keyword_col, volume_col, cpc_col = _detect_excel_columns(df)

        keywords = df[keyword_col].dropna().astype(str).tolist()
        keywords = [kw.strip() for kw in keywords if kw.strip()]

        if not keywords:
            raise HTTPException(status_code=400, detail="No se encontraron keywords en el archivo")

        detected_info = {
            "keyword_column": keyword_col,
            "volume_column": volume_col,
            "cpc_column": cpc_col,
        }
        print(f"[Column Detection] Keyword: '{keyword_col}', Volume: '{volume_col}', CPC: '{cpc_col}'")

        return {
            "file_id": file_id,
            "keyword_column": keyword_col,
            "volume_column": volume_col,
            "cpc_column": cpc_col,
            "keywords": keywords,
            "total": len(keywords),
            "columns": list(df.columns),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al leer el archivo: {str(e)}")


@router.post("/analyze/{file_id}")
async def start_analysis(
    file_id: str,
    limit: int = 0,
    language: str = "es",
    country: str = "es",
):
    """Inicia el análisis SEO de las keywords. limit=0 procesa todas."""
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.xlsx")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Archivo no encontrado")

    # Crear job
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": "starting",
        "progress": 0,
        "total": 0,
        "current_keyword": "",
        "current_step": "",
        "results": [],
        "keywords_data": [],
        "serp_raw_data": {},
        "error": None,
        "result_file": None,
        "file_id": file_id,
        "logs": [],
        "language": language,
        "country": country,
    }

    # Ejecutar análisis como tarea async en el mismo event loop
    asyncio.create_task(async_run_analysis(job_id, file_path, limit))

    return {"job_id": job_id}


async def async_run_analysis(job_id: str, file_path: str, limit: int = 0):
    """Pipeline concurrente de análisis SEO. Procesa múltiples keywords en paralelo."""
    job = jobs[job_id]

    try:
        # Leer keywords con detección inteligente de columnas
        df = pd.read_excel(file_path)
        keyword_col, volume_col, cpc_col = _detect_excel_columns(df)

        keywords = df[keyword_col].dropna().astype(str).tolist()
        keywords = [kw.strip() for kw in keywords if kw.strip()]

        # Extraer datos de volumen y CPC si existen
        kw_volume_map: Dict[str, Any] = {}
        kw_cpc_map: Dict[str, Any] = {}

        if volume_col:
            for _, row in df.iterrows():
                kw = str(row[keyword_col]).strip()
                if kw:
                    val = row[volume_col]
                    kw_volume_map[kw] = val if pd.notna(val) else 0
        if cpc_col:
            for _, row in df.iterrows():
                kw = str(row[keyword_col]).strip()
                if kw:
                    val = row[cpc_col]
                    kw_cpc_map[kw] = val if pd.notna(val) else 0

        if limit > 0:
            keywords = keywords[:limit]

        job["total"] = len(keywords)
        job["status"] = "analyzing"

        # Reset Serper key manager for this job and log status
        serper_km = get_key_manager()
        serper_km.reset()
        add_log(job, "info", f"Serper API: {serper_km.total_keys} key(s) disponibles para rotación")

        add_log(job, "info", f"Inicio del an\u00e1lisis: {len(keywords)} keywords a procesar")
        cols_detected = f"Keyword='{keyword_col}'"
        if volume_col:
            cols_detected += f", Volumen='{volume_col}'"
        if cpc_col:
            cols_detected += f", CPC='{cpc_col}'"
        add_log(job, "info", f"Columnas detectadas: {cols_detected}")
        add_log(job, "info", f"Concurrencia: SERP={SERP_CONCURRENCY}, Scrape={SCRAPE_CONCURRENCY}, LLM={LLM_CONCURRENCY}")

        # Semáforos para controlar concurrencia por servicio
        serp_sem = asyncio.Semaphore(SERP_CONCURRENCY)
        scrape_sem = asyncio.Semaphore(SCRAPE_CONCURRENCY)
        llm_sem = asyncio.Semaphore(LLM_CONCURRENCY)

        completed_count = 0
        all_results = []
        keywords_serp_data = []
        results_lock = asyncio.Lock()

        async def process_keyword(keyword: str, serp_client: httpx.AsyncClient, scrape_client: httpx.AsyncClient):
            nonlocal completed_count

            # PASO 1: Buscar en Serper.dev (max 5 concurrentes)
            async with serp_sem:
                add_log(job, "info", f"[SERP] {keyword}")
                serp_data = await async_search_and_extract(
                    keyword, serp_client,
                    language=job.get("language"),
                    country=job.get("country"),
                )

            # Guardar SERP raw data para sidebar
            job["serp_raw_data"][keyword] = {
                "organic_results": serp_data.get("organic_results", []),
                "serp_features": serp_data.get("serp_features", []),
                "people_also_ask": serp_data.get("people_also_ask", []),
            }

            serp_entry = {
                "keyword": keyword,
                "top_10_domains": serp_data.get("top_10_domains", set())
            }

            if serp_data.get("error"):
                if "keys exhausted" in serp_data["error"].lower():
                    add_log(job, "error", f"[SERP] TODAS las API keys agotadas. Análisis detenido parcialmente.")
                add_log(job, "error", f"[SERP] {keyword}: {serp_data['error']}")
                result_row = {
                    "keyword": keyword,
                    "error": serp_data["error"],
                    "intencion_clasica": "Error",
                    "intencion_especifica": "Error",
                    "verbo_accion": "Error",
                    "publico_objetivo": "Error",
                    "cluster_semantico": "Error",
                    "formato_contenido": "Error",
                    "justificacion": serp_data["error"],
                    "serp_features": "",
                    "top_urls": "",
                    "people_also_ask": "",
                    "volumen": kw_volume_map.get(keyword, ""),
                    "cpc": kw_cpc_map.get(keyword, ""),
                }
                async with results_lock:
                    completed_count += 1
                    job["progress"] = completed_count
                    job["current_keyword"] = keyword
                    job["current_step"] = f"SERP error ({completed_count}/{job['total']})"
                return result_row, serp_entry

            # PASO 2: Scrapear top 10 resultados (max 20 concurrentes)
            async with scrape_sem:
                add_log(job, "info", f"[Scrape] {keyword} \u2192 {len(serp_data['top_10_urls'][:10])} URLs")
                scraped = await async_scrape_top_results(
                    serp_data["top_10_urls"], scrape_client, max_pages=10
                )

            scraped_ok = sum(1 for s in scraped if 'error' not in s)
            scraped_errors = [s for s in scraped if 'error' in s]
            if scraped_ok == 0:
                error_details = "; ".join(f"{s.get('url','?')}: {s.get('error','?')}" for s in scraped_errors[:3])
                add_log(job, "warn", f"[Scrape] {keyword}: ninguna p\u00e1gina scrapeada con \u00e9xito ({len(scraped_errors)} fallos: {error_details})")
            elif scraped_errors:
                error_summary = "; ".join(f"{s.get('url','?').split('/')[2] if '/' in s.get('url','') else '?'}: {s.get('error','')}" for s in scraped_errors[:3])
                add_log(job, "warn", f"[Scrape] {keyword}: {scraped_ok}/{len(scraped)} OK, {len(scraped_errors)} fallos ({error_summary})")

            formatted_content = format_scraped_for_llm(scraped)

            # PASO 3: Clasificar con LLM (max 10 concurrentes)
            async with llm_sem:
                job["current_keyword"] = keyword
                job["current_step"] = f"IA analizando: {keyword}"
                add_log(job, "info", f"[LLM] {keyword}")
                classification = await async_classify_keyword_intent(
                    keyword=keyword,
                    scraped_content=formatted_content,
                    serp_features=serp_data["serp_features"],
                    people_also_ask=serp_data["people_also_ask"]
                )

            if classification.get("justificacion", "").startswith("Error"):
                add_log(job, "error", f"[LLM] {keyword}: {classification['justificacion']}")
            else:
                add_log(job, "success", f"[OK] {keyword} \u2192 {classification.get('intencion_clasica', '?')} / {classification.get('verbo_accion', '?')}")

            result_row = {
                "keyword": keyword,
                "intencion_clasica": classification.get("intencion_clasica", "N/A"),
                "intencion_especifica": classification.get("intencion_especifica", "N/A"),
                "verbo_accion": classification.get("verbo_accion", "N/A"),
                "publico_objetivo": classification.get("publico_objetivo", "N/A"),
                "cluster_semantico": classification.get("cluster_semantico", "N/A"),
                "formato_contenido": classification.get("formato_contenido", "N/A"),
                "justificacion": classification.get("justificacion", "N/A"),
                "serp_features": ", ".join(serp_data["serp_features"]),
                "top_urls": " | ".join(serp_data["top_10_urls"][:10]),
                "people_also_ask": ", ".join(serp_data["people_also_ask"][:3]),
                "volumen": kw_volume_map.get(keyword, ""),
                "cpc": kw_cpc_map.get(keyword, ""),
            }

            async with results_lock:
                completed_count += 1
                job["progress"] = completed_count
                job["current_keyword"] = keyword
                job["current_step"] = f"Completada ({completed_count}/{job['total']})"

            return result_row, serp_entry

        # Ejecutar pipeline concurrente
        async with httpx.AsyncClient(timeout=30.0) as serp_client, \
                   httpx.AsyncClient(
                       headers={
                           "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                         "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                           "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
                           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                       },
                       timeout=15.0,
                       verify=False,
                       follow_redirects=True,
                       limits=httpx.Limits(max_connections=25, max_keepalive_connections=15),
                   ) as scrape_client:

            tasks = [process_keyword(kw, serp_client, scrape_client) for kw in keywords]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        # Procesar resultados
        for r in results:
            if isinstance(r, Exception):
                add_log(job, "error", f"Excepci\u00f3n: {str(r)}")
                continue
            result_row, serp_entry = r
            all_results.append(result_row)
            keywords_serp_data.append(serp_entry)

        # Separar resultados exitosos de errores antes de clustering
        ok_results = [r for r in all_results if r.get("intencion_clasica") != "Error"]
        error_results = [r for r in all_results if r.get("intencion_clasica") == "Error"]
        ok_keywords_set = {r["keyword"] for r in ok_results}
        # Solo pasar keywords exitosas al clustering
        ok_serp_data = [s for s in keywords_serp_data if s["keyword"] in ok_keywords_set]

        # PASO 4: Clustering por overlap de dominios
        add_log(job, "info", f"Clustering: {len(ok_results)} resultados exitosos ({len(error_results)} con error, excluidos de clustering)")
        job["current_step"] = "Agrupando por overlap de dominios"
        job["progress"] = len(keywords)

        overlap_groups = assign_overlap_groups(ok_serp_data)

        # Agregar grupo de overlap a cada resultado
        for result in all_results:
            result["grupo_overlap"] = overlap_groups.get(result["keyword"], 0)

        # PASO 5: Pillar Page Classification (clustering escalonado + LLM enriquecido)
        add_log(job, "info", "Clasificando Páginas Pilar con clustering escalonado...")
        job["current_step"] = "Clasificando Páginas Pilar"

        pillar_groups = cluster_for_pillars_tiered(ok_serp_data, primary_threshold=0.20, merge_threshold=0.10)
        multi_kw_groups = sum(1 for g in pillar_groups if len(g) > 1)
        singleton_groups = sum(1 for g in pillar_groups if len(g) == 1)
        add_log(job, "info", f"Clustering escalonado: {len(pillar_groups)} grupos pilar ({multi_kw_groups} multi-keyword, {singleton_groups} solitarios) de {len(ok_results)} keywords")

        # Construir lookup de dominios por keyword
        kw_domains_map = {entry["keyword"]: entry.get("top_10_domains", set()) for entry in keywords_serp_data}

        # Construir lookup de resultados por keyword
        results_by_kw = {r["keyword"]: r for r in all_results}

        # Construir contexto SERP por keyword para el LLM pilar
        kw_serp_context = {}
        for kw, serp_raw in job.get("serp_raw_data", {}).items():
            organic = serp_raw.get("organic_results", [])
            kw_serp_context[kw] = {
                "titles": [r.get("title", "") for r in organic[:5]],
                "snippets": [r.get("snippet", "") for r in organic[:3]],
                "serp_features": serp_raw.get("serp_features", []),
                "formato_contenido": results_by_kw.get(kw, {}).get("formato_contenido", ""),
            }

        # Clasificar cada grupo con LLM
        pillar_results = {}  # keyword -> pillar_info

        async def classify_pillar(group_keywords: list):
            """Clasifica un grupo de keywords como pilar con contexto SERP enriquecido."""
            # Obtener datos de intención ya clasificada
            kw_intents = []
            for kw in group_keywords:
                r = results_by_kw.get(kw, {})
                kw_intents.append({
                    "keyword": kw,
                    "intencion_clasica": r.get("intencion_clasica", "N/A"),
                    "cluster_semantico": r.get("cluster_semantico", "N/A"),
                })

            # Calcular dominios compartidos del grupo
            domain_sets = [kw_domains_map.get(kw, set()) for kw in group_keywords]
            if domain_sets:
                shared = set.intersection(*domain_sets) if len(domain_sets) > 1 else domain_sets[0]
            else:
                shared = set()

            # Filtrar contexto SERP solo para keywords del grupo
            group_serp_context = {kw: kw_serp_context.get(kw, {}) for kw in group_keywords}

            # Si el grupo es de 1 keyword, no necesita LLM para pillar
            if len(group_keywords) == 1:
                r = results_by_kw.get(group_keywords[0], {})
                return {
                    "pillar_name": r.get("cluster_semantico", group_keywords[0]),
                    "pillar_slug": "",
                    "pillar_intent": r.get("intencion_clasica", "N/A"),
                    "subtemas_h2": [],
                    "keywords_satelite": [],
                    "razon": "Keyword única sin grupo pilar",
                    "keywords": group_keywords,
                }

            add_log(job, "info", f"[Pilar] Clasificando grupo de {len(group_keywords)} keywords: {', '.join(group_keywords[:3])}{'...' if len(group_keywords) > 3 else ''}")
            pillar_info = await async_classify_pillar_group(kw_intents, list(shared), keyword_serp_context=group_serp_context)
            pillar_info["keywords"] = group_keywords
            return pillar_info

        # Ejecutar clasificación de pilares en paralelo (max 5 concurrentes)
        pillar_sem = asyncio.Semaphore(5)

        async def bounded_pillar(group_kws):
            async with pillar_sem:
                return await classify_pillar(group_kws)

        pillar_tasks = [bounded_pillar(g) for g in pillar_groups]
        pillar_classifications = await asyncio.gather(*pillar_tasks, return_exceptions=True)

        # Asignar pilar a cada keyword
        for pillar_info in pillar_classifications:
            if isinstance(pillar_info, Exception):
                add_log(job, "error", f"Error en clasificación de pilar: {pillar_info}")
                continue
            pillar_name = pillar_info.get("pillar_name", "Sin clasificar")
            pillar_slug = pillar_info.get("pillar_slug", "")
            for kw in pillar_info.get("keywords", []):
                pillar_results[kw] = {
                    "pagina_pilar": pillar_name,
                    "pilar_slug": pillar_slug,
                    "pilar_intent": pillar_info.get("pillar_intent", ""),
                    "es_satelite": kw in pillar_info.get("keywords_satelite", []),
                }

        # Agregar datos de pilar a cada resultado
        for result in all_results:
            # Error keywords keep their error status, don't assign pilar
            if result.get("intencion_clasica") == "Error":
                result["pagina_pilar"] = "Error"
                result["pilar_slug"] = ""
                result["tipo_contenido"] = "Error"
                continue
            pi = pillar_results.get(result["keyword"], {})
            result["pagina_pilar"] = pi.get("pagina_pilar", "Sin clasificar")
            result["pilar_slug"] = pi.get("pilar_slug", "")
            result["tipo_contenido"] = "Satélite (Blog)" if pi.get("es_satelite") else "Sección del Pilar"

        # Guardar clasificaciones de pilares para la hoja de arquitectura
        job["pillar_classifications"] = [
            p for p in pillar_classifications if not isinstance(p, Exception)
        ]

        unique_pillars = len(set(r.get("pagina_pilar", "") for r in all_results))
        add_log(job, "success", f"Micro-Arquitectura: {unique_pillars} micro-pilares de {len(pillar_groups)} grupos")

        # PASO 6: Macro-Pillar Consolidation (LLM estratégico)
        add_log(job, "info", f"Consolidando {unique_pillars} micro-pilares en macro-pilares estratégicos...")
        job["current_step"] = "Consolidando Macro-Pilares"

        # Preparar datos de micro-pilares para el LLM
        micro_pillar_data = [
            p for p in pillar_classifications if not isinstance(p, Exception)
        ]

        macro_result = await async_consolidate_macro_pillars(
            micro_pillar_data=micro_pillar_data,
            total_keywords=len(ok_results),
        )

        macro_pilares = macro_result.get("macro_pilares", [])
        add_log(job, "info", f"LLM consolidó en {len(macro_pilares)} macro-pilares: {macro_result.get('razon_general', '')}")

        # Reasignar keywords a macro-pilares
        if macro_pilares:
            # Construir lookup: keyword -> macro-pilar info
            # Resolve micro_clusters_incluidos indices to actual keywords
            macro_lookup = {}
            for mp in macro_pilares:
                mp_name = mp.get("nombre_macro_pilar", "Sin clasificar")
                mp_slug = mp.get("slug", "")
                mp_intent = mp.get("intent", "")
                mp_satelites = set(mp.get("keywords_satelite", []))

                # Resolve keywords from micro-cluster indices (1-indexed)
                cluster_indices = mp.get("micro_clusters_incluidos", [])
                resolved_keywords = []
                for idx in cluster_indices:
                    adj_idx = idx - 1  # Convert 1-indexed to 0-indexed
                    if 0 <= adj_idx < len(micro_pillar_data):
                        resolved_keywords.extend(micro_pillar_data[adj_idx].get("keywords", []))

                # Also support legacy keywords_incluidas format
                resolved_keywords.extend(mp.get("keywords_incluidas", []))

                for kw in resolved_keywords:
                    macro_lookup[kw] = {
                        "macro_pilar": mp_name,
                        "macro_slug": mp_slug,
                        "macro_intent": mp_intent,
                        "es_satelite_macro": kw in mp_satelites,
                    }
                for kw in mp_satelites:
                    if kw not in macro_lookup:
                        macro_lookup[kw] = {
                            "macro_pilar": mp_name,
                            "macro_slug": mp_slug,
                            "macro_intent": mp_intent,
                            "es_satelite_macro": True,
                        }

            add_log(job, "info", f"Macro-pilares resolvieron {len(macro_lookup)} keywords de {len(ok_results)} totales")

            # Construir reverse lookup: micro-pilar -> macro-pilar (para rescatar huérfanas)
            micro_to_macro = {}
            for mp in macro_pilares:
                mp_name = mp.get("nombre_macro_pilar", "Sin clasificar")
                for h2 in mp.get("h2_incluidos", []):
                    micro_to_macro[h2.lower().strip()] = mp_name

            # Actualizar resultados con macro-pilar (skip error keywords)
            orphan_count = 0
            for result in all_results:
                if result.get("intencion_clasica") == "Error":
                    continue
                kw = result["keyword"]
                mi = macro_lookup.get(kw)
                if mi:
                    result["pagina_pilar"] = mi["macro_pilar"]
                    result["pilar_slug"] = mi["macro_slug"]
                    result["tipo_contenido"] = "Satélite (Blog)" if mi["es_satelite_macro"] else "Sección del Pilar"
                else:
                    # Intentar rescatar por micro-pilar name -> macro H2 match
                    current_micro = result.get("pagina_pilar", "")
                    matched_macro = micro_to_macro.get(current_micro.lower().strip())
                    if matched_macro:
                        macro_mp = next((m for m in macro_pilares if m.get("nombre_macro_pilar") == matched_macro), None)
                        if macro_mp:
                            result["pagina_pilar"] = matched_macro
                            result["pilar_slug"] = macro_mp.get("slug", "")
                            continue
                    orphan_count += 1

            if orphan_count:
                add_log(job, "warn", f"{orphan_count} keywords no fueron asignadas a ningún macro-pilar (mantienen micro-pilar)")

            # Guardar macro clasificaciones para la hoja de arquitectura
            job["macro_pillar_data"] = macro_pilares
            job["pillar_classifications"] = micro_pillar_data  # Keep micro for reference

            final_unique = len(set(r.get("pagina_pilar", "") for r in all_results))
            add_log(job, "success", f"Arquitectura Final: {final_unique} Macro-Pilares estratégicos de {len(all_results)} keywords")
        else:
            add_log(job, "warn", "Macro-consolidación no produjo resultados, usando micro-pilares originales")
            job["macro_pillar_data"] = []

        # Generar Excel de resultados
        job["current_step"] = "Generando Excel de resultados"
        result_df = pd.DataFrame(all_results)

        # Ordenar por página pilar y cluster semántico
        result_df = result_df.sort_values(
            by=["pagina_pilar", "cluster_semantico", "grupo_overlap"],
            ascending=True
        )

        # Renombrar columnas para el output
        column_rename = {
            "keyword": "Keyword",
            "volumen": "Volumen",
            "cpc": "CPC",
            "intencion_clasica": "Intención Clásica",
            "intencion_especifica": "Intención Específica",
            "verbo_accion": "Verbo de Acción",
            "publico_objetivo": "Público Objetivo",
            "cluster_semantico": "Clúster Semántico",
            "formato_contenido": "Formato de Contenido",
            "justificacion": "Justificación",
            "serp_features": "SERP Features",
            "top_urls": "Top 10 URLs",
            "people_also_ask": "People Also Ask",
            "grupo_overlap": "Grupo Overlap (Dominios)",
            "pagina_pilar": "Página Pilar",
            "pilar_slug": "Slug Pilar",
            "tipo_contenido": "Tipo Contenido",
        }
        result_df = result_df.rename(columns=column_rename)

        result_file = os.path.join(RESULTS_DIR, f"resultado_{job['file_id']}.xlsx")

        # Escribir con formato
        with pd.ExcelWriter(result_file, engine="openpyxl") as writer:
            result_df.to_excel(writer, index=False, sheet_name="Análisis SEO")

            # Hoja resumen de clústeres
            if "Clúster Semántico" in result_df.columns:
                summary = result_df.groupby("Clúster Semántico").agg(
                    Total_Keywords=("Keyword", "count"),
                    Keywords=("Keyword", lambda x: ", ".join(x)),
                    Verbos=("Verbo de Acción", lambda x: ", ".join(x.unique())),
                    Públicos=("Público Objetivo", lambda x: ", ".join(x.unique())),
                ).reset_index()
                summary.to_excel(writer, index=False, sheet_name="Resumen Clústeres")

            # Hoja de grupos por overlap
            if "Grupo Overlap (Dominios)" in result_df.columns:
                overlap_summary = result_df.groupby("Grupo Overlap (Dominios)").agg(
                    Total_Keywords=("Keyword", "count"),
                    Keywords=("Keyword", lambda x: ", ".join(x)),
                    Clústeres=("Clúster Semántico", lambda x: ", ".join(x.unique())),
                ).reset_index()
                overlap_summary.to_excel(writer, index=False, sheet_name="Grupos por Overlap")

            # Hoja agrupada por clúster semántico (formato visual como screenshot)
            if "Clúster Semántico" in result_df.columns:
                _write_grouped_sheet(writer, result_df)

            # Hoja de Arquitectura de Contenido (Macro-Pilar → H2s → Keywords)
            if "Página Pilar" in result_df.columns:
                _write_architecture_sheet(
                    writer, result_df,
                    pillar_classifications=job.get("pillar_classifications", []),
                    macro_pillar_data=job.get("macro_pillar_data", []),
                )

        # Guardar en historial
        serp_serializable = {}
        for kw, data in job.get("serp_raw_data", {}).items():
            serp_serializable[kw] = data

        job["result_file"] = result_file
        job["results"] = all_results
        job["status"] = "completed"
        job["current_step"] = "¡Análisis completado!"
        errors_count = sum(1 for r in all_results if r.get('intencion_clasica') in ('Error', 'N/A'))
        add_log(job, "success", f"¡Completado! {len(all_results)} keywords, {len(all_results) - errors_count} OK, {errors_count} errores")

        await save_analysis(
            job_id=job_id,
            name=f"Análisis {datetime.date.today().isoformat()} ({len(all_results)} kws)",
            results=all_results,
            serp_data=serp_serializable,
            settings={"language": job.get("language"), "country": job.get("country"), "limit": limit},
            pillar_classifications=job.get("pillar_classifications", []),
            macro_pillar_data=job.get("macro_pillar_data", []),
            logs=job.get("logs", []),
        )

    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
        job["current_step"] = f"Error: {str(e)}"
        add_log(job, "error", f"Error fatal: {str(e)}")
        import traceback
        traceback.print_exc()


@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Obtiene el estado actual de un job de análisis."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job no encontrado")

    job = jobs[job_id]
    return {
        "status": job["status"],
        "progress": job["progress"],
        "total": job["total"],
        "current_keyword": job["current_keyword"],
        "current_step": job["current_step"],
        "error": job["error"],
        "has_results": job["result_file"] is not None,
    }


@router.get("/stream/{job_id}")
async def stream_progress(job_id: str):
    """SSE endpoint para streaming de progreso en tiempo real."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job no encontrado")

    async def event_generator():
        while True:
            job = jobs.get(job_id)
            if not job:
                break

            logs = job.get("logs", [])
            data = {
                "status": job["status"],
                "progress": job["progress"],
                "total": job["total"],
                "current_keyword": job["current_keyword"],
                "current_step": job["current_step"],
                "error": job["error"],
                "has_results": job["result_file"] is not None,
                "logs": logs[-30:],
            }

            yield {"event": "progress", "data": json.dumps(data)}

            if job["status"] in ("completed", "error"):
                break

            await asyncio.sleep(1)

    return EventSourceResponse(event_generator())


@router.get("/download/{job_id}")
async def download_results(job_id: str):
    """Descarga el Excel con los resultados del análisis (regenera con formato actual)."""
    job = jobs.get(job_id)

    # Si no está en memoria, intentar cargar del historial
    if not job or not job.get("results"):
        history_data = await get_analysis(job_id)
        if not history_data:
            raise HTTPException(status_code=404, detail="Job no encontrado")
        # Reconstituir job mínimo desde historial
        job = {
            "results": history_data.get("results", []),
            "file_id": job_id,
            "pillar_classifications": history_data.get("pillar_classifications", []),
            "macro_pillar_data": history_data.get("macro_pillar_data", []),
        }

    all_results = job["results"]
    if not all_results:
        raise HTTPException(status_code=404, detail="Resultados no disponibles aún")
    result_df = pd.DataFrame(all_results)

    sort_cols = [c for c in ["pagina_pilar", "cluster_semantico", "grupo_overlap"] if c in result_df.columns]
    if sort_cols:
        result_df = result_df.sort_values(by=sort_cols, ascending=True)

    column_rename = {
        "keyword": "Keyword",
        "volumen": "Volumen",
        "cpc": "CPC",
        "intencion_clasica": "Intención Clásica",
        "intencion_especifica": "Intención Específica",
        "verbo_accion": "Verbo de Acción",
        "publico_objetivo": "Público Objetivo",
        "cluster_semantico": "Clúster Semántico",
        "formato_contenido": "Formato de Contenido",
        "justificacion": "Justificación",
        "serp_features": "SERP Features",
        "top_urls": "Top 10 URLs",
        "people_also_ask": "People Also Ask",
        "grupo_overlap": "Grupo Overlap (Dominios)",
        "pagina_pilar": "Página Pilar",
        "pilar_slug": "Slug Pilar",
        "tipo_contenido": "Tipo Contenido",
    }
    result_df = result_df.rename(columns=column_rename)

    file_id = job.get("file_id", job_id)
    result_file = os.path.join(RESULTS_DIR, f"resultado_{file_id}.xlsx")

    with pd.ExcelWriter(result_file, engine="openpyxl") as writer:
        result_df.to_excel(writer, index=False, sheet_name="Análisis SEO")

        if "Clúster Semántico" in result_df.columns:
            summary = result_df.groupby("Clúster Semántico").agg(
                Total_Keywords=("Keyword", "count"),
                Keywords=("Keyword", lambda x: ", ".join(x)),
                Verbos=("Verbo de Acción", lambda x: ", ".join(x.unique())),
                Públicos=("Público Objetivo", lambda x: ", ".join(x.unique())),
            ).reset_index()
            summary.to_excel(writer, index=False, sheet_name="Resumen Clústeres")

        if "Grupo Overlap (Dominios)" in result_df.columns:
            overlap_summary = result_df.groupby("Grupo Overlap (Dominios)").agg(
                Total_Keywords=("Keyword", "count"),
                Keywords=("Keyword", lambda x: ", ".join(x)),
                Clústeres=("Clúster Semántico", lambda x: ", ".join(x.unique())),
            ).reset_index()
            overlap_summary.to_excel(writer, index=False, sheet_name="Grupos por Overlap")

        if "Clúster Semántico" in result_df.columns:
            _write_grouped_sheet(writer, result_df)

        if "Página Pilar" in result_df.columns:
            _write_architecture_sheet(
                writer, result_df,
                pillar_classifications=job.get("pillar_classifications", []),
                macro_pillar_data=job.get("macro_pillar_data", []),
            )

    job["result_file"] = result_file

    return FileResponse(
        path=result_file,
        filename="Analisis_SEO_Keywords.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@router.get("/results/{job_id}")
async def get_results_json(job_id: str):
    """Obtiene los resultados del análisis en formato JSON (para preview)."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job no encontrado")

    job = jobs[job_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail="Análisis aún no completado")

    return {"results": job["results"]}


@router.get("/serp/{job_id}/{keyword}")
async def get_serp_data(job_id: str, keyword: str):
    """Obtiene los datos SERP raw de una keyword para el sidebar."""
    # Primero buscar en jobs en memoria
    if job_id in jobs:
        serp_raw = jobs[job_id].get("serp_raw_data", {})
        if keyword in serp_raw:
            return serp_raw[keyword]

    # Si no está en memoria, buscar en BD
    serp = await get_serp_for_keyword(job_id, keyword)
    if serp:
        return serp

    raise HTTPException(status_code=404, detail="SERP data no encontrada")


# --- History endpoints ---

@router.get("/history")
async def get_history():
    """Lista todos los análisis guardados."""
    return await list_history()


@router.get("/history/{analysis_id}")
async def get_history_detail(analysis_id: str):
    """Obtiene los resultados completos de un análisis del historial."""
    data = await get_analysis(analysis_id)
    if not data:
        raise HTTPException(status_code=404, detail="Análisis no encontrado")
    return data


@router.patch("/history/{analysis_id}")
async def rename_history_entry(analysis_id: str, name: str):
    """Renombra un análisis del historial."""
    success = await rename_analysis(analysis_id, name)
    if not success:
        raise HTTPException(status_code=404, detail="Análisis no encontrado")
    return {"ok": True}


@router.delete("/history/{analysis_id}")
async def delete_history_entry(analysis_id: str):
    """Elimina un análisis del historial."""
    success = await delete_analysis(analysis_id)
    if not success:
        raise HTTPException(status_code=404, detail="Análisis no encontrado")
    return {"ok": True}


@router.get("/history/{analysis_id}/logs")
async def get_history_logs(analysis_id: str):
    """Obtiene los logs de un análisis del historial."""
    # Primero verificar en memoria (job activo)
    if analysis_id in jobs:
        return {"logs": jobs[analysis_id].get("logs", [])}
    # Si no, desde BD
    logs = await get_analysis_logs(analysis_id)
    if logs is None:
        raise HTTPException(status_code=404, detail="Análisis no encontrado")
    return {"logs": logs}


def _write_grouped_sheet(writer, result_df: pd.DataFrame):
    """Escribe la hoja 'Agrupado por Clúster' con formato visual (headers por grupo + totales)."""
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    ws = writer.book.create_sheet("Agrupado por Clúster")

    header_font = Font(bold=True, size=11)
    header_fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
    total_font = Font(bold=True)
    thin_border = Border(
        bottom=Side(style="thin", color="D4A017"),
    )

    has_volume = "Volumen" in result_df.columns
    has_cpc = "CPC" in result_df.columns

    row_idx = 1

    # Agrupar por clúster semántico
    for cluster_name, group_df in result_df.groupby("Clúster Semántico"):
        # Header del grupo
        ws.cell(row=row_idx, column=1, value=cluster_name).font = header_font
        ws.cell(row=row_idx, column=1).fill = header_fill
        ws.cell(row=row_idx, column=2, value="Volumen").font = header_font
        ws.cell(row=row_idx, column=2).fill = header_fill
        ws.cell(row=row_idx, column=3, value="CPC").font = header_font
        ws.cell(row=row_idx, column=3).fill = header_fill
        ws.cell(row=row_idx, column=4, value="Intención").font = header_font
        ws.cell(row=row_idx, column=4).fill = header_fill
        row_idx += 1

        # Keywords del grupo
        for _, kw_row in group_df.iterrows():
            ws.cell(row=row_idx, column=1, value=kw_row["Keyword"])
            vol_val = kw_row.get("Volumen", "")
            cpc_val = kw_row.get("CPC", "")
            ws.cell(row=row_idx, column=2, value=vol_val if has_volume and vol_val != "" else "")
            ws.cell(row=row_idx, column=3, value=cpc_val if has_cpc and cpc_val != "" else "")
            ws.cell(row=row_idx, column=4, value=kw_row.get("Intención Clásica", ""))
            row_idx += 1

        # Total row with volume sum
        total_vol = ""
        if has_volume:
            vol_series = pd.to_numeric(group_df["Volumen"], errors="coerce")
            total_vol = int(vol_series.sum()) if vol_series.notna().any() else ""
        ws.cell(row=row_idx, column=1, value="").font = total_font
        ws.cell(row=row_idx, column=2, value=total_vol).font = total_font
        ws.cell(row=row_idx, column=3, value=f"{len(group_df)} keywords").font = total_font
        for col in range(1, 5):
            ws.cell(row=row_idx, column=col).border = thin_border
        row_idx += 2  # Espacio entre grupos

    # Ajustar ancho columnas
    ws.column_dimensions["A"].width = 45
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 20


def _write_architecture_sheet(writer, result_df: pd.DataFrame, pillar_classifications: list = None, macro_pillar_data: list = None):
    """Escribe la hoja 'Arquitectura de Contenido' con jerarquía Macro-Pilar → H2s → Keywords."""
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    ws = writer.book.create_sheet("Arquitectura de Contenido")

    # Estilos
    pilar_font = Font(bold=True, size=12, color="FFFFFF")
    pilar_fill = PatternFill(start_color="2E5090", end_color="2E5090", fill_type="solid")
    slug_font = Font(italic=True, size=10, color="6B7280")
    h2_font = Font(bold=True, size=10, color="1E3A5F")
    h2_fill = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
    kw_font = Font(size=10)
    satelite_font = Font(size=10, color="B45309")
    total_font = Font(bold=True, size=10)
    total_fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
    thin_border = Border(bottom=Side(style="thin", color="B0B0B0"))

    # Headers de columnas
    headers = ["Macro-Pilar / H2 / Keyword", "Slug / Tipo", "Intención", "Formato Contenido", "Verbo", "Público", "Volumen", "CPC"]
    row_idx = 1
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=row_idx, column=col_idx, value=header)
        cell.font = Font(bold=True, size=10, color="FFFFFF")
        cell.fill = PatternFill(start_color="374151", end_color="374151", fill_type="solid")
        cell.alignment = Alignment(horizontal="left")
    row_idx += 1

    if "Página Pilar" not in result_df.columns:
        return

    # Si hay macro-pilares, usar esa estructura
    if macro_pillar_data:
        macro_lookup = {}
        for mp in macro_pillar_data:
            name = mp.get("nombre_macro_pilar", "Sin nombre")
            macro_lookup[name] = mp

        for pilar_name, group_df in result_df.groupby("Página Pilar"):
            mp = macro_lookup.get(pilar_name, {})

            # Fila del Macro-Pilar (header azul)
            ws.cell(row=row_idx, column=1, value=f"📌 {pilar_name}").font = pilar_font
            ws.cell(row=row_idx, column=1).fill = pilar_fill
            slug = mp.get("slug", group_df["Slug Pilar"].iloc[0] if "Slug Pilar" in group_df.columns else "")
            ws.cell(row=row_idx, column=2, value=slug).font = Font(bold=True, size=10, color="FFFFFF")
            ws.cell(row=row_idx, column=2).fill = pilar_fill
            intent = mp.get("intent", group_df["Intención Clásica"].mode().iloc[0] if len(group_df) > 0 else "")
            ws.cell(row=row_idx, column=3, value=intent).font = Font(bold=True, size=10, color="FFFFFF")
            ws.cell(row=row_idx, column=3).fill = pilar_fill
            for col in range(4, len(headers) + 1):
                ws.cell(row=row_idx, column=col).fill = pilar_fill
            row_idx += 1

            # Subtemas H2 sugeridos (resumen compacto)
            h2s = mp.get("h2_incluidos", [])
            if h2s:
                ws.cell(row=row_idx, column=1, value="  Subtemas H2 sugeridos:").font = h2_font
                ws.cell(row=row_idx, column=1).fill = h2_fill
                ws.cell(row=row_idx, column=2, value=" | ".join(h2s[:8])).font = Font(size=9, color="4B5563")
                ws.cell(row=row_idx, column=2).fill = h2_fill
                for col in range(3, len(headers) + 1):
                    ws.cell(row=row_idx, column=col).fill = h2_fill
                row_idx += 1

            # Justificación/razón del macro-pilar
            razon = mp.get("razon", "")
            if razon:
                ws.cell(row=row_idx, column=1, value=f"  💡 {razon}").font = slug_font
                row_idx += 1

            # Keywords agrupadas por Clúster Semántico
            keywords_satelite = mp.get("keywords_satelite", [])
            cluster_col = "Clúster Semántico" if "Clúster Semántico" in group_df.columns else None
            cluster_subheader_font = Font(bold=True, size=10, color="374151")
            cluster_subheader_fill = PatternFill(start_color="F3F4F6", end_color="F3F4F6", fill_type="solid")

            if cluster_col and group_df[cluster_col].nunique() > 1:
                for cluster_name, cluster_df in group_df.groupby(cluster_col):
                    # Sub-header for each cluster
                    ws.cell(row=row_idx, column=1, value=f"    ▸ {cluster_name}  ({len(cluster_df)} kws)").font = cluster_subheader_font
                    ws.cell(row=row_idx, column=1).fill = cluster_subheader_fill
                    for col in range(2, len(headers) + 1):
                        ws.cell(row=row_idx, column=col).fill = cluster_subheader_fill
                    row_idx += 1

                    for _, kw_row in cluster_df.iterrows():
                        kw = kw_row.get("Keyword", "")
                        is_satelite = kw in keywords_satelite
                        tipo = kw_row.get("Tipo Contenido", "Sección del Pilar") if "Tipo Contenido" in group_df.columns else ""

                        prefix = "      🔗 " if is_satelite else "      • "
                        ws.cell(row=row_idx, column=1, value=f"{prefix}{kw}").font = satelite_font if is_satelite else kw_font
                        ws.cell(row=row_idx, column=2, value=tipo).font = Font(size=9, color="6B7280")
                        ws.cell(row=row_idx, column=3, value=kw_row.get("Intención Clásica", "")).font = kw_font
                        ws.cell(row=row_idx, column=4, value=kw_row.get("Formato de Contenido", "")).font = Font(size=9)
                        ws.cell(row=row_idx, column=5, value=kw_row.get("Verbo de Acción", "")).font = kw_font
                        ws.cell(row=row_idx, column=6, value=kw_row.get("Público Objetivo", "")).font = kw_font
                        ws.cell(row=row_idx, column=7, value=kw_row.get("Volumen", "")).font = kw_font
                        ws.cell(row=row_idx, column=8, value=kw_row.get("CPC", "")).font = kw_font
                        row_idx += 1
            else:
                # Single cluster or no cluster column - flat list
                for _, kw_row in group_df.iterrows():
                    kw = kw_row.get("Keyword", "")
                    is_satelite = kw in keywords_satelite
                    tipo = kw_row.get("Tipo Contenido", "Sección del Pilar") if "Tipo Contenido" in group_df.columns else ""

                    prefix = "  🔗 " if is_satelite else "  • "
                    ws.cell(row=row_idx, column=1, value=f"{prefix}{kw}").font = satelite_font if is_satelite else kw_font
                    ws.cell(row=row_idx, column=2, value=tipo).font = Font(size=9, color="6B7280")
                    ws.cell(row=row_idx, column=3, value=kw_row.get("Intención Clásica", "")).font = kw_font
                    ws.cell(row=row_idx, column=4, value=kw_row.get("Formato de Contenido", "")).font = Font(size=9)
                    ws.cell(row=row_idx, column=5, value=kw_row.get("Verbo de Acción", "")).font = kw_font
                    ws.cell(row=row_idx, column=6, value=kw_row.get("Público Objetivo", "")).font = kw_font
                    ws.cell(row=row_idx, column=7, value=kw_row.get("Volumen", "")).font = kw_font
                    ws.cell(row=row_idx, column=8, value=kw_row.get("CPC", "")).font = kw_font
                    row_idx += 1

            # Total row
            ws.cell(row=row_idx, column=1, value=f"  Total: {len(group_df)} keywords").font = total_font
            ws.cell(row=row_idx, column=1).fill = total_fill
            for col in range(2, len(headers) + 1):
                ws.cell(row=row_idx, column=col).fill = total_fill
            for col in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=col).border = thin_border
            row_idx += 2
    else:
        # Fallback: usar micro-pilares como antes
        pillar_lookup = {}
        if pillar_classifications:
            for pc in pillar_classifications:
                name = pc.get("pillar_name", "")
                if name:
                    pillar_lookup[name] = pc

        for pilar_name, group_df in result_df.groupby("Página Pilar"):
            pc = pillar_lookup.get(pilar_name, {})

            ws.cell(row=row_idx, column=1, value=f"📌 {pilar_name}").font = pilar_font
            ws.cell(row=row_idx, column=1).fill = pilar_fill
            slug = pc.get("pillar_slug", group_df["Slug Pilar"].iloc[0] if "Slug Pilar" in group_df.columns else "")
            ws.cell(row=row_idx, column=2, value=slug).font = Font(bold=True, size=10, color="FFFFFF")
            ws.cell(row=row_idx, column=2).fill = pilar_fill
            intent = pc.get("pillar_intent", group_df["Intención Clásica"].mode().iloc[0] if len(group_df) > 0 else "")
            ws.cell(row=row_idx, column=3, value=intent).font = Font(bold=True, size=10, color="FFFFFF")
            ws.cell(row=row_idx, column=3).fill = pilar_fill
            for col in range(4, len(headers) + 1):
                ws.cell(row=row_idx, column=col).fill = pilar_fill
            row_idx += 1

            subtemas = pc.get("subtemas_h2", [])
            if subtemas:
                ws.cell(row=row_idx, column=1, value="  Subtemas H2 sugeridos:").font = h2_font
                ws.cell(row=row_idx, column=1).fill = h2_fill
                ws.cell(row=row_idx, column=2, value=" | ".join(subtemas[:5])).font = Font(size=9, color="4B5563")
                ws.cell(row=row_idx, column=2).fill = h2_fill
                for col in range(3, len(headers) + 1):
                    ws.cell(row=row_idx, column=col).fill = h2_fill
                row_idx += 1

            razon = pc.get("razon", "")
            if razon and razon != "Keyword única sin grupo pilar":
                ws.cell(row=row_idx, column=1, value=f"  💡 {razon}").font = slug_font
                row_idx += 1

            keywords_satelite = pc.get("keywords_satelite", [])
            cluster_col = "Clúster Semántico" if "Clúster Semántico" in group_df.columns else None
            cluster_subheader_font = Font(bold=True, size=10, color="374151")
            cluster_subheader_fill = PatternFill(start_color="F3F4F6", end_color="F3F4F6", fill_type="solid")

            if cluster_col and group_df[cluster_col].nunique() > 1:
                for cluster_name, cluster_df in group_df.groupby(cluster_col):
                    ws.cell(row=row_idx, column=1, value=f"    ▸ {cluster_name}  ({len(cluster_df)} kws)").font = cluster_subheader_font
                    ws.cell(row=row_idx, column=1).fill = cluster_subheader_fill
                    for col in range(2, len(headers) + 1):
                        ws.cell(row=row_idx, column=col).fill = cluster_subheader_fill
                    row_idx += 1

                    for _, kw_row in cluster_df.iterrows():
                        kw = kw_row.get("Keyword", "")
                        is_satelite = kw in keywords_satelite
                        tipo = kw_row.get("Tipo Contenido", "Sección del Pilar") if "Tipo Contenido" in group_df.columns else ""

                        prefix = "      🔗 " if is_satelite else "      • "
                        ws.cell(row=row_idx, column=1, value=f"{prefix}{kw}").font = satelite_font if is_satelite else kw_font
                        ws.cell(row=row_idx, column=2, value=tipo).font = Font(size=9, color="6B7280")
                        ws.cell(row=row_idx, column=3, value=kw_row.get("Intención Clásica", "")).font = kw_font
                        ws.cell(row=row_idx, column=4, value=kw_row.get("Formato de Contenido", "")).font = Font(size=9)
                        ws.cell(row=row_idx, column=5, value=kw_row.get("Verbo de Acción", "")).font = kw_font
                        ws.cell(row=row_idx, column=6, value=kw_row.get("Público Objetivo", "")).font = kw_font
                        ws.cell(row=row_idx, column=7, value=kw_row.get("Volumen", "")).font = kw_font
                        ws.cell(row=row_idx, column=8, value=kw_row.get("CPC", "")).font = kw_font
                        row_idx += 1
            else:
                for _, kw_row in group_df.iterrows():
                    kw = kw_row.get("Keyword", "")
                    is_satelite = kw in keywords_satelite
                    tipo = kw_row.get("Tipo Contenido", "Sección del Pilar") if "Tipo Contenido" in group_df.columns else ""

                    prefix = "  🔗 " if is_satelite else "  • "
                    ws.cell(row=row_idx, column=1, value=f"{prefix}{kw}").font = satelite_font if is_satelite else kw_font
                    ws.cell(row=row_idx, column=2, value=tipo).font = Font(size=9, color="6B7280")
                    ws.cell(row=row_idx, column=3, value=kw_row.get("Intención Clásica", "")).font = kw_font
                    ws.cell(row=row_idx, column=4, value=kw_row.get("Formato de Contenido", "")).font = Font(size=9)
                    ws.cell(row=row_idx, column=5, value=kw_row.get("Verbo de Acción", "")).font = kw_font
                    ws.cell(row=row_idx, column=6, value=kw_row.get("Público Objetivo", "")).font = kw_font
                    ws.cell(row=row_idx, column=7, value=kw_row.get("Volumen", "")).font = kw_font
                    ws.cell(row=row_idx, column=8, value=kw_row.get("CPC", "")).font = kw_font
                    row_idx += 1

            ws.cell(row=row_idx, column=1, value=f"  Total: {len(group_df)} keywords").font = total_font
            ws.cell(row=row_idx, column=1).fill = total_fill
            for col in range(2, len(headers) + 1):
                ws.cell(row=row_idx, column=col).fill = total_fill
            for col in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=col).border = thin_border
            row_idx += 2

    # Ajustar ancho columnas
    ws.column_dimensions["A"].width = 55
    ws.column_dimensions["B"].width = 35
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 30
    ws.column_dimensions["E"].width = 12
    ws.column_dimensions["F"].width = 12
    ws.column_dimensions["G"].width = 12
    ws.column_dimensions["H"].width = 12

