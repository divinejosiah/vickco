import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

from .database import Base, engine, get_db
from .detection import detection_service
from .models import Camera, DetectionSession

Base.metadata.create_all(bind=engine)

app = FastAPI(title="ChurchVision AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class DetectionStartRequest(BaseModel):
    source: Literal["demo", "live"]
    permission_confirmed: bool = False


def configured_source(source_kind: str) -> str:
    variable = "DEMO_VIDEO_PATH" if source_kind == "demo" else "CAMERA_URL"
    value = os.getenv(variable, "").strip()
    if not value:
        raise HTTPException(status_code=400, detail=f"Configure {variable} in the backend environment.")
    if source_kind == "demo":
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = BACKEND_DIR / path
        if not path.is_file():
            raise HTTPException(status_code=400, detail="The configured demo video file does not exist.")
        return str(path)
    if not value.lower().startswith("rtsp://"):
        raise HTTPException(status_code=400, detail="CAMERA_URL must be an RTSP URL.")
    return value


@app.get("/api/health")
def health():
    return {"ok": True, "service": "churchvision-api"}


@app.get("/api/detection/status")
def detection_status():
    return detection_service.snapshot()


@app.post("/api/detection/start")
def start_detection(request: DetectionStartRequest, db: Session = Depends(get_db)):
    live = request.source == "live"
    if live and not request.permission_confirmed:
        raise HTTPException(status_code=403, detail="Confirm church camera permission before starting.")
    if live and os.getenv("CHURCH_CAMERA_PERMISSION_GRANTED", "").lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Set CHURCH_CAMERA_PERMISSION_GRANTED=true after church authorization.",
        )
    source = configured_source(request.source)
    if detection_service.snapshot()["running"]:
        raise HTTPException(status_code=409, detail="A detection session is already running.")

    camera = (
        db.query(Camera)
        .filter(Camera.source_kind == request.source, Camera.name == request.source.title())
        .first()
    )
    if camera is None:
        camera = Camera(
            name=request.source.title(),
            source_kind=request.source,
            permission_granted=live,
            permission_granted_at=datetime.utcnow() if live else None,
        )
        db.add(camera)
        db.commit()
        db.refresh(camera)

    session_id = str(uuid.uuid4())
    record = DetectionSession(id=session_id, camera_id=camera.id, source_kind=request.source)
    db.add(record)
    db.commit()
    try:
        detection_service.start(session_id, request.source, source)
    except RuntimeError as exc:
        db.delete(record)
        db.commit()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"session_id": session_id, "source_kind": request.source}


@app.post("/api/detection/stop")
def stop_detection(db: Session = Depends(get_db)):
    status = detection_service.stop()
    if status["running"]:
        raise HTTPException(status_code=504, detail="Video processing is still stopping; retry in a moment.")
    session_id = status["session_id"]
    if session_id:
        record = db.get(DetectionSession, session_id)
        if record:
            record.ended_at = datetime.utcnow()
            record.unique_people_estimate = int(status["unique_people_estimate"] or 0)
            record.peak_people_count = int(status["peak_people_count"] or 0)
            db.commit()
    return status


@app.get("/api/detection/stream")
def detection_stream():
    if not detection_service.snapshot()["running"]:
        raise HTTPException(status_code=409, detail="Start a detection session before opening the stream.")
    return StreamingResponse(
        detection_service.stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.get("/api/cameras")
def list_cameras(db: Session = Depends(get_db)):
    cameras = db.query(Camera).order_by(Camera.id).all()
    return [
        {
            "id": camera.id,
            "name": camera.name,
            "source_kind": camera.source_kind,
            "permission_granted": camera.permission_granted,
            "enabled": camera.enabled,
        }
        for camera in cameras
    ]
