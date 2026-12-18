from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from backend.database import Base


class Episode(Base):
    __tablename__ = "episodes"

    id = Column(Integer, primary_key=True, index=True)
    season = Column(Integer, nullable=False, index=True)
    episode = Column(Integer, nullable=False, index=True)
    title = Column(Text, nullable=True)
    video_path = Column(Text, nullable=True)

    subtitles = relationship("Subtitle", back_populates="episode", cascade="all, delete-orphan")


class Subtitle(Base):
    __tablename__ = "subtitles"

    id = Column(Integer, primary_key=True, index=True)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=False, index=True)
    start_time = Column(Float, nullable=False, index=True)
    end_time = Column(Float, nullable=False)
    en_text = Column(Text, nullable=True)
    zh_text = Column(Text, nullable=True)

    episode = relationship("Episode", back_populates="subtitles")


class ShareLink(Base):
    __tablename__ = "share_links"

    id = Column(Integer, primary_key=True, index=True)
    short_code = Column(String(16), unique=True, nullable=False, index=True)
    subtitle_id = Column(Integer, ForeignKey("subtitles.id"), nullable=False)
    context = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ClipCache(Base):
    __tablename__ = "clip_caches"

    id = Column(Integer, primary_key=True, index=True)
    subtitle_id = Column(Integer, ForeignKey("subtitles.id"), nullable=False, index=True)
    padding_before = Column(Float, nullable=False, default=2.0)
    padding_after = Column(Float, nullable=False, default=2.0)
    clip_path = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
