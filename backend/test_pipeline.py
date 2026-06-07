"""Script de prueba para depurar el pipeline paso a paso."""
import asyncio
import httpx
from services.serper_service import async_search_and_extract
from services.scraper_service import async_scrape_top_results, format_scraped_for_llm
from services.llm_service import async_classify_keyword_intent

KEYWORD = "diseño web freelance"

async def test_step_by_step():
    print("=" * 60)
    print(f"TESTING KEYWORD: {KEYWORD}")
    print("=" * 60)

    # PASO 1: SERP
    print("\n--- PASO 1: Serper.dev ---")
    async with httpx.AsyncClient(timeout=30.0) as serp_client:
        serp_data = await async_search_and_extract(KEYWORD, serp_client)

    if serp_data.get("error"):
        print(f"ERROR SERP: {serp_data['error']}")
        return
    print(f"OK: {len(serp_data['top_10_urls'])} URLs encontradas")
    print(f"Domains: {serp_data['top_10_domains']}")
    print(f"Features: {serp_data['serp_features']}")
    print(f"PAA: {serp_data['people_also_ask']}")

    # PASO 2: Scraping
    print("\n--- PASO 2: Scraping ---")
    async with httpx.AsyncClient(
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
        },
        timeout=15.0,
        verify=False,
        follow_redirects=True,
    ) as scrape_client:
        scraped = await async_scrape_top_results(serp_data["top_10_urls"], scrape_client, max_pages=3)

    for i, s in enumerate(scraped):
        status = "ERROR" if s.get("error") else "OK"
        print(f"  [{i+1}] {status} - {s.get('url', 'N/A')[:60]} | H1: {s.get('h1', '')[:40]}")

    formatted = format_scraped_for_llm(scraped)
    print(f"Contenido formateado: {len(formatted)} chars")

    # PASO 3: LLM
    print("\n--- PASO 3: Gemini LLM ---")
    classification = await async_classify_keyword_intent(
        keyword=KEYWORD,
        scraped_content=formatted,
        serp_features=serp_data["serp_features"],
        people_also_ask=serp_data["people_also_ask"],
    )

    if classification.get("justificacion", "").startswith("Error"):
        print(f"ERROR LLM: {classification['justificacion']}")
    else:
        print(f"OK!")
        for k, v in classification.items():
            print(f"  {k}: {v}")

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETO - SIN ERRORES" if not classification.get("justificacion", "").startswith("Error") else "PIPELINE CON ERRORES")

if __name__ == "__main__":
    asyncio.run(test_step_by_step())
