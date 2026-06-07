import http.client
import json
import time
import httpx
from typing import Dict, List, Any
from config import SERPER_API_KEY, SERP_LANGUAGE, SERP_COUNTRY


def search_keyword(keyword: str, num_results: int = 10, language: str = None, country: str = None) -> Dict[str, Any]:
    """
    Busca una keyword en Google usando Serper.dev y devuelve los resultados orgánicos.
    Retorna: dict con 'organic_results', 'serp_features', 'search_information'
    """
    gl = country or SERP_COUNTRY
    hl = language or SERP_LANGUAGE
    conn = http.client.HTTPSConnection("google.serper.dev")
    payload = json.dumps({
        "q": keyword,
        "gl": gl,
        "hl": hl,
        "num": num_results
    })
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }

    try:
        conn.request("POST", "/search", payload, headers)
        res = conn.getresponse()
        data = res.read()
        result = json.loads(data.decode("utf-8"))
        return result
    except Exception as e:
        print(f"Error buscando '{keyword}': {e}")
        return {}
    finally:
        conn.close()


def extract_serp_data(serp_response: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extrae datos estructurados de la respuesta de Serper.dev:
    - Top 10 URLs y dominios
    - Top 5 títulos y snippets
    - Features de la SERP detectadas
    """
    organic = serp_response.get("organic", [])

    top_10_urls = []
    top_10_domains = set()
    top_5_titles = []
    top_5_snippets = []

    for i, result in enumerate(organic[:10]):
        link = result.get("link", "")
        top_10_urls.append(link)

        # Extraer dominio
        try:
            domain = link.split("/")[2] if link else ""
            top_10_domains.add(domain)
        except IndexError:
            pass

        if i < 5:
            top_5_titles.append(result.get("title", ""))
            top_5_snippets.append(result.get("snippet", ""))

    # Detectar features de la SERP
    serp_features = []
    if serp_response.get("knowledgeGraph"):
        serp_features.append("Knowledge Graph")
    if serp_response.get("answerBox"):
        serp_features.append("Answer Box / Featured Snippet")
    if serp_response.get("peopleAlsoAsk"):
        serp_features.append("People Also Ask")
    if serp_response.get("relatedSearches"):
        serp_features.append("Related Searches")
    if serp_response.get("images"):
        serp_features.append("Image Pack")
    if serp_response.get("videos"):
        serp_features.append("Video Results")
    if serp_response.get("shopping"):
        serp_features.append("Shopping Results")
    if serp_response.get("topStories"):
        serp_features.append("Top Stories")
    if serp_response.get("sitelinks"):
        serp_features.append("Sitelinks")

    # Datos orgánicos completos para el sidebar SERP
    organic_results = []
    for result in organic[:10]:
        organic_results.append({
            "position": result.get("position", 0),
            "title": result.get("title", ""),
            "link": result.get("link", ""),
            "snippet": result.get("snippet", ""),
            "date": result.get("date", ""),
            "sitelinks": result.get("sitelinks", []),
        })

    return {
        "top_10_urls": top_10_urls,
        "top_10_domains": top_10_domains,
        "top_5_titles": top_5_titles,
        "top_5_snippets": top_5_snippets,
        "serp_features": serp_features,
        "people_also_ask": [
            q.get("question", "") for q in serp_response.get("peopleAlsoAsk", [])
        ],
        "organic_results": organic_results,
    }


def search_and_extract(keyword: str) -> Dict[str, Any]:
    """
    Pipeline completo: busca la keyword y extrae los datos relevantes.
    """
    raw_response = search_keyword(keyword)
    if not raw_response or "organic" not in raw_response:
        return {
            "keyword": keyword,
            "top_10_urls": [],
            "top_10_domains": set(),
            "top_5_titles": [],
            "top_5_snippets": [],
            "serp_features": [],
            "people_also_ask": [],
            "error": raw_response.get("message", "No organic results found"),
        }

    extracted = extract_serp_data(raw_response)
    extracted["keyword"] = keyword
    extracted["error"] = None
    return extracted


async def async_search_and_extract(keyword: str, client: httpx.AsyncClient, language: str = None, country: str = None) -> Dict[str, Any]:
    """
    Versión async: busca la keyword usando httpx para procesamiento concurrente.
    """
    gl = country or SERP_COUNTRY
    hl = language or SERP_LANGUAGE
    payload = {
        "q": keyword,
        "gl": gl,
        "hl": hl,
        "num": 10
    }
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }
    try:
        response = await client.post(
            "https://google.serper.dev/search",
            json=payload,
            headers=headers,
            timeout=30.0
        )
        raw_response = response.json()
    except Exception as e:
        print(f"Error async buscando '{keyword}': {e}")
        return {
            "keyword": keyword, "top_10_urls": [], "top_10_domains": set(),
            "top_5_titles": [], "top_5_snippets": [], "serp_features": [],
            "people_also_ask": [], "error": str(e),
        }

    if not raw_response or "organic" not in raw_response:
        return {
            "keyword": keyword, "top_10_urls": [], "top_10_domains": set(),
            "top_5_titles": [], "top_5_snippets": [], "serp_features": [],
            "people_also_ask": [],
            "error": raw_response.get("message", "No organic results found"),
        }

    extracted = extract_serp_data(raw_response)
    extracted["keyword"] = keyword
    extracted["error"] = None
    return extracted
