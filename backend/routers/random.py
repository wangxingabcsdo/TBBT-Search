import random

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import crud, models, schemas

router = APIRouter(prefix="/api/random", tags=["random"])


@router.get("", response_model=schemas.SearchResponse)
def random_recommendations(
    count: int = Query(9, ge=1, le=50),
    db: Session = Depends(get_db),
):
    total = db.query(models.Subtitle).count()
    if total == 0:
        raise HTTPException(status_code=404, detail="No subtitles available")

    # Use random offsets for simple random sampling
    ids = db.query(models.Subtitle.id).all()
    ids = [row[0] for row in ids]
    chosen = random.sample(ids, min(count, len(ids)))

    results = []
    for subtitle_id in chosen:
        subtitle = crud.get_subtitle(db, subtitle_id)
        if not subtitle:
            continue
        episode = subtitle.episode
        results.append(
            schemas.SearchResult(
                id=subtitle.id,
                season=episode.season,
                episode=episode.episode,
                start_time=subtitle.start_time,
                end_time=subtitle.end_time,
                en_text=subtitle.en_text,
                zh_text=subtitle.zh_text,
                matched_text=subtitle.en_text or subtitle.zh_text,
                matched_lang="en" if subtitle.en_text else "zh",
            )
        )

    return schemas.SearchResponse(
        total=len(results),
        page=1,
        page_size=len(results),
        results=results,
    )
