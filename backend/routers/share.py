import random
import string

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import crud, models, schemas

router = APIRouter(tags=["share"])


def _generate_short_code(length: int = 8) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choices(alphabet, k=length))


@router.post("/api/share", response_model=schemas.ShareResponse)
def create_share(request: schemas.ShareRequest, db: Session = Depends(get_db)):
    subtitle = crud.get_subtitle(db, request.subtitle_id)
    if not subtitle:
        raise HTTPException(status_code=404, detail="Subtitle not found")

    for _ in range(10):
        short_code = _generate_short_code()
        existing = (
            db.query(models.ShareLink)
            .filter(models.ShareLink.short_code == short_code)
            .first()
        )
        if not existing:
            break
    else:
        raise HTTPException(status_code=500, detail="Could not generate unique short code")

    import json

    share_link = models.ShareLink(
        short_code=short_code,
        subtitle_id=request.subtitle_id,
        context=json.dumps(request.context) if request.context else None,
    )
    db.add(share_link)
    db.commit()
    db.refresh(share_link)

    return schemas.ShareResponse(
        short_code=short_code,
        share_url=f"/s/{short_code}",
    )


@router.get("/s/{short_code}")
def resolve_share(short_code: str, db: Session = Depends(get_db)):
    share_link = (
        db.query(models.ShareLink)
        .filter(models.ShareLink.short_code == short_code)
        .first()
    )
    if not share_link:
        raise HTTPException(status_code=404, detail="Share link not found")

    import json

    return {
        "subtitle_id": share_link.subtitle_id,
        "context": json.loads(share_link.context) if share_link.context else None,
    }
