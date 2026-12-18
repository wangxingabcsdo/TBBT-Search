from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TBBT Quote Search"
    debug: bool = True
    database_url: str = "sqlite:///./data/app.db"
    video_dir: Path = Path("./data/videos")
    subtitle_dir: Path = Path("./data/subtitles")
    clip_cache_dir: Path = Path("./data/clips")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
