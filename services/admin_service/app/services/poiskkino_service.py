import os
import httpx
import logging
from dotenv import load_dotenv

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

logger = logging.getLogger(__name__)

load_dotenv()

POISKKINO_API_KEY = os.getenv("POISKKINO_API_KEY") or os.getenv("POISKKINO_KEY")
POISKKINO_BASE_URL = os.getenv("POISKKINO_BASE_URL", "https://api.poiskkino.dev")

headers = {
  "X-API-KEY": POISKKINO_API_KEY or "",
  "Accept": "application/json",
}


async def search_poiskkino_movie_by_name(query: str) -> dict:
  url = f"{POISKKINO_BASE_URL.rstrip('/')}/v1.4/movie/search"
  params = {"query": query, "limit": 10}
  async with httpx.AsyncClient(timeout=10.0) as client:
    response = await client.get(url, headers=headers, params=params)
    logger.info("POISKKINO search %s -> %s", response.url, response.status_code)
    response.raise_for_status()
    data = response.json()
    docs = data.get("docs") or []
    mapped = []
    for it in docs:
      mapped.append({
        "id": it.get("id"),
        "title": it.get("name") or it.get("alternativeName") or it.get("enName"),
        "original_title": it.get("alternativeName") or it.get("enName") or it.get("name"),
        "release_year": it.get("year"),
        "poster_url": (it.get("poster") or {}).get("url") or (it.get("backdrop") or {}).get("url"),
      })
    return {"results": mapped}


async def fetch_poiskkino_movie(movie_id: int) -> dict:
  url = f"{POISKKINO_BASE_URL.rstrip('/')}/v1.4/movie/{movie_id}"
  async with httpx.AsyncClient(timeout=10.0) as client:
    response = await client.get(url, headers=headers)
    logger.info("POISKKINO fetch %s -> %s", response.url, response.status_code)
    response.raise_for_status()
    return response.json()


# Legacy helpers kept for reference (PoiskKino already used as source)
# async def import_poiskkino_film_to_db(movie_id: int, db: AsyncSession):
#     data = await fetch_poiskkino_movie(movie_id)
#
#     genre_ids = [genre["id"] for genre in data.get("genres", [])]
#     genres = []
#     if genre_ids:
#         result = await db.execute(select(Genre).where(Genre.tmdb_id.in_(genre_ids)))
#         genres = result.scalars().all()
#     ...
