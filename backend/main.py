from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.routers import clips, frames, random as random_router, search, share

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search.router)
app.include_router(clips.router)
app.include_router(frames.router)
app.include_router(random_router.router)
app.include_router(share.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "app_name": settings.app_name}


@app.get("/")
def root():
    return {"message": "Welcome to TBBT Quote Search API"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
