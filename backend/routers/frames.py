import shutil
import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend import crud

router = APIRouter(prefix="/api/frames", tags=["frames"])


def _get_ffmpeg_exe() -> str:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return ""


def _build_frame_path(episode, subtitle) -> Path:
    filename = f"S{episode.season:02d}E{episode.episode:02d}_{subtitle.start_time:.2f}.jpg"
    return settings.video_dir.parent / "frames" / filename


def _generate_frame(video_path: Path, output_path: Path, timestamp: float):
    ffmpeg = _get_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("FFmpeg executable not found")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-y",
        "-ss",
        str(timestamp),
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-q:v",
        "2",
        str(output_path),
    ]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


@router.get("/{subtitle_id}")
def get_frame(subtitle_id: int, db: Session = Depends(get_db)):
    subtitle = crud.get_subtitle(db, subtitle_id)
    if not subtitle:
        raise HTTPException(status_code=404, detail="Subtitle not found")

    episode = subtitle.episode
    if not episode or not episode.video_path:
        raise HTTPException(status_code=400, detail="Episode video not configured")

    video_path = settings.video_dir / episode.video_path
    if not video_path.exists():
        raise HTTPException(status_code=404, detail=f"Video file not found: {video_path}")

    frame_path = _build_frame_path(episode, subtitle)
    if not frame_path.exists():
        try:
            _generate_frame(video_path, frame_path, subtitle.start_time)
        except subprocess.CalledProcessError as exc:
            raise HTTPException(
                status_code=500,
                detail=f"FFmpeg failed: {exc.stderr.decode(errors='ignore')}",
            )

    return FileResponse(frame_path, media_type="image/jpeg")
