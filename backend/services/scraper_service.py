import asyncio
import requests
import httpx
import ssl
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
import time
import re


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

TIMEOUT = 15


def scrape_page(url: str) -> Optional[Dict[str, str]]:
    """
    Scrapea una página web y extrae:
    - H1 (título principal)
    - H2s (subtítulos)
    - Intro (primeros párrafos del body)
    Retorna None si falla.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT, verify=False)
        response.raise_for_status()

        # Intentar detectar encoding
        if response.encoding and response.encoding.lower() != "utf-8":
            response.encoding = response.apparent_encoding

        soup = BeautifulSoup(response.text, "html.parser")

        # Eliminar scripts, styles, nav, footer
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()

        # Extraer H1
        h1_tag = soup.find("h1")
        h1 = h1_tag.get_text(strip=True) if h1_tag else ""

        # Extraer H2s
        h2_tags = soup.find_all("h2")
        h2s = [h2.get_text(strip=True) for h2 in h2_tags[:8]]

        # Extraer meta description
        meta_desc = ""
        meta_tag = soup.find("meta", attrs={"name": "description"})
        if meta_tag:
            meta_desc = meta_tag.get("content", "")

        # Extraer primeros párrafos (intro)
        paragraphs = soup.find_all("p")
        intro_parts = []
        char_count = 0
        for p in paragraphs:
            text = p.get_text(strip=True)
            if len(text) > 30:  # Filtrar párrafos vacíos o muy cortos
                intro_parts.append(text)
                char_count += len(text)
                if char_count > 1500:  # Limitar a ~1500 chars para no exceder tokens
                    break

        intro = " ".join(intro_parts)

        # Extraer title tag
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        return {
            "url": url,
            "title": title,
            "meta_description": meta_desc,
            "h1": h1,
            "h2s": h2s,
            "intro": intro[:2000],  # Limitar tamaño
        }

    except requests.exceptions.Timeout:
        print(f"Timeout scrapeando: {url}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"Error scrapeando {url}: {e}")
        return None
    except Exception as e:
        print(f"Error inesperado scrapeando {url}: {e}")
        return None


def scrape_top_results(urls: List[str], max_pages: int = 5) -> List[Dict[str, str]]:
    """
    Scrapea las primeras N URLs de los resultados de búsqueda.
    Retorna lista de datos extraídos de cada página.
    """
    scraped_results = []

    for i, url in enumerate(urls[:max_pages]):
        print(f"  Scrapeando [{i+1}/{max_pages}]: {url}")
        page_data = scrape_page(url)
        if page_data:
            scraped_results.append(page_data)
        else:
            scraped_results.append({
                "url": url,
                "title": "",
                "meta_description": "",
                "h1": "",
                "h2s": [],
                "intro": "",
                "error": "No se pudo scrapear"
            })

        # Pequeña pausa entre requests para no ser bloqueados
        if i < max_pages - 1:
            time.sleep(1)

    return scraped_results


def _parse_html(html: str, url: str) -> Optional[Dict[str, str]]:
    """
    Parsea HTML y extrae H1, H2s, meta description e intro.
    Reutilizado por versiones sync y async.
    """
    try:
        soup = BeautifulSoup(html, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()

        h1_tag = soup.find("h1")
        h1 = h1_tag.get_text(strip=True) if h1_tag else ""

        h2_tags = soup.find_all("h2")
        h2s = [h2.get_text(strip=True) for h2 in h2_tags[:6]]

        meta_desc = ""
        meta_tag = soup.find("meta", attrs={"name": "description"})
        if meta_tag:
            meta_desc = meta_tag.get("content", "")

        paragraphs = soup.find_all("p")
        intro_parts = []
        char_count = 0
        for p in paragraphs:
            text = p.get_text(strip=True)
            if len(text) > 30:
                intro_parts.append(text)
                char_count += len(text)
                if char_count > 1000:
                    break

        intro = " ".join(intro_parts)

        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        return {
            "url": url, "title": title, "meta_description": meta_desc,
            "h1": h1, "h2s": h2s, "intro": intro[:1500],
        }
    except Exception:
        return None


async def async_scrape_page(url: str, client: httpx.AsyncClient) -> Optional[Dict[str, str]]:
    """Versi\u00f3n async: scrapea una p\u00e1gina web usando httpx."""
    try:
        response = await client.get(url, timeout=10.0, follow_redirects=True)
        response.raise_for_status()
        result = _parse_html(response.text, url)
        if result is None:
            return {
                "url": url, "title": "", "meta_description": "", "h1": "",
                "h2s": [], "intro": "",
                "error": f"HTML parse error (status {response.status_code}, {len(response.text)} bytes)"
            }
        return result
    except httpx.TimeoutException:
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": f"Timeout (>10s)"
        }
    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        reason_map = {
            403: "403 Forbidden (acceso bloqueado/anti-bot)",
            429: "429 Too Many Requests (rate limit)",
            503: "503 Service Unavailable (servidor caído)",
            502: "502 Bad Gateway",
            500: "500 Internal Server Error",
            451: "451 Unavailable For Legal Reasons",
            406: "406 Not Acceptable",
            401: "401 Unauthorized",
            404: "404 Not Found",
            410: "410 Gone",
        }
        detail = reason_map.get(status, f"HTTP {status}")
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": detail
        }
    except httpx.ConnectError:
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": "Connection refused/DNS error"
        }
    except httpx.ConnectTimeout:
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": "Connection timeout (servidor no responde)"
        }
    except httpx.TooManyRedirects:
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": "Too many redirects (bucle de redirección)"
        }
    except ssl.SSLError:
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": "SSL/TLS certificate error"
        }
    except Exception as e:
        error_type = type(e).__name__
        return {
            "url": url, "title": "", "meta_description": "", "h1": "",
            "h2s": [], "intro": "",
            "error": f"{error_type}: {str(e)[:100]}"
        }


async def async_scrape_top_results(
    urls: List[str], client: httpx.AsyncClient, max_pages: int = 10
) -> List[Dict[str, str]]:
    """
    Versi\u00f3n async: scrapea las primeras N URLs concurrentemente.
    """
    tasks = [async_scrape_page(url, client) for url in urls[:max_pages]]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    scraped = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            error_type = type(result).__name__
            scraped.append({
                "url": urls[i] if i < len(urls) else "N/A",
                "title": "", "meta_description": "", "h1": "",
                "h2s": [], "intro": "",
                "error": f"{error_type}: {str(result)[:120]}"
            })
        elif result is None:
            scraped.append({
                "url": urls[i] if i < len(urls) else "N/A",
                "title": "", "meta_description": "", "h1": "",
                "h2s": [], "intro": "",
                "error": "Respuesta vacía o None inesperado"
            })
        else:
            scraped.append(result)

    return scraped


def format_scraped_for_llm(scraped_pages: List[Dict[str, str]]) -> str:
    """
    Formatea los datos scrapeados en un texto estructurado
    listo para enviar al LLM.
    """
    parts = []
    for i, page in enumerate(scraped_pages, 1):
        section = f"--- Resultado #{i} ---\n"
        section += f"URL: {page.get('url', 'N/A')}\n"
        section += f"Title: {page.get('title', 'N/A')}\n"
        section += f"H1: {page.get('h1', 'N/A')}\n"

        h2s = page.get("h2s", [])
        if h2s:
            section += f"H2s: {' | '.join(h2s)}\n"

        meta = page.get("meta_description", "")
        if meta:
            section += f"Meta Description: {meta}\n"

        intro = page.get("intro", "")
        if intro:
            # Truncar para ahorrar tokens
            section += f"Contenido introductorio: {intro[:800]}\n"

        parts.append(section)

    return "\n".join(parts)
