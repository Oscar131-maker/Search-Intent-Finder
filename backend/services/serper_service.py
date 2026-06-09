import http.client
import json
import time
import asyncio
import httpx
from typing import Dict, List, Any
from config import SERPER_API_KEYS, SERP_LANGUAGE, SERP_COUNTRY


# ---------------------------------------------------------------------------
# Multi-key manager: rotates through API keys on credit exhaustion / errors
# ---------------------------------------------------------------------------

# Error messages from Serper.dev indicating exhausted credits
_CREDIT_EXHAUSTED_MESSAGES = [
    "insufficient credits",
    "api key is invalid",
    "rate limit",
    "quota exceeded",
    "payment required",
    "forbidden",
    "unauthorized",
]


class SerperKeyManager:
    """Thread-safe manager that rotates through multiple Serper API keys."""

    def __init__(self, keys: List[str]):
        self._keys = list(keys)
        self._current_index = 0
        self._exhausted: set[int] = set()
        self._lock = asyncio.Lock()

    @property
    def total_keys(self) -> int:
        return len(self._keys)

    @property
    def available_keys(self) -> int:
        return len(self._keys) - len(self._exhausted)

    def get_current_key(self) -> str | None:
        """Get the current active key, or None if all exhausted."""
        if not self._keys or len(self._exhausted) >= len(self._keys):
            return None
        return self._keys[self._current_index]

    async def mark_exhausted_and_rotate(self) -> str | None:
        """Mark the current key as exhausted and move to the next available one."""
        async with self._lock:
            self._exhausted.add(self._current_index)
            # Find next non-exhausted key
            for offset in range(1, len(self._keys) + 1):
                next_idx = (self._current_index + offset) % len(self._keys)
                if next_idx not in self._exhausted:
                    self._current_index = next_idx
                    return self._keys[self._current_index]
            return None  # All keys exhausted

    def is_credit_error(self, response_data: dict, status_code: int = 200) -> bool:
        """Check if the response indicates credit exhaustion or invalid key."""
        if status_code in (401, 402, 403, 429):
            return True
        message = response_data.get("message", "").lower()
        return any(err in message for err in _CREDIT_EXHAUSTED_MESSAGES)

    def reset(self):
        """Reset all keys to available (useful between jobs)."""
        self._exhausted.clear()
        self._current_index = 0


# Global key manager instance
_key_manager = SerperKeyManager(SERPER_API_KEYS)


def get_key_manager() -> SerperKeyManager:
    """Get the global SerperKeyManager instance."""
    return _key_manager


def search_keyword(keyword: str, num_results: int = 10, language: str = None, country: str = None) -> Dict[str, Any]:
    """
    Busca una keyword en Google usando Serper.dev y devuelve los resultados orgánicos.
    Retorna: dict con 'organic_results', 'serp_features', 'search_information'
    """
    gl = country or SERP_COUNTRY
    hl = language or SERP_LANGUAGE

    api_key = _key_manager.get_current_key()
    if not api_key:
        return {"message": "All Serper API keys exhausted"}

    conn = http.client.HTTPSConnection("google.serper.dev")
    payload = json.dumps({
        "q": keyword,
        "gl": gl,
        "hl": hl,
        "num": num_results
    })
    headers = {
        "X-API-KEY": api_key,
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
    Versión async con fallback multi-key: si una API key se agota,
    rota automáticamente a la siguiente disponible y reintenta.
    """
    gl = country or SERP_COUNTRY
    hl = language or SERP_LANGUAGE
    payload = {
        "q": keyword,
        "gl": gl,
        "hl": hl,
        "num": 10
    }

    _empty_result = {
        "keyword": keyword, "top_10_urls": [], "top_10_domains": set(),
        "top_5_titles": [], "top_5_snippets": [], "serp_features": [],
        "people_also_ask": [],
    }

    # Try with current key, rotate on credit errors
    max_attempts = _key_manager.total_keys
    for attempt in range(max_attempts):
        api_key = _key_manager.get_current_key()
        if not api_key:
            return {**_empty_result, "error": "All Serper API keys exhausted"}

        headers = {
            "X-API-KEY": api_key,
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
            return {**_empty_result, "error": str(e)}

        # Check if this is a credit/auth error → rotate key and retry
        if _key_manager.is_credit_error(raw_response, response.status_code):
            key_num = _key_manager._current_index + 1
            print(f"[SERPER] Key #{key_num} exhausted (status={response.status_code}, msg={raw_response.get('message', '')}). Rotating...")
            next_key = await _key_manager.mark_exhausted_and_rotate()
            if next_key is None:
                return {**_empty_result, "error": "All Serper API keys exhausted"}
            new_key_num = _key_manager._current_index + 1
            print(f"[SERPER] Switched to key #{new_key_num} ({_key_manager.available_keys} keys remaining)")
            continue  # Retry with next key

        # Normal response (no credit error)
        if not raw_response or "organic" not in raw_response:
            return {
                **_empty_result,
                "error": raw_response.get("message", "No organic results found"),
            }

        extracted = extract_serp_data(raw_response)
        extracted["keyword"] = keyword
        extracted["error"] = None
        return extracted

    # Exhausted all attempts
    return {**_empty_result, "error": "All Serper API keys exhausted"}
