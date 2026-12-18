"""Import subtitles into the database.

Supports multiple common file layouts:
- S01E01.en.srt + S01E01.zh.srt
- S01E01.srt (bilingual) + S01E01-EN.srt (English fallback)
- S01E01.srt (bilingual standalone)
"""

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.config import settings
from backend.database import SessionLocal
from backend import crud, schemas


def parse_timestamp(ts: str) -> float:
    """Convert '00:01:02,500' to seconds."""
    ts = ts.strip().replace(".", ",")
    match = re.match(r"(\d+):(\d+):(\d+),(\d+)", ts)
    if not match:
        raise ValueError(f"Invalid timestamp: {ts}")
    h, m, s, ms = map(int, match.groups())
    return h * 3600 + m * 60 + s + ms / 1000.0


def strip_ass_tags(text: str) -> str:
    """Remove ASS override tags like {\\fs16\\an2\\b0}."""
    return re.sub(r"\{[^}]*\}", "", text).strip()


def is_chinese_line(line: str) -> bool:
    """A line is considered Chinese if it contains CJK characters."""
    return bool(re.search(r"[\u4e00-\u9fff]", line))


def parse_srt_cues(path: Path, bilingual: bool = False) -> List[Dict]:
    """Parse an SRT file into cues.

    When bilingual=True, each cue is split into zh_text/en_text.
    Otherwise the whole text is returned in 'text'.
    """
    text = read_text_with_fallback(path)
    cues = []
    blocks = re.split(r"\n\s*\n", text.strip())
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 2:
            continue
        timestamp_line = next((line for line in lines if "-->" in line), None)
        if not timestamp_line:
            continue
        text_lines = [line for line in lines if line is not timestamp_line]
        try:
            start_str, end_str = timestamp_line.split("-->")
            start_time = parse_timestamp(start_str)
            end_time = parse_timestamp(end_str)
        except ValueError:
            continue

        # Drop the cue number line if present (handle BOM prefix)
        if text_lines and text_lines[0].lstrip("\ufeff").isdigit():
            text_lines = text_lines[1:]

        cleaned_lines = [strip_ass_tags(line) for line in text_lines if strip_ass_tags(line)]
        if not cleaned_lines:
            continue

        cue = {"start_time": start_time, "end_time": end_time}
        if bilingual:
            zh_lines = [line for line in cleaned_lines if is_chinese_line(line)]
            en_lines = [line for line in cleaned_lines if not is_chinese_line(line)]
            cue["zh_text"] = "\n".join(zh_lines) if zh_lines else None
            cue["en_text"] = "\n".join(en_lines) if en_lines else None
        else:
            cue["text"] = "\n".join(cleaned_lines)
        cues.append(cue)
    return cues


def read_text_with_fallback(path: Path) -> str:
    """Try UTF-8 first, then common Chinese encodings."""
    encodings = ["utf-8", "utf-8-sig", "gbk", "gb2312", "big5", "latin-1"]
    for encoding in encodings:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {path} with any known encoding")


def parse_season_episode(filename: str) -> Optional[Tuple[int, int]]:
    """Parse 'S01E01.xxx.srt' -> (1, 1)."""
    match = re.search(r"[Ss](\d+)[Ee](\d+)", filename)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def group_subtitle_files(subtitle_dir: Path) -> Dict[Tuple[int, int], List[Path]]:
    """Group subtitle files by season/episode."""
    groups: Dict[Tuple[int, int], List[Path]] = {}
    for path in sorted(subtitle_dir.glob("*.srt")):
        parsed = parse_season_episode(path.name)
        if parsed is None:
            continue
        groups.setdefault(parsed, []).append(path)
    return groups


def find_video_path(season: int, episode: int) -> Optional[Path]:
    """Find a video file matching S{season:02d}E{episode:02d}.*."""
    video_dir = settings.video_dir
    if not video_dir.exists():
        return None
    pattern = f"S{season:02d}E{episode:02d}.*"
    matches = list(video_dir.glob(pattern))
    return matches[0] if matches else None


def load_cues_for_episode(paths: List[Path], season: int, episode: int) -> List[Dict]:
    """Load best available bilingual cues for an episode."""
    # Find bilingual/primary file: prefer one without explicit language suffix
    primary = None
    en_fallback = None
    zh_fallback = None

    for path in paths:
        name_lower = path.name.lower()
        # Strip season/episode prefix to inspect suffix
        suffix = re.sub(r"^[Ss]\d+[Ee]\d+", "", path.stem).lower()
        if suffix in ("", ".srt"):
            primary = path
        elif suffix in ("-en", ".en", "_en", "-english", ".english"):
            en_fallback = path
        elif suffix in ("-zh", ".zh", "_zh", "-chs", ".chs", "-cht", ".cht"):
            zh_fallback = path

    # If no clear primary, use anything that isn't a fallback
    if primary is None:
        for path in paths:
            if path not in (en_fallback, zh_fallback):
                primary = path
                break

    if primary is None and en_fallback is None and zh_fallback is None:
        return []

    # Try parsing primary as bilingual
    bilingual_cues = parse_srt_cues(primary, bilingual=True) if primary else []

    # Fill missing languages from fallback files
    if en_fallback and (not bilingual_cues or not any(c.get("en_text") for c in bilingual_cues)):
        en_cues = parse_srt_cues(en_fallback, bilingual=False)
        if not bilingual_cues:
            bilingual_cues = [{**c, "en_text": c.pop("text"), "zh_text": None} for c in en_cues]
        else:
            bilingual_cues = _merge_cues(bilingual_cues, en_cues, "en_text")

    if zh_fallback and (not bilingual_cues or not any(c.get("zh_text") for c in bilingual_cues)):
        zh_cues = parse_srt_cues(zh_fallback, bilingual=False)
        if not bilingual_cues:
            bilingual_cues = [{**c, "zh_text": c.pop("text"), "en_text": None} for c in zh_cues]
        else:
            bilingual_cues = _merge_cues(bilingual_cues, zh_cues, "zh_text")

    return bilingual_cues


def _merge_cues(base_cues: List[Dict], fallback_cues: List[Dict], target_key: str) -> List[Dict]:
    """Merge fallback text into base cues by nearest start_time."""
    merged = []
    for base in base_cues:
        best_text = None
        best_diff = float("inf")
        for fb in fallback_cues:
            diff = abs(fb["start_time"] - base["start_time"])
            if diff < best_diff:
                best_diff = diff
                best_text = fb.get("text") or fb.get(target_key)
        new_cue = dict(base)
        if best_text and not new_cue.get(target_key):
            new_cue[target_key] = best_text
        merged.append(new_cue)
    return merged


def import_subtitles():
    subtitle_dir = settings.subtitle_dir
    if not subtitle_dir.exists():
        print(f"Subtitle directory does not exist: {subtitle_dir}")
        return

    groups = group_subtitle_files(subtitle_dir)
    if not groups:
        print(f"No subtitle files found in {subtitle_dir}")
        return

    db = SessionLocal()
    try:
        total_cues = 0
        for (season, episode), paths in sorted(groups.items()):
            cues = load_cues_for_episode(paths, season, episode)
            if not cues:
                print(f"Skipping S{season:02d}E{episode:02d}: no parseable cues")
                continue

            db_episode = crud.get_episode_by_season_episode(db, season=season, episode=episode)
            if db_episode:
                db.delete(db_episode)
                db.commit()

            video_path = find_video_path(season, episode)
            db_episode = crud.create_episode(
                db,
                schemas.EpisodeCreate(
                    season=season,
                    episode=episode,
                    title=f"S{season:02d}E{episode:02d}",
                    video_path=video_path.name if video_path else None,
                ),
            )

            for cue in cues:
                crud.create_subtitle(
                    db,
                    schemas.SubtitleCreate(
                        episode_id=db_episode.id,
                        start_time=cue["start_time"],
                        end_time=cue["end_time"],
                        en_text=cue.get("en_text"),
                        zh_text=cue.get("zh_text"),
                    ),
                )
            total_cues += len(cues)
            video_info = f" + video {video_path.name}" if video_path else " (no video)"
            print(f"Imported S{season:02d}E{episode:02d}: {len(cues)} cues{video_info}")

        print(f"Total imported cues: {total_cues}")
    finally:
        db.close()


if __name__ == "__main__":
    import_subtitles()
