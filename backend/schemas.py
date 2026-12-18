from pydantic import BaseModel, ConfigDict
from typing import Optional


class EpisodeBase(BaseModel):
    season: int
    episode: int
    title: Optional[str] = None
    video_path: Optional[str] = None


class EpisodeCreate(EpisodeBase):
    pass


class EpisodeResponse(EpisodeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class SubtitleBase(BaseModel):
    start_time: float
    end_time: float
    en_text: Optional[str] = None
    zh_text: Optional[str] = None


class SubtitleCreate(SubtitleBase):
    episode_id: int


class SubtitleResponse(SubtitleBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    episode_id: int


class SearchResult(BaseModel):
    id: int
    season: int
    episode: int
    start_time: float
    end_time: float
    en_text: Optional[str]
    zh_text: Optional[str]
    matched_text: Optional[str] = None
    matched_lang: Optional[str] = None


class SearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    results: list[SearchResult]


class ClipRequest(BaseModel):
    subtitle_id: int
    padding_before: float = 2.0
    padding_after: float = 2.0


class ClipResponse(BaseModel):
    clip_id: int
    clip_path: str
    url: str


class ShareRequest(BaseModel):
    subtitle_id: int
    context: Optional[dict] = None


class ShareResponse(BaseModel):
    short_code: str
    share_url: str
