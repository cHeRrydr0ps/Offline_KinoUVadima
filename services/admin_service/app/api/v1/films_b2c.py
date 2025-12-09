from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from slugify import slugify
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.security import get_current_user_with_role
from app.db.session import get_db
from app.models.film_b2c import FilmB2C
from app.models.movie_models import Genre
from app.schemas.film_b2c import FilmCreate, FilmUpdate, FilmOut
from app.services.import_genres import import_genres_from_poiskkino
from app.services.poiskkino_service import fetch_poiskkino_movie, search_poiskkino_movie_by_name

router = APIRouter()


@router.get("/", response_model=List[FilmOut])
async def get_films(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    result = await db.execute(
        select(FilmB2C).where(FilmB2C.is_deleted == False).offset(skip).limit(limit)  # noqa: E712
    )
    return result.scalars().all()


@router.get("/fetch-poiskkino")
async def fetch_poiskkino_by_title(
    query: str,
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    results = await search_poiskkino_movie_by_name(query)
    if results.get("results"):
        return results["results"]
    raise HTTPException(status_code=404, detail="Ничего не найдено в POISKKINO")


@router.get("/{film_id}", response_model=FilmOut)
async def get_film(
    film_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    result = await db.execute(
        select(FilmB2C).where(FilmB2C.id == film_id, FilmB2C.is_deleted == False)  # noqa: E712
    )
    film = result.scalar_one_or_none()
    if film is None:
        raise HTTPException(status_code=404, detail="Film not found")
    return film


@router.post("/", response_model=FilmOut, status_code=status.HTTP_201_CREATED)
async def create_film(
    film: FilmCreate,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    film_data = film.dict(exclude={"genre_ids"})
    film_data["slug"] = slugify(film_data["title_localized"])
    genre_ids = film.genre_ids or []

    stmt = (
        select(FilmB2C)
        .options(selectinload(FilmB2C.genres))
        .where(
            FilmB2C.title_localized == film_data["title_localized"],
            FilmB2C.year == film_data["year"],
            FilmB2C.country == film_data["country"],
            FilmB2C.is_deleted == True,  # noqa: E712
        )
    )
    result = await db.execute(stmt)
    existing_deleted_film = result.scalar_one_or_none()

    if existing_deleted_film:
        for key, value in film_data.items():
            setattr(existing_deleted_film, key, value)
        existing_deleted_film.is_deleted = False

        if genre_ids:
            result = await db.execute(select(Genre).where(Genre.id.in_(genre_ids)))
            genres = result.scalars().all()
            if len(genres) != len(set(genre_ids)):
                raise HTTPException(status_code=400, detail="Некорректный список жанров")
            existing_deleted_film.genres = genres

        await db.commit()
        await db.refresh(existing_deleted_film)
        return existing_deleted_film

    new_film = FilmB2C(**film_data)
    if genre_ids:
        result = await db.execute(select(Genre).where(Genre.id.in_(genre_ids)))
        genres = result.scalars().all()
        if len(genres) != len(set(genre_ids)):
            raise HTTPException(status_code=400, detail="Некорректный список жанров")
        new_film.genres = genres

    db.add(new_film)
    await db.commit()
    await db.refresh(new_film)
    return new_film


@router.put("/{film_id}", response_model=FilmOut)
async def update_film(
    film_id: int,
    film_update: FilmUpdate,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    result = await db.execute(
        select(FilmB2C)
        .where(FilmB2C.id == film_id, FilmB2C.is_deleted == False)  # noqa: E712
        .options(selectinload(FilmB2C.genres))
    )
    film = result.scalar_one_or_none()
    if film is None:
        raise HTTPException(status_code=404, detail="Film not found")

    update_data = film_update.dict(exclude_unset=True, exclude={"genre_ids"})
    for key, value in update_data.items():
        setattr(film, key, value)

    if film_update.genre_ids is not None:
        genre_ids = film_update.genre_ids
        result = await db.execute(select(Genre).where(Genre.id.in_(genre_ids)))
        genres = result.scalars().all()
        if len(genres) != len(set(genre_ids)):
            raise HTTPException(status_code=400, detail="Некорректный список жанров")
        film.genres = genres

    await db.commit()
    await db.refresh(film)
    return film


@router.delete("/{film_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_film(
    film_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    result = await db.execute(
        select(FilmB2C).where(FilmB2C.id == film_id, FilmB2C.is_deleted == False)  # noqa: E712
    )
    film = result.scalar_one_or_none()
    if film is None:
        raise HTTPException(status_code=404, detail="Film not found")

    film.is_deleted = True
    await db.commit()
    return None


@router.post("/films/fetch_poiskkino_data")
async def fetch_poiskkino_data(
    poiskkino_id: int,
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    try:
        data = await fetch_poiskkino_movie(poiskkino_id)
        return {"success": True, "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/genres/import")
async def import_genres(
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user_with_role(("admin", "moderator"))),
):
    await import_genres_from_poiskkino(db)
    return {"message": "Жанры обновлены из POISKKINO"}
