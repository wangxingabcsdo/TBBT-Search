import shutil
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend import crud, models, schemas

router = APIRouter(prefix="/api/clips", tags=["clips"])


def _find_clip_cache(db: Session, subtitle_id: int, padding_before: float, padding_after: float):
    return (
        db.query(models.ClipCache)
        .filter(
            models.ClipCache.subtitle_id == subtitle_id,
            models.ClipCache.padding_before == padding_before,
            models.ClipCache.padding_after == padding_after,
        )
        .first()
    )


def _build_clip_path(episode: models.Episode, subtitle: models.Subtitle, start: float, end: float) -> Path:
    filename = f"S{episode.season:02d}E{episode.episode:02d}_{start:.2f}_{end:.2f}.mp4"
    return settings.clip_cache_dir / filename


def _get_ffmpeg_exe() -> Optional[str]:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _ffmpeg_available() -> bool:
    return _get_ffmpeg_exe() is not None


def _generate_clip(input_path: Path, output_path: Path, start: float, end: float):
    ffmpeg = _get_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("FFmpeg executable not found")
    duration = end - start
    command = [
        ffmpeg,
        "-y",
        "-ss",
        str(start),
        "-t",
        str(duration),
        "-i",
        str(input_path),
        "-c:v",
        "libx264",
        "-crf",
        "23",
        "-preset",
        "fast",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


@router.post("", response_model=schemas.ClipResponse)
def create_clip(request: schemas.ClipRequest, db: Session = Depends(get_db)):
    subtitle = crud.get_subtitle(db, request.subtitle_id)
    if not subtitle:
        raise HTTPException(status_code=404, detail="Subtitle not found")

    episode = subtitle.episode
    if not episode or not episode.video_path:
        raise HTTPException(status_code=400, detail="Episode video not configured")

    video_path = Path(episode.video_path)
    if not video_path.is_absolute():
        video_path = settings.video_dir / video_path
    if not video_path.exists():
        raise HTTPException(status_code=404, detail=f"Video file not found: {video_path}")

    if not _ffmpeg_available():
        raise HTTPException(status_code=500, detail="FFmpeg is not installed or not in PATH")

    start = max(0.0, subtitle.start_time - request.padding_before)
    end = subtitle.end_time + request.padding_after

    existing = _find_clip_cache(db, request.subtitle_id, request.padding_before, request.padding_after)
    if existing and Path(existing.clip_path).exists():
        return schemas.ClipResponse(
            clip_id=existing.id,
            clip_path=existing.clip_path,
            url=f"/api/clips/{existing.id}",
        )

    settings.clip_cache_dir.mkdir(parents=True, exist_ok=True)
    output_path = _build_clip_path(episode, subtitle, start, end)

    try:
        _generate_clip(video_path, output_path, start, end)
    except subprocess.CalledProcessError as exc:
        raise HTTPException(status_code=500, detail=f"FFmpeg failed: {exc.stderr.decode(errors='ignore')}")

    clip_cache = models.ClipCache(
        subtitle_id=request.subtitle_id,
        padding_before=request.padding_before,
        padding_after=request.padding_after,
        clip_path=str(output_path),
    )
    db.add(clip_cache)
    db.commit()
    db.refresh(clip_cache)

    return schemas.ClipResponse(
        clip_id=clip_cache.id,
        clip_path=clip_cache.clip_path,
        url=f"/api/clips/{clip_cache.id}",
    )


@router.get("/{clip_id}")
def get_clip(clip_id: int, db: Session = Depends(get_db)):
    clip_cache = db.query(models.ClipCache).filter(models.ClipCache.id == clip_id).first()
    if not clip_cache:
        raise HTTPException(status_code=404, detail="Clip not found")

    clip_path = Path(clip_cache.clip_path)
    if not clip_path.exists():
        raise HTTPException(status_code=404, detail="Clip file missing")

    return FileResponse(clip_path, media_type="video/mp4", filename=clip_path.name)
