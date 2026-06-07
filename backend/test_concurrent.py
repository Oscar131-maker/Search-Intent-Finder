"""Test del pipeline concurrente con múltiples keywords."""
import asyncio
import httpx
from services.serper_service import async_search_and_extract
from services.scraper_service import async_scrape_top_results, format_scraped_for_llm
from services.llm_service import async_classify_keyword_intent

KEYWORDS = [
    "diseño web freelance",
    "agencia diseño web",
    "diseño web wordpress",
    "diseñador web profesional",
    "diseño web responsive",
]

async def main():
    serp_sem = asyncio.Semaphore(5)
    scrape_sem = asyncio.Semaphore(10)
    llm_sem = asyncio.Semaphore(5)

    results = []

    async def process(kw, serp_client, scrape_client):
        # SERP
        async with serp_sem:
            print(f"[SERP] {kw}")
            serp = await async_search_and_extract(kw, serp_client)
        if serp.get("error"):
            print(f"  ERROR SERP: {serp['error']}")
            return {"keyword": kw, "status": "SERP_ERROR", "error": serp["error"]}

        # Scrape
        async with scrape_sem:
            print(f"[SCRAPE] {kw}")
            scraped = await async_scrape_top_results(serp["top_10_urls"], scrape_client, max_pages=3)
        formatted = format_scraped_for_llm(scraped)

        # LLM
        async with llm_sem:
            print(f"[LLM] {kw}")
            cls = await async_classify_keyword_intent(
                keyword=kw,
                scraped_content=formatted,
                serp_features=serp["serp_features"],
                people_also_ask=serp["people_also_ask"],
            )

        is_error = cls.get("justificacion", "").startswith("Error")
        status = "ERROR" if is_error else "OK"
        print(f"  [{status}] {kw} -> {cls.get('intencion_clasica', '?')}")
        return {"keyword": kw, "status": status, "cls": cls}

    async with httpx.AsyncClient(timeout=30.0) as serp_client, \
               httpx.AsyncClient(
                   headers={"User-Agent": "Mozilla/5.0"},
                   timeout=15.0, verify=False, follow_redirects=True,
                   limits=httpx.Limits(max_connections=15),
               ) as scrape_client:
        tasks = [process(kw, serp_client, scrape_client) for kw in KEYWORDS]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    print("\n=== RESUMEN ===")
    for r in results:
        if isinstance(r, Exception):
            print(f"  EXCEPTION: {r}")
        else:
            print(f"  {r['status']:10s} | {r['keyword']}")

if __name__ == "__main__":
    asyncio.run(main())
