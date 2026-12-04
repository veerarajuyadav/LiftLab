from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import (
    Base,
    engine,
    migrate_legacy_session_schema,
    migrate_legacy_sets,
    migrate_source_prescription_schema,
    migrate_video_schema,
    migrate_analysis_schema,
    migrate_rpe_schema,
    migrate_interpretation_schema,
    migrate_within_video_schema,
    migrate_coaching_schema,
    migrate_professional_coaching_schema,
    migrate_athlete_state_schema,
    migrate_ai_coach_schema,
)
from .routers.api import router

Base.metadata.create_all(bind=engine)
migrate_legacy_session_schema()
migrate_legacy_sets()
migrate_source_prescription_schema()
migrate_video_schema()
migrate_analysis_schema()
migrate_rpe_schema()
migrate_interpretation_schema()
migrate_within_video_schema()
migrate_coaching_schema()
migrate_professional_coaching_schema()
migrate_athlete_state_schema()
migrate_ai_coach_schema()

app = FastAPI(title="LiftLab Local API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
