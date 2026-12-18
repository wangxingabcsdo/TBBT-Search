from typing import Optional

from sqlalchemy.orm import Session

from backend import models, schemas


def get_episode_by_season_episode(db: Session, season: int, episode: int):
    return (
        db.query(models.Episode)
        .filter(models.Episode.season == season, models.Episode.episode == episode)
        .first()
    )


def create_episode(db: Session, episode: schemas.EpisodeCreate):
    db_episode = models.Episode(**episode.model_dump())
    db.add(db_episode)
    db.commit()
    db.refresh(db_episode)
    return db_episode


def get_or_create_episode(db: Session, season: int, episode: int, title: Optional[str] = None):
    db_episode = get_episode_by_season_episode(db, season, episode)
    if db_episode:
        return db_episode
    return create_episode(
        db,
        schemas.EpisodeCreate(season=season, episode=episode, title=title),
    )


def create_subtitle(db: Session, subtitle: schemas.SubtitleCreate):
    db_subtitle = models.Subtitle(**subtitle.model_dump())
    db.add(db_subtitle)
    db.commit()
    db.refresh(db_subtitle)
    return db_subtitle


def get_subtitle(db: Session, subtitle_id: int):
    return db.query(models.Subtitle).filter(models.Subtitle.id == subtitle_id).first()


def search_subtitles(
    db: Session,
    keyword: str,
    lang: str = "both",
    season: Optional[int] = None,
    episode: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
):
    from sqlalchemy import or_, func

    query = db.query(models.Subtitle, models.Episode).join(
        models.Episode, models.Subtitle.episode_id == models.Episode.id
    )

    if season is not None:
        query = query.filter(models.Episode.season == season)
    if episode is not None:
        query = query.filter(models.Episode.episode == episode)

    like_pattern = f"%{keyword}%"
    filters = []
    if lang in ("en", "both"):
        filters.append(models.Subtitle.en_text.ilike(like_pattern))
    if lang in ("zh", "both"):
        filters.append(models.Subtitle.zh_text.ilike(like_pattern))

    query = query.filter(or_(*filters))
    total = query.with_entities(func.count(models.Subtitle.id)).scalar()

    rows = (
        query.order_by(models.Episode.season, models.Episode.episode, models.Subtitle.start_time)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return total, rows
