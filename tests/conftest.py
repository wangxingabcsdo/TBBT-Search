import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend import models


SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="function")
def db_session():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function", autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def sample_data(db_session):
    episode = models.Episode(season=1, episode=1, title="Pilot", video_path="missing_video.mkv")
    db_session.add(episode)
    db_session.commit()
    db_session.refresh(episode)

    subtitles = [
        models.Subtitle(
            episode_id=episode.id,
            start_time=1.0,
            end_time=3.5,
            en_text="Our whole universe was in a hot, dense state",
            zh_text="我们的整个宇宙处于炽热致密状态",
        ),
        models.Subtitle(
            episode_id=episode.id,
            start_time=10.0,
            end_time=12.5,
            en_text="Hello, I'm Leonard Hofstadter",
            zh_text="你好，我是莱纳德·霍夫斯塔特",
        ),
    ]
    db_session.add_all(subtitles)
    db_session.commit()
    return episode, subtitles
