from typing import Optional, Tuple

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import crud, schemas

router = APIRouter(prefix="/api/search", tags=["search"])


def _determine_match(
    en_text: Optional[str], zh_text: Optional[str], keyword: str, lang: str
) -> Tuple[Optional[str], str]:
    """Determine which field matched and return the display text + language."""
    en_lower = (en_text or "").lower()
    zh_lower = (zh_text or "").lower()
    kw_lower = keyword.lower()

    en_matched = kw_lower in en_lower
    zh_matched = kw_lower in zh_lower

    if lang == "en" and en_matched:
        return en_text, "en"
    if lang == "zh" and zh_matched:
        return zh_text, "zh"
    if lang == "both":
        if en_matched:
            return en_text, "en"
        if zh_matched:
            return zh_text, "zh"
    return en_text or zh_text, "en"


@router.get("", response_model=schemas.SearchResponse)
def search(
    q: str = Query(..., min_length=1, description="Search keyword"),
    lang: str = Query("both", pattern="^(en|zh|both)$"),
    season: Optional[int] = Query(None, ge=1),
    episode: Optional[int] = Query(None, ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    total, rows = crud.search_subtitles(
        db, keyword=q, lang=lang, season=season, episode=episode, page=page, page_size=page_size
    )

    results = []
    for subtitle, episode_obj in rows:
        matched_text, matched_lang = _determine_match(
            subtitle.en_text, subtitle.zh_text, q, lang
        )
        results.append(
            schemas.SearchResult(
                id=subtitle.id,
                season=episode_obj.season,
                episode=episode_obj.episode,
                start_time=subtitle.start_time,
                end_time=subtitle.end_time,
                en_text=subtitle.en_text,
                zh_text=subtitle.zh_text,
                matched_text=matched_text,
                matched_lang=matched_lang,
            )
        )

    return schemas.SearchResponse(
        total=total,
        page=page,
        page_size=page_size,
        results=results,
    )


@router.get("/recommendations")
def search_recommendations():
    return ["photon", "slit", "penny", "leonard", "sheldon", "cheesecake"]
