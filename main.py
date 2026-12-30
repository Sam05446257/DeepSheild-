import json
import secrets
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, engine, ensure_sqlite_columns, get_db
from .metadata import extract_image_metadata
from .models import Investigation, User
from .auth import create_token, hash_password, optional_current_user, verify_password
from pydantic import BaseModel, Field
from .ai_detector import analyze_ai_generated
from .manipulation import analyze_manipulation
from .video_processing import analyze_video
from .reverse_search import reverse_search_image
from .comparison import compare_images
from fastapi.responses import Response


Base.metadata.create_all(bind=engine)
ensure_sqlite_columns()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="DeepShield media forensics API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".webm"}


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "DeepShield API"}


@app.get("/api/auth/status")
def auth_status():
    return {"enabled": settings.auth_enabled}


@app.get("/api/auth/me")
def auth_me(user: User | None = Depends(optional_current_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return {"email": user.email, "id": user.id}


@app.post("/api/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if not settings.auth_enabled:
        raise HTTPException(status_code=403, detail="Authentication is disabled in the current configuration.")
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account already exists for this email.")
    user = User(id=str(uuid4()), email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": create_token(user.id, user.email), "token_type": "bearer", "email": user.email}


@app.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    if not settings.auth_enabled:
        raise HTTPException(status_code=403, detail="Authentication is disabled in the current configuration.")
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return {"access_token": create_token(user.id, user.email), "token_type": "bearer", "email": user.email}


@app.post("/api/analyze/image")
async def analyze_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file name is required.")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload JPG, JPEG, PNG, or WEBP.",
        )

    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )

    upload_dir = Path(settings.uploads_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex}_{secrets.token_hex(8)}{suffix}"
    saved_path = upload_dir / safe_name

    try:
        saved_path.write_bytes(content)
        analysis = extract_image_metadata(saved_path)
        ai_analysis = analyze_ai_generated(saved_path)
        manipulation = analyze_manipulation(saved_path)
    except ValueError as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Image metadata extraction failed.")

    investigation_id = str(uuid4())
    created_at = datetime.utcnow()
    result = {
        "investigation_id": investigation_id,
        "file_name": file.filename,
        **analysis,
        "ai_analysis": ai_analysis,
        "manipulation": manipulation,
        "timestamp": created_at.isoformat(),
    }
    record = Investigation(
        id=investigation_id,
        media_type="image",
        file_name=file.filename,
        file_size=len(content),
        format=analysis["file"]["type"],
        dimensions=(
            f"{analysis['file']['dimensions']['width']}x"
            f"{analysis['file']['dimensions']['height']}"
        ),
        status="analysis_complete",
        result_json=json.dumps(result),
        owner_id=user.id if user else None,
    )
    db.add(record)
    db.commit()
    saved_path.unlink(missing_ok=True)

    return result


@app.post("/api/analyze/video")
async def analyze_video_upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file name is required.")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload MP4, MOV, M4V, AVI, or WEBM.",
        )

    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )

    upload_dir = Path(settings.uploads_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex}_{secrets.token_hex(8)}{suffix}"
    saved_path = upload_dir / safe_name

    try:
        saved_path.write_bytes(content)
        video_analysis = analyze_video(saved_path)
    except ValueError as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Video frame extraction failed.")

    investigation_id = str(uuid4())
    created_at = datetime.utcnow()
    result = {
        "investigation_id": investigation_id,
        "file_name": file.filename,
        "file": {
            "name": file.filename,
            "type": suffix.removeprefix(".").upper(),
            "size_bytes": len(content),
        },
        "video": video_analysis,
        "timestamp": created_at.isoformat(),
    }
    record = Investigation(
        id=investigation_id,
        media_type="video",
        file_name=file.filename,
        file_size=len(content),
        format=suffix.removeprefix(".").upper(),
        dimensions=(
            f"{video_analysis['dimensions']['width']}x"
            f"{video_analysis['dimensions']['height']}"
        ),
        status="frame_analysis_complete",
        result_json=json.dumps(result),
        owner_id=user.id if user else None,
    )
    db.add(record)
    db.commit()
    saved_path.unlink(missing_ok=True)

    return result


@app.post("/api/investigate/reverse")
async def reverse_investigation(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file name is required.")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload JPG, JPEG, PNG, or WEBP.",
        )

    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )

    upload_dir = Path(settings.uploads_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex}_{secrets.token_hex(8)}{suffix}"
    saved_path = upload_dir / safe_name

    try:
        saved_path.write_bytes(content)
        search = await reverse_search_image(saved_path)
    except Exception:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Reverse image investigation failed.")

    investigation_id = str(uuid4())
    created_at = datetime.utcnow()
    result = {
        "investigation_id": investigation_id,
        "file_name": file.filename,
        "file": {
            "name": file.filename,
            "type": suffix.removeprefix(".").upper(),
            "size_bytes": len(content),
        },
        "reverse_search": search,
        "timestamp": created_at.isoformat(),
    }
    record = Investigation(
        id=investigation_id,
        media_type="image",
        file_name=file.filename,
        file_size=len(content),
        format=suffix.removeprefix(".").upper(),
        dimensions=None,
        status="reverse_search_complete",
        result_json=json.dumps(result),
        owner_id=user.id if user else None,
    )
    db.add(record)
    db.commit()
    saved_path.unlink(missing_ok=True)

    return result


@app.post("/api/compare")
async def compare_media(
    first: UploadFile = File(...),
    second: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    for upload in (first, second):
        if not upload.filename:
            raise HTTPException(status_code=400, detail="Both file names are required.")
        if Path(upload.filename).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=415,
                detail="Both files must be JPG, JPEG, PNG, or WEBP.",
            )

    upload_dir = Path(settings.uploads_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_paths = []
    contents = []
    try:
        for upload in (first, second):
            content = await upload.read(settings.max_upload_mb * 1024 * 1024 + 1)
            if len(content) > settings.max_upload_mb * 1024 * 1024:
                raise HTTPException(status_code=413, detail="One file exceeds the upload limit.")
            suffix = Path(upload.filename).suffix.lower()
            saved_path = upload_dir / f"{uuid4().hex}_{secrets.token_hex(8)}{suffix}"
            saved_path.write_bytes(content)
            saved_paths.append(saved_path)
            contents.append(content)
        comparison = compare_images(saved_paths[0], saved_paths[1])
    except HTTPException:
        for saved_path in saved_paths:
            saved_path.unlink(missing_ok=True)
        raise
    except ValueError as exc:
        for saved_path in saved_paths:
            saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        for saved_path in saved_paths:
            saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Media comparison failed.")

    investigation_id = str(uuid4())
    created_at = datetime.utcnow()
    result = {
        "investigation_id": investigation_id,
        "first_file_name": first.filename,
        "second_file_name": second.filename,
        "comparison": comparison,
        "timestamp": created_at.isoformat(),
    }
    record = Investigation(
        id=investigation_id,
        media_type="comparison",
        file_name=f"{first.filename} / {second.filename}",
        file_size=sum(len(content) for content in contents),
        format="IMAGE",
        dimensions=(
            f"{comparison['first_dimensions']['width']}x"
            f"{comparison['first_dimensions']['height']} / "
            f"{comparison['second_dimensions']['width']}x"
            f"{comparison['second_dimensions']['height']}"
        ),
        status="comparison_complete",
        result_json=json.dumps(result),
        owner_id=user.id if user else None,
    )
    db.add(record)
    db.commit()
    for saved_path in saved_paths:
        saved_path.unlink(missing_ok=True)
    return result


@app.get("/api/investigations")
def list_investigations(
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    query = db.query(Investigation)
    if settings.auth_enabled:
        query = query.filter(Investigation.owner_id == user.id)
    records = query.order_by(Investigation.created_at.desc()).all()
    return [
        {
            "id": record.id,
            "media_type": record.media_type,
            "file_name": record.file_name,
            "file_size": record.file_size,
            "format": record.format,
            "dimensions": record.dimensions,
            "status": record.status,
            "created_at": record.created_at.isoformat(),
        }
        for record in records
    ]


@app.get("/api/investigations/{investigation_id}")
def get_investigation(
    investigation_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    query = db.query(Investigation).filter(Investigation.id == investigation_id)
    if settings.auth_enabled:
        query = query.filter(Investigation.owner_id == user.id)
    record = query.first()
    if record is None:
        raise HTTPException(status_code=404, detail="Investigation record not found.")
    return json.loads(record.result_json)


@app.delete("/api/investigations/{investigation_id}")
def delete_investigation(
    investigation_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    query = db.query(Investigation).filter(Investigation.id == investigation_id)
    if settings.auth_enabled:
        query = query.filter(Investigation.owner_id == user.id)
    record = query.first()
    if record is None:
        raise HTTPException(status_code=404, detail="Investigation record not found.")
    db.delete(record)
    db.commit()
    return {"deleted": True, "investigation_id": investigation_id}


@app.get("/api/investigations/{investigation_id}/pdf")
def investigation_pdf(
    investigation_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_current_user),
):
    query = db.query(Investigation).filter(Investigation.id == investigation_id)
    if settings.auth_enabled:
        query = query.filter(Investigation.owner_id == user.id)
    record = query.first()
    if record is None:
        raise HTTPException(status_code=404, detail="Investigation record not found.")
    payload = json.loads(record.result_json)

    from io import BytesIO
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("DeepShield", styles["Title"]),
        Paragraph("Digital Media Forensic Investigation Report", styles["Heading2"]),
        Spacer(1, 12),
    ]

    details = [
        ["Investigation ID", investigation_id],
        ["Media type", record.media_type],
        ["File name", record.file_name],
        ["Analysis date", record.created_at.isoformat()],
        ["Status", record.status],
        ["Dimensions", record.dimensions or "Unavailable"],
    ]
    table = Table(details, colWidths=[120, 380])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F2F5F7")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#AAB7C4")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(table)
    story.append(Spacer(1, 16))

    def add_heading(title: str, text: str):
        story.append(Paragraph(title, styles["Heading3"]))
        story.append(Paragraph(text or "Not available", styles["BodyText"]))
        story.append(Spacer(1, 8))

    if "ai_analysis" in payload:
        add_heading("AI-generated image findings", payload["ai_analysis"].get("message", ""))
        add_heading("Classification", payload["ai_analysis"].get("classification", "Inconclusive"))
    if "manipulation" in payload:
        add_heading("Manipulation analysis", payload["manipulation"].get("limitation", ""))
    if "video" in payload:
        add_heading("Video frame summary", payload["video"].get("summary", ""))
        add_heading("Limitations", payload["video"].get("limitations", ""))
    if "reverse_search" in payload:
        add_heading("Reverse search status", payload["reverse_search"].get("message", ""))
        add_heading("Search results", str(len(payload["reverse_search"].get("results", []))))
    if "comparison" in payload:
        add_heading("Comparison summary", payload["comparison"].get("summary", ""))
        add_heading("Similarity", str(payload["comparison"].get("similarity", "Not available")))
        add_heading("Comparison limitations", payload["comparison"].get("limitation", ""))

    add_heading(
        "Technical limitation",
        "Findings are analytical indicators and do not establish authenticity, provenance, common origin, or manipulation by themselves.",
    )
    document.build(story)
    buffer.seek(0)
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="DeepShield-{investigation_id}.pdf"'},
    )
