"""Servicio de persistencia de historial de análisis con PostgreSQL."""
import datetime
from typing import Dict, List, Any, Optional
from sqlalchemy import select, delete as sa_delete, update as sa_update
from database import async_session, Analysis, SerpCache


async def save_analysis(job_id: str, name: str, results: List[Dict], serp_data: Dict[str, Any],
                        settings: Dict[str, Any], pillar_classifications: List = None,
                        macro_pillar_data: List = None, logs: List = None) -> Dict[str, Any]:
    """Guarda un análisis completado al historial (PostgreSQL)."""
    async with async_session() as session:
        async with session.begin():
            analysis = Analysis(
                id=job_id,
                name=name,
                created_at=datetime.datetime.utcnow(),
                total_keywords=len(results),
                settings=settings or {},
                results=results or [],
                pillar_classifications=pillar_classifications or [],
                macro_pillar_data=macro_pillar_data or [],
                logs=logs or [],
            )
            session.add(analysis)

            # Guardar SERP data por keyword
            for keyword, data in (serp_data or {}).items():
                serp_entry = SerpCache(
                    analysis_id=job_id,
                    keyword=keyword,
                    serp_data=data,
                )
                session.add(serp_entry)

    return {
        "id": job_id,
        "name": name,
        "created_at": analysis.created_at.isoformat(),
        "total_keywords": len(results),
        "settings": settings,
    }


async def list_history() -> List[Dict[str, Any]]:
    """Lista todos los análisis guardados (sin resultados detallados)."""
    async with async_session() as session:
        result = await session.execute(
            select(Analysis).order_by(Analysis.created_at.desc())
        )
        analyses = result.scalars().all()
        return [
            {
                "id": a.id,
                "name": a.name,
                "created_at": a.created_at.isoformat() if a.created_at else "",
                "total_keywords": a.total_keywords,
                "settings": a.settings or {},
            }
            for a in analyses
        ]


async def get_analysis(job_id: str) -> Optional[Dict[str, Any]]:
    """Obtiene los resultados completos de un análisis."""
    async with async_session() as session:
        result = await session.execute(
            select(Analysis).where(Analysis.id == job_id)
        )
        analysis = result.scalar_one_or_none()
        if not analysis:
            return None

        # Cargar SERP data
        serp_result = await session.execute(
            select(SerpCache).where(SerpCache.analysis_id == job_id)
        )
        serp_entries = serp_result.scalars().all()
        serp_data = {s.keyword: s.serp_data for s in serp_entries}

        return {
            "results": analysis.results or [],
            "serp_data": serp_data,
            "pillar_classifications": analysis.pillar_classifications or [],
            "macro_pillar_data": analysis.macro_pillar_data or [],
        }


async def rename_analysis(job_id: str, new_name: str) -> bool:
    """Renombra un análisis en el historial."""
    async with async_session() as session:
        async with session.begin():
            result = await session.execute(
                sa_update(Analysis).where(Analysis.id == job_id).values(name=new_name)
            )
            return result.rowcount > 0


async def delete_analysis(job_id: str) -> bool:
    """Elimina un análisis del historial."""
    async with async_session() as session:
        async with session.begin():
            result = await session.execute(
                sa_delete(Analysis).where(Analysis.id == job_id)
            )
            return result.rowcount > 0


async def get_analysis_logs(job_id: str) -> Optional[List[Dict]]:
    """Obtiene los logs de un análisis."""
    async with async_session() as session:
        result = await session.execute(
            select(Analysis.logs).where(Analysis.id == job_id)
        )
        row = result.scalar_one_or_none()
        return row if row is not None else None


async def get_serp_for_keyword(job_id: str, keyword: str) -> Optional[Dict[str, Any]]:
    """Obtiene SERP data de una keyword específica."""
    async with async_session() as session:
        result = await session.execute(
            select(SerpCache).where(
                SerpCache.analysis_id == job_id,
                SerpCache.keyword == keyword,
            )
        )
        entry = result.scalar_one_or_none()
        return entry.serp_data if entry else None
