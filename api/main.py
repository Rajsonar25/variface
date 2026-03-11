"""
FastAPI Main Application for Deepfake Detection
Serves the deepfake detection model via REST API.
"""

import asyncio
import os
import sys
import time
import uuid
import base64
import logging
from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, HTTPException, Request, Header
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

try:
    from supabase import create_client
except Exception:
    create_client = None

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from api.schemas import (
    PredictionRequest, PredictionResult, PredictionWithHeatmap,
    BatchPredictionRequest, BatchPredictionResponse, HealthCheckResponse,
    ErrorResponse, APIConfig, VideoPredictionResult, AggregationDetail,
    FrameTimelineEntry, AudioAnalysisResult, CombinedScoreResult,
    UrlAnalyzeRequest, UrlAnalyzeResponse,
)

# Lazy import ML dependencies to avoid PyTorch loading issues on startup
DeepfakePredictor = None
VideoDeepfakePredictor = None
CLASS_NAMES = {}

def _import_ml_dependencies():
    """Lazy load ML dependencies when first prediction is made."""
    global DeepfakePredictor, VideoDeepfakePredictor, CLASS_NAMES
    if DeepfakePredictor is None:
        try:
            from src.inference import DeepfakePredictor as _Predictor
            from src.video_inference import VideoDeepfakePredictor as _VideoPredictor
            from src.config import CLASS_NAMES as _classes
            DeepfakePredictor = _Predictor
            VideoDeepfakePredictor = _VideoPredictor
            CLASS_NAMES = _classes
            return True
        except Exception as e:
            logger.error(f"Failed to load ML dependencies: {e}")
            return False
    return True

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Version
API_VERSION = "1.0.0"

# ==================== FASTAPI APPLICATION ====================

app = FastAPI(
    title="Deepfake Detection API",
    description="Deep learning model for detecting deepfake images",
    version=API_VERSION,
)

# ==================== CORS CONFIGURATION ====================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== GLOBAL STATE ====================

class AppState:
    """Application state management."""
    predictor = None
    video_predictor = None
    supabase_client = None
    supabase_enabled = False
    start_time = time.time()
    total_predictions = 0
    real_count = 0
    deepfake_count = 0
    total_processing_time = 0
    video_predictions = 0


@app.on_event("startup")
async def startup_event():
    """Initialize model and optional Supabase client when server starts."""
    logger.info("\n🚀 Starting Deepfake Detection API...")

    # Load environment values from common locations used in this workspace.
    project_root = Path(__file__).parent.parent
    load_dotenv(project_root / ".env", override=False)
    load_dotenv(project_root / "backend" / ".env", override=False)

    try:
        # Try to load ML dependencies and model
        logger.info("Attempting to load ML dependencies...")
        if _import_ml_dependencies():
            try:
                logger.info(f"Loading model from: {APIConfig.MODEL_PATH}")
                AppState.predictor = DeepfakePredictor(
                    model_path=APIConfig.MODEL_PATH,
                    device=APIConfig.DEVICE
                )
                # Video predictor reuses the same loaded model
                AppState.video_predictor = VideoDeepfakePredictor(
                    predictor=AppState.predictor
                )
                logger.info("✅ Model loaded successfully (image + video)!")
            except Exception as model_error:
                logger.warning(f"⚠️ Model loading failed: {model_error}")
                logger.warning("⚠️ API will start but ML predictions will be unavailable")
                AppState.predictor = None
        else:
            logger.warning("⚠️ ML dependencies unavailable. API will start but predictions will be disabled.")
            AppState.predictor = None

        # Initialize Supabase client if credentials and package are available.
        supabase_url = os.getenv("SUPABASE_URL", "").strip()
        supabase_service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

        if create_client and supabase_url and supabase_service_role_key:
            AppState.supabase_client = create_client(supabase_url, supabase_service_role_key)
            AppState.supabase_enabled = True
            logger.info("✅ Supabase persistence enabled")
        else:
            AppState.supabase_client = None
            AppState.supabase_enabled = False
            logger.warning("⚠️ Supabase persistence disabled (missing package or env vars)")

        logger.info(f"🌐 API running on {APIConfig.HOST}:{APIConfig.PORT}")
        logger.info("✅ Server started successfully!")
    except Exception as e:
        logger.error(f"❌ Failed to initialize API startup resources: {str(e)}")
        # Don't raise - allow server to start anyway
        logger.warning("⚠️ Starting server with limited functionality")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup when server shuts down."""
    logger.info("🛑 Shutting down API...")
    # Any cleanup code here


# ==================== UTILITY FUNCTIONS ====================

def base64_to_image(base64_string, max_size=(224, 224)):
    """
    Convert base64 string to image array.
    
    Args:
        base64_string (str): Base64 encoded image
        max_size (tuple): Max image size
    
    Returns:
        tuple: (image_array, error_message) or (image_array, None) if successful
    """
    try:
        # Decode base64
        image_data = base64.b64decode(base64_string)
        
        # Convert to numpy array
        nparr = np.frombuffer(image_data, np.uint8)
        
        # Decode image
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            return None, "Failed to decode image"
        
        return image, None
    
    except Exception as e:
        return None, f"Error decoding image: {str(e)}"


def image_to_base64(image_array):
    """
    Convert image array to base64 string.
    
    Args:
        image_array (np.ndarray): Image array
    
    Returns:
        str: Base64 encoded image
    """
    try:
        if image_array is None:
            return None

        # Ensure OpenCV-compatible dtype/range.
        if isinstance(image_array, np.ndarray):
            if image_array.dtype != np.uint8:
                if image_array.max() <= 1.0:
                    image_array = (image_array * 255).clip(0, 255).astype(np.uint8)
                else:
                    image_array = image_array.clip(0, 255).astype(np.uint8)

        _, buffer = cv2.imencode('.jpg', image_array)
        image_base64 = base64.b64encode(buffer).decode('utf-8')
        return image_base64
    except Exception as e:
        logger.error(f"Error encoding image: {str(e)}")
        return None


def update_stats(prediction_result, processing_time):
    """Update API statistics."""
    AppState.total_predictions += 1
    AppState.total_processing_time += processing_time

    if prediction_result['label'] == 'REAL':
        AppState.real_count += 1
    else:
        AppState.deepfake_count += 1


def _safe_probability(probabilities: dict, *keys: str) -> float | None:
    """Read the first available probability key and coerce to float."""
    for key in keys:
        if key in probabilities:
            try:
                return float(probabilities[key])
            except Exception:
                return None
    return None


def _persist_prediction_to_supabase(
    file: UploadFile,
    file_bytes: bytes,
    image: np.ndarray,
    result: dict,
    processing_time_ms: float,
    user_email: str | None,
):
    """Persist user, image, and prediction records to Supabase.

    This is intentionally fail-safe; prediction responses should still succeed
    even when persistence fails due to missing buckets or schema mismatch.
    """
    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return

    client = AppState.supabase_client
    email = (user_email or "local-user@variface.local").strip().lower()
    if not email:
        email = "local-user@variface.local"

    try:
        # 1) Upsert/find user.
        user_resp = client.table("users").select("id").eq("email", email).limit(1).execute()
        if user_resp.data:
            user_id = user_resp.data[0]["id"]
            client.table("users").update({
                "last_login": datetime.now(timezone.utc).isoformat()
            }).eq("id", user_id).execute()
        else:
            created_user = client.table("users").insert({
                "email": email,
                "provider": "email",
                "provider_id": email,
                "display_name": email.split("@")[0],
                "last_login": datetime.now(timezone.utc).isoformat(),
                "is_active": True,
            }).execute()
            if not created_user.data:
                raise RuntimeError("User insert returned no rows")
            user_id = created_user.data[0]["id"]

        # 2) Store original upload in Supabase Storage (if bucket exists).
        extension = Path(file.filename or "upload.jpg").suffix.lower() or ".jpg"
        upload_storage_path = f"{user_id}/{uuid.uuid4()}{extension}"
        image_url = f"local://{upload_storage_path}"

        try:
            client.storage.from_("user-uploads").upload(
                path=upload_storage_path,
                file=file_bytes,
                file_options={"content-type": file.content_type or "image/jpeg"},
            )
            image_url = client.storage.from_("user-uploads").get_public_url(upload_storage_path)
        except Exception as storage_error:
            logger.warning(f"Supabase storage upload skipped/failed: {storage_error}")

        height, width = int(image.shape[0]), int(image.shape[1])
        image_insert = client.table("images").insert({
            "user_id": user_id,
            "filename": file.filename or "upload.jpg",
            "file_size": len(file_bytes),
            "mime_type": file.content_type or "image/jpeg",
            "image_url": image_url,
            "storage_path": upload_storage_path,
            "width": width,
            "height": height,
        }).execute()

        if not image_insert.data:
            raise RuntimeError("Image insert returned no rows")
        image_id = image_insert.data[0]["id"]

        # 3) Optionally upload generated heatmaps.
        heatmap_url = None
        blended_url = None

        heatmap_image = result.get("heatmap")
        blended_image = result.get("blended_image")

        if isinstance(heatmap_image, np.ndarray):
            ok, heatmap_buf = cv2.imencode(".jpg", heatmap_image)
            if ok:
                heatmap_path = f"{user_id}/{image_id}_heatmap.jpg"
                try:
                    client.storage.from_("heatmaps").upload(
                        path=heatmap_path,
                        file=heatmap_buf.tobytes(),
                        file_options={"content-type": "image/jpeg"},
                    )
                    heatmap_url = client.storage.from_("heatmaps").get_public_url(heatmap_path)
                except Exception as heatmap_err:
                    logger.warning(f"Supabase heatmap upload skipped/failed: {heatmap_err}")

        if isinstance(blended_image, np.ndarray):
            ok, blended_buf = cv2.imencode(".jpg", blended_image)
            if ok:
                blended_path = f"{user_id}/{image_id}_blended.jpg"
                try:
                    client.storage.from_("heatmaps").upload(
                        path=blended_path,
                        file=blended_buf.tobytes(),
                        file_options={"content-type": "image/jpeg"},
                    )
                    blended_url = client.storage.from_("heatmaps").get_public_url(blended_path)
                except Exception as blended_err:
                    logger.warning(f"Supabase blended upload skipped/failed: {blended_err}")

        # 4) Save prediction row.
        probabilities = result.get("probabilities", {}) or {}
        real_probability = _safe_probability(probabilities, "REAL", "real", "Real")
        deepfake_probability = _safe_probability(probabilities, "DEEPFAKE", "deepfake", "FAKE", "fake")

        client.table("predictions").insert({
            "image_id": image_id,
            "user_id": user_id,
            "result": result.get("label"),
            "confidence": float(result.get("confidence", 0.0)),
            "real_probability": real_probability,
            "deepfake_probability": deepfake_probability,
            "heatmap_url": heatmap_url,
            "blended_url": blended_url,
            "processing_time_ms": float(processing_time_ms),
            "model_version": API_VERSION,
            "metadata": {
                "filename": file.filename,
                "content_type": file.content_type,
            },
        }).execute()

    except Exception as persist_error:
        logger.warning(f"Supabase persistence failed: {persist_error}")


def _persist_video_prediction_to_supabase(
    file: UploadFile,
    file_bytes: bytes,
    result: dict,
    user_email: str | None,
):
    """Persist video prediction to Supabase (fail-safe)."""
    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return

    client = AppState.supabase_client
    email = (user_email or "local-user@variface.local").strip().lower()
    if not email:
        email = "local-user@variface.local"

    try:
        # 1) Upsert/find user.
        user_resp = client.table("users").select("id").eq("email", email).limit(1).execute()
        if user_resp.data:
            user_id = user_resp.data[0]["id"]
            client.table("users").update({
                "last_login": datetime.now(timezone.utc).isoformat()
            }).eq("id", user_id).execute()
        else:
            created_user = client.table("users").insert({
                "email": email,
                "provider": "email",
                "provider_id": email,
                "display_name": email.split("@")[0],
                "last_login": datetime.now(timezone.utc).isoformat(),
                "is_active": True,
            }).execute()
            if not created_user.data:
                raise RuntimeError("User insert returned no rows")
            user_id = created_user.data[0]["id"]

        # 2) Store video in Supabase Storage.
        extension = Path(file.filename or "upload.mp4").suffix.lower() or ".mp4"
        upload_storage_path = f"{user_id}/{uuid.uuid4()}{extension}"
        video_url = f"local://{upload_storage_path}"

        try:
            client.storage.from_("user-uploads").upload(
                path=upload_storage_path,
                file=file_bytes,
                file_options={"content-type": file.content_type or "video/mp4"},
            )
            video_url = client.storage.from_("user-uploads").get_public_url(upload_storage_path)
        except Exception as storage_error:
            logger.warning(f"Supabase video storage upload skipped/failed: {storage_error}")

        # 3) Insert a record in the images table (media_type distinguishes it).
        media_insert = client.table("images").insert({
            "user_id": user_id,
            "filename": file.filename or "upload.mp4",
            "file_size": len(file_bytes),
            "mime_type": file.content_type or "video/mp4",
            "image_url": video_url,
            "storage_path": upload_storage_path,
            "width": 0,
            "height": 0,
        }).execute()

        if not media_insert.data:
            raise RuntimeError("Media insert returned no rows")
        media_id = media_insert.data[0]["id"]

        # 4) Save prediction row.
        client.table("predictions").insert({
            "image_id": media_id,
            "user_id": user_id,
            "result": result.get("prediction"),
            "confidence": float(result.get("confidence", 0.0)),
            "real_probability": 1.0 - float(result.get("confidence", 0.0)) if result.get("prediction") == "DEEPFAKE" else float(result.get("confidence", 0.0)),
            "deepfake_probability": float(result.get("confidence", 0.0)) if result.get("prediction") == "DEEPFAKE" else 1.0 - float(result.get("confidence", 0.0)),
            "heatmap_url": None,
            "blended_url": None,
            "processing_time_ms": float(result.get("processed_time_ms", 0)),
            "model_version": API_VERSION,
            "metadata": {
                "media_type": "video",
                "filename": file.filename,
                "content_type": file.content_type,
                "frames_analyzed": result.get("frames_analyzed", 0),
                "deepfake_ratio": result.get("deepfake_ratio", 0),
                "duration_sec": result.get("duration_sec", 0),
                "frame_scores": result.get("frame_scores", []),
            },
        }).execute()

    except Exception as persist_error:
        logger.warning(f"Supabase video persistence failed: {persist_error}")


def _resolve_user_email_from_auth(authorization: str | None) -> str | None:
    """Validate a Bearer token via Supabase and return the user email.

    Returns *None* when the token is missing/invalid or Supabase is not
    configured – callers can then decide whether to reject or permit the
    request as an anonymous one.
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        return None
    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return None
    try:
        user_response = AppState.supabase_client.auth.get_user(token)
        auth_user = user_response.user
        if auth_user and auth_user.email:
            _sync_auth_user_to_users_table(auth_user)
            return auth_user.email.strip().lower()
    except Exception as e:
        logger.warning(f"Token auth resolution failed: {e}")
    return None


def _sync_auth_user_to_users_table(auth_user) -> str | None:
    """Ensure authenticated user exists in public.users and update last_login."""
    if not AppState.supabase_enabled or AppState.supabase_client is None or not auth_user:
        return None

    try:
        client = AppState.supabase_client
        email = (getattr(auth_user, "email", "") or "").strip().lower()
        if not email:
            return None

        app_metadata = getattr(auth_user, "app_metadata", {}) or {}
        user_metadata = getattr(auth_user, "user_metadata", {}) or {}
        auth_user_id = str(getattr(auth_user, "id", "") or "").strip() or None

        provider = app_metadata.get("provider", "email")
        display_name = (
            user_metadata.get("full_name")
            or user_metadata.get("name")
            or email.split("@")[0]
        )
        avatar_url = user_metadata.get("avatar_url") or user_metadata.get("picture")

        existing = client.table("users").select("id").eq("email", email).limit(1).execute()

        payload = {
            "email": email,
            "provider": provider,
            "provider_id": auth_user_id,
            "display_name": display_name,
            "avatar_url": avatar_url,
            "last_login": datetime.now(timezone.utc).isoformat(),
            "is_active": True,
        }

        if existing.data:
            public_user_id = existing.data[0]["id"]
            client.table("users").update(payload).eq("id", public_user_id).execute()
            return public_user_id

        if auth_user_id:
            payload["id"] = auth_user_id

        created = client.table("users").insert(payload).execute()
        if created.data:
            return created.data[0].get("id")
    except Exception as sync_error:
        logger.warning(f"Auth-to-users sync failed: {sync_error}")

    return None


def _infer_media_type(filename: str | None, mime_type: str | None, metadata: dict | None) -> str:
    """Infer media type from metadata, MIME type, or filename."""
    meta = metadata or {}
    media_type = str(meta.get("media_type", "")).strip().lower()
    if media_type in {"image", "video"}:
        return media_type

    mime = (mime_type or "").lower()
    if mime.startswith("video/"):
        return "video"
    if mime.startswith("image/"):
        return "image"

    ext = Path(filename or "").suffix.lower()
    if ext in VIDEO_EXTENSIONS:
        return "video"
    return "image"


# ==================== API ENDPOINTS ====================

@app.get("/", tags=["Root"])
async def root():
    """API root endpoint."""
    return {"message": "Deepfake Detection API - Visit /docs for API documentation"}


@app.get("/health", response_model=HealthCheckResponse, tags=["Health"])
async def health_check():
    """
    Check API health status.
    
    Returns:
        HealthCheckResponse: API status information
    """
    return HealthCheckResponse(
        status="healthy" if AppState.predictor else "unhealthy",
        model_loaded=AppState.predictor is not None,
        version=API_VERSION
    )


@app.post("/api/predict", response_model=PredictionResult | PredictionWithHeatmap, tags=["Prediction"])
async def predict(
    request: Request,
    file: UploadFile = File(...),
    return_heatmap: bool = False,
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    authorization: str | None = Header(default=None),
):
    """
    Predict whether an uploaded image is real or deepfake.
    
    Args:
        file: Image file to analyze (JPG, PNG, BMP)
        return_heatmap: Whether to return attention heatmap
    
    Returns:
        PredictionResult: Prediction label, confidence, and probabilities
    
    Raises:
        HTTPException: If file validation fails or prediction errors occur
    """
    start_time = time.time()
    
    try:
        # Validate predictor
        if AppState.predictor is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Check file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in APIConfig.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file format. Allowed: {APIConfig.ALLOWED_EXTENSIONS}"
            )
        
        # Read file
        contents = await file.read()
        
        # Check file size
        if len(contents) > APIConfig.MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Max size: {APIConfig.MAX_UPLOAD_SIZE / (1024*1024):.1f}MB"
            )
        
        # Convert to image
        nparr = np.frombuffer(contents, dtype=np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is None:
            raise HTTPException(status_code=400, detail="Invalid image data")
        
        # Save temporarily
        temp_path = APIConfig.UPLOAD_DIR / f"temp_{int(time.time() * 1000)}.jpg"
        cv2.imwrite(str(temp_path), image)
        
        # Make prediction
        if return_heatmap:
            result = AppState.predictor.predict_with_heatmap(str(temp_path))
        else:
            result = AppState.predictor.predict(str(temp_path), return_probabilities=True)
        
        # Clean up
        temp_path.unlink(missing_ok=True)
        
        if result is None:
            raise HTTPException(status_code=500, detail="Prediction failed")
        
        # Prepare response
        processing_time = (time.time() - start_time) * 1000
        
        response = PredictionResult(
            label=result['label'],
            confidence=result['confidence'],
            probabilities=result.get('probabilities', {}),
            processed_time_ms=processing_time
        )
        
        # Update stats
        update_stats(result, processing_time)
        
        # Add heatmap if requested
        if return_heatmap and 'blended_image' in result:
            response = PredictionWithHeatmap(
                label=result['label'],
                confidence=result['confidence'],
                probabilities=result.get('probabilities', {}),
                processed_time_ms=processing_time,
                heatmap_base64=image_to_base64(result.get('heatmap')),
                blended_base64=image_to_base64(result['blended_image'])
            )
        
        # Resolve authenticated user email (prefer JWT, fall back to header).
        resolved_email = _resolve_user_email_from_auth(authorization) or x_user_email

        # Persist to Supabase if configured; never fail the API response on persistence errors.
        _persist_prediction_to_supabase(
            file=file,
            file_bytes=contents,
            image=image,
            result=result,
            processing_time_ms=processing_time,
            user_email=resolved_email,
        )

        logger.info(f"✓ Prediction: {result['label']} ({result['confidence']:.2%})")
        return response
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Prediction error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Prediction error: {str(e)}")


@app.post("/api/batch-predict", response_model=BatchPredictionResponse, tags=["Prediction"])
async def batch_predict(request: BatchPredictionRequest):
    """
    Make predictions on multiple images.
    
    Args:
        request: BatchPredictionRequest with list of image paths or URLs
    
    Returns:
        BatchPredictionResponse: Batch prediction results and statistics
    """
    start_time = time.time()
    
    if AppState.predictor is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if not request.image_paths:
        raise HTTPException(status_code=400, detail="No image paths provided")
    
    results = []
    real_count = 0
    deepfake_count = 0
    
    for image_path in request.image_paths:
        try:
            result = AppState.predictor.predict(image_path, return_probabilities=True)
            
            if result:
                results.append(PredictionResult(
                    label=result['label'],
                    confidence=result['confidence'],
                    probabilities=result.get('probabilities', {}),
                    processed_time_ms=0
                ))
                
                if result['label'] == 'REAL':
                    real_count += 1
                else:
                    deepfake_count += 1
                
                update_stats(result, 0)
        
        except Exception as e:
            logger.error(f"Error processing {image_path}: {str(e)}")
    
    total_time = (time.time() - start_time) * 1000
    
    return BatchPredictionResponse(
        results=results,
        total_processed=len(results),
        total_real=real_count,
        total_deepfake=deepfake_count,
        total_time_ms=total_time
    )


# ==================== VIDEO DETECTION ENDPOINT ====================

VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv'}
MAX_VIDEO_UPLOAD = 100 * 1024 * 1024  # 100 MB


def _build_frame_timeline(result: dict) -> list[FrameTimelineEntry]:
    """Build a timestamped frame timeline from the video prediction result."""
    frame_scores = result.get("frame_scores", [])
    fps = result.get("fps", 30)
    interval = 5  # FRAME_INTERVAL from video_inference
    entries = []
    for i, score in enumerate(frame_scores):
        time_sec = round((i * interval) / fps, 3)
        entries.append(FrameTimelineEntry(time_sec=time_sec, score=score, frame_index=i))
    return entries


def _run_audio_analysis(video_path: str, visual_score: float) -> tuple[AudioAnalysisResult | None, CombinedScoreResult | None]:
    """Run audio analysis on the video and produce combined score."""
    try:
        from api.audio_analysis import analyze_audio, combine_scores
    except ImportError:
        logger.info("Audio analysis module unavailable (missing librosa / ffmpeg)")
        return None, None

    try:
        audio_result = analyze_audio(video_path)
        combined = combine_scores(visual_score, audio_result)

        audio_model = None
        if audio_result is not None:
            audio_model = AudioAnalysisResult(
                audio_score=audio_result["audio_score"],
                audio_label=audio_result["audio_label"],
                audio_available=True,
            )

        combined_model = CombinedScoreResult(
            combined_score=combined["combined_score"],
            combined_label=combined["combined_label"],
            visual_score=combined["visual_score"],
            audio_score=combined.get("audio_score"),
            audio_label=combined.get("audio_label"),
            audio_available=combined["audio_available"],
        )
        return audio_model, combined_model
    except Exception as e:
        logger.warning(f"Audio analysis failed (non-fatal): {e}")
        return None, None


@app.post("/api/predict-video", response_model=VideoPredictionResult, tags=["Prediction"])
async def predict_video(
    file: UploadFile = File(...),
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    authorization: str | None = Header(default=None),
):
    """
    Predict whether an uploaded video is real or deepfake.

    The video is sampled at fixed frame intervals, each frame is run through
    the EfficientNet model, and per-frame scores are aggregated into a single
    verdict.

    Limits:
        - Max file size: 100 MB
        - Max duration : 60 seconds
        - Max frames   : 50
    """
    if AppState.video_predictor is None:
        raise HTTPException(status_code=503, detail="Video model not loaded")

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format '{ext}'. Allowed: {sorted(VIDEO_EXTENSIONS)}"
        )

    contents = await file.read()

    if len(contents) > MAX_VIDEO_UPLOAD:
        raise HTTPException(
            status_code=413,
            detail=f"Video too large ({len(contents)/(1024*1024):.1f} MB). Max: 100 MB"
        )

    # Write to a temp file (OpenCV needs a file path)
    temp_path = APIConfig.UPLOAD_DIR / f"temp_video_{uuid.uuid4().hex}{ext}"
    audio_model = None
    combined_model = None
    try:
        temp_path.write_bytes(contents)
        # Run prediction in a thread so the event loop stays responsive
        result = await asyncio.to_thread(
            AppState.video_predictor.predict_video, str(temp_path)
        )
        # Run audio analysis while the temp file still exists.
        # Pass the deepfake probability (trimmed_mean), NOT the class confidence.
        deepfake_prob = result.get("aggregation_detail", {}).get("trimmed_mean")
        if deepfake_prob is None:
            deepfake_prob = result["confidence"] if result.get("prediction") == "DEEPFAKE" else 1.0 - result["confidence"]
        audio_model, combined_model = _run_audio_analysis(str(temp_path), deepfake_prob)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except MemoryError:
        logger.error("Out of memory during video prediction")
        raise HTTPException(status_code=413, detail="Video is too large to process (out of memory). Try a shorter or lower-resolution video.")
    except Exception as e:
        logger.error(f"Video prediction error: {e}", exc_info=True)
        msg = str(e)
        if "codec" in msg.lower() or "decode" in msg.lower() or "moov" in msg.lower():
            raise HTTPException(status_code=400, detail="Unsupported or corrupted video file. Please try a different video format (MP4 with H.264 works best).")
        if "cuda" in msg.lower() or "out of memory" in msg.lower():
            raise HTTPException(status_code=413, detail="Video is too large to process. Try a shorter or lower-resolution video.")
        raise HTTPException(status_code=500, detail=f"Video analysis failed: {msg}")
    finally:
        temp_path.unlink(missing_ok=True)

    AppState.video_predictions += 1

    # Resolve authenticated user email (prefer JWT, fall back to header).
    resolved_email = _resolve_user_email_from_auth(authorization) or x_user_email

    # Persist to Supabase (fire-and-forget, fail-safe)
    try:
        _persist_video_prediction_to_supabase(
            file=file,
            file_bytes=contents,
            result=result,
            user_email=resolved_email,
        )
    except Exception as persist_err:
        logger.warning(f"Video Supabase persistence failed: {persist_err}")

    logger.info(
        f"✓ Video prediction: {result['prediction']} "
        f"({result['confidence']:.2%}, {result['frames_analyzed']} frames)"
    )

    try:
        return VideoPredictionResult(
            prediction=result["prediction"],
            confidence=result["confidence"],
            frames_analyzed=result["frames_analyzed"],
            deepfake_ratio=result["deepfake_ratio"],
            frame_scores=result.get("frame_scores", []),
            frame_timeline=_build_frame_timeline(result),
            duration_sec=result["duration_sec"],
            processed_time_ms=result["processed_time_ms"],
            faces_detected=result.get("faces_detected", result["frames_analyzed"]),
            frames_without_face=result.get("frames_without_face", 0),
            aggregation_detail=AggregationDetail(**result["aggregation_detail"]) if result.get("aggregation_detail") else None,
            audio=audio_model,
            combined=combined_model,
        )
    except Exception as e:
        logger.error(f"Video response serialization error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Response error: {str(e)}")


# ==================== URL VIDEO ANALYSIS ENDPOINT ====================

@app.post("/api/analyze-url", response_model=UrlAnalyzeResponse, tags=["Prediction"])
async def analyze_url(
    body: UrlAnalyzeRequest,
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    authorization: str | None = Header(default=None),
):
    """
    Download a video from a URL and run deepfake detection.

    Supports YouTube, TikTok, Instagram, Twitter/X, and direct video links.
    Uses yt-dlp for robust downloading and the existing video pipeline for analysis.

    Limits:
        - Max video duration: 120 seconds
        - Max download size : 150 MB
    """
    if AppState.video_predictor is None:
        raise HTTPException(status_code=503, detail="Video model not loaded")

    from api.url_scanner import download_video, cleanup_download, validate_url

    # Validate the URL first (raises ValueError for bad URLs)
    try:
        clean_url = validate_url(body.url)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    # Download
    downloaded_path: str | None = None
    try:
        downloaded_path = await asyncio.to_thread(download_video, clean_url)
    except RuntimeError as re_:
        raise HTTPException(status_code=400, detail=str(re_))

    audio_model = None
    combined_model = None
    try:
        result = await asyncio.to_thread(
            AppState.video_predictor.predict_video, downloaded_path
        )
        deepfake_prob_url = result.get("aggregation_detail", {}).get("trimmed_mean")
        if deepfake_prob_url is None:
            deepfake_prob_url = result["confidence"] if result.get("prediction") == "DEEPFAKE" else 1.0 - result["confidence"]
        audio_model, combined_model = _run_audio_analysis(downloaded_path, deepfake_prob_url)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except MemoryError:
        logger.error("Out of memory during URL video prediction")
        raise HTTPException(status_code=413, detail="Video is too large to process (out of memory). Try a shorter or lower-resolution video.")
    except Exception as e:
        logger.error(f"URL video prediction error: {e}", exc_info=True)
        msg = str(e)
        if "codec" in msg.lower() or "decode" in msg.lower() or "moov" in msg.lower():
            raise HTTPException(status_code=400, detail="Unsupported or corrupted video file. The download may be incomplete or in an unsupported format.")
        if "cuda" in msg.lower() or "out of memory" in msg.lower():
            raise HTTPException(status_code=413, detail="Video is too large to process. Try a shorter video.")
        raise HTTPException(status_code=500, detail=f"Video analysis failed: {msg}")
    finally:
        if downloaded_path:
            cleanup_download(downloaded_path)

    AppState.video_predictions += 1

    resolved_email = _resolve_user_email_from_auth(authorization) or x_user_email

    logger.info(
        f"✓ URL video prediction: {result['prediction']} "
        f"({result['confidence']:.2%}, {result['frames_analyzed']} frames) from {clean_url[:60]}"
    )

    try:
        return UrlAnalyzeResponse(
            prediction=result["prediction"],
            confidence=result["confidence"],
            frames_analyzed=result["frames_analyzed"],
            deepfake_ratio=result["deepfake_ratio"],
            frame_scores=result.get("frame_scores", []),
            frame_timeline=_build_frame_timeline(result),
            duration_sec=result["duration_sec"],
            processed_time_ms=result["processed_time_ms"],
            faces_detected=result.get("faces_detected", result["frames_analyzed"]),
            frames_without_face=result.get("frames_without_face", 0),
            aggregation_detail=AggregationDetail(**result["aggregation_detail"]) if result.get("aggregation_detail") else None,
            audio=audio_model,
            combined=combined_model,
            source_url=clean_url,
        )
    except Exception as e:
        logger.error(f"URL response serialization error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Response error: {str(e)}")


@app.get("/api/stats", tags=["Statistics"])
async def get_stats():
    """
    Get API statistics.
    
    Returns:
        dict: Statistics about predictions made
    """
    uptime = int(time.time() - AppState.start_time)
    avg_time = (AppState.total_processing_time / AppState.total_predictions 
                if AppState.total_predictions > 0 else 0)
    
    return {
        "total_predictions": AppState.total_predictions,
        "video_predictions": AppState.video_predictions,
        "real_count": AppState.real_count,
        "deepfake_count": AppState.deepfake_count,
        "real_percentage": (AppState.real_count / AppState.total_predictions * 100
                           if AppState.total_predictions > 0 else 0),
        "deepfake_percentage": (AppState.deepfake_count / AppState.total_predictions * 100
                               if AppState.total_predictions > 0 else 0),
        "avg_processing_time_ms": avg_time,
        "uptime_seconds": uptime
    }


@app.get("/api/history", tags=["Statistics"])
async def get_user_history(
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    authorization: str | None = Header(default=None),
    limit: int = 50,
):
    """Return prediction history scoped to the authenticated user.

    Prefers JWT-based authentication (Authorization: Bearer <token>).
    Falls back to the X-User-Email header for backward compatibility
    but this will be removed in a future version.
    """
    email = _resolve_user_email_from_auth(authorization)
    if not email:
        # Legacy fallback – accept X-User-Email header
        email = (x_user_email or "").strip().lower()
    if not email:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return {"source": "disabled", "entries": []}

    safe_limit = max(1, min(limit, 200))

    try:
        client = AppState.supabase_client

        user_resp = client.table("users").select("id").eq("email", email).limit(1).execute()
        if not user_resp.data:
            return {"source": "supabase", "entries": []}

        user_id = user_resp.data[0]["id"]

        pred_resp = (
            client.table("predictions")
            .select("id,created_at,result,confidence,processing_time_ms,metadata,image_id")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(safe_limit)
            .execute()
        )

        predictions = pred_resp.data or []
        image_ids = [row.get("image_id") for row in predictions if row.get("image_id")]

        image_map: dict[str, dict] = {}
        if image_ids:
            images_resp = (
                client.table("images")
                .select("id,filename,mime_type")
                .in_("id", image_ids)
                .execute()
            )
            for image_row in images_resp.data or []:
                image_map[str(image_row.get("id"))] = image_row

        entries = []
        for row in predictions:
            metadata = row.get("metadata") or {}
            image_row = image_map.get(str(row.get("image_id")), {})

            filename = metadata.get("filename") or image_row.get("filename") or "upload"
            mime_type = image_row.get("mime_type")
            media_type = _infer_media_type(filename, mime_type, metadata)

            entries.append(
                {
                    "id": str(row.get("id")),
                    "createdAt": row.get("created_at") or datetime.now(timezone.utc).isoformat(),
                    "mediaType": media_type,
                    "fileName": filename,
                    "label": row.get("result") or "UNKNOWN",
                    "confidence": float(row.get("confidence") or 0.0),
                    "processedTimeMs": float(row.get("processing_time_ms") or 0.0),
                    "framesAnalyzed": int(metadata.get("frames_analyzed") or 0) or None,
                    "deepfakeRatio": float(metadata.get("deepfake_ratio") or 0.0) or None,
                    "durationSec": float(metadata.get("duration_sec") or 0.0) or None,
                    "frameScores": metadata.get("frame_scores") if isinstance(metadata.get("frame_scores"), list) else None,
                }
            )

        return {"source": "supabase", "entries": entries}
    except Exception as e:
        logger.warning(f"History fetch failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch user history")


@app.delete("/api/history", tags=["Statistics"])
async def delete_user_history(
    authorization: str | None = Header(default=None),
):
    """Delete all prediction history for the authenticated user."""
    email = _resolve_user_email_from_auth(authorization)
    if not email:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return {"deleted": 0}

    try:
        client = AppState.supabase_client

        user_resp = client.table("users").select("id").eq("email", email).limit(1).execute()
        if not user_resp.data:
            return {"deleted": 0}

        user_id = user_resp.data[0]["id"]

        # Delete predictions first (foreign key on image_id)
        pred_resp = client.table("predictions").delete().eq("user_id", user_id).execute()
        deleted_predictions = len(pred_resp.data) if pred_resp.data else 0

        # Delete images
        img_resp = client.table("images").delete().eq("user_id", user_id).execute()
        deleted_images = len(img_resp.data) if img_resp.data else 0

        logger.info(f"Cleared history for {email}: {deleted_predictions} predictions, {deleted_images} images")
        return {"deleted": deleted_predictions}
    except Exception as e:
        logger.warning(f"History deletion failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to clear history")


@app.delete("/api/history/{prediction_id}", tags=["Statistics"])
async def delete_single_history_item(
    prediction_id: str,
    authorization: str | None = Header(default=None),
):
    """Delete a single prediction (and its linked image) for the authenticated user."""
    email = _resolve_user_email_from_auth(authorization)
    if not email:
        raise HTTPException(status_code=401, detail="Authentication required")

    if not AppState.supabase_enabled or AppState.supabase_client is None:
        return {"deleted": 0}

    try:
        client = AppState.supabase_client

        user_resp = client.table("users").select("id").eq("email", email).limit(1).execute()
        if not user_resp.data:
            raise HTTPException(status_code=404, detail="Prediction not found")

        user_id = user_resp.data[0]["id"]

        # Fetch the prediction to get image_id and confirm ownership
        pred_resp = (
            client.table("predictions")
            .select("id,image_id")
            .eq("id", prediction_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        if not pred_resp.data:
            raise HTTPException(status_code=404, detail="Prediction not found")

        image_id = pred_resp.data[0].get("image_id")

        # Delete prediction first (foreign key)
        client.table("predictions").delete().eq("id", prediction_id).eq("user_id", user_id).execute()

        # Delete associated image if no other predictions reference it
        if image_id:
            other = (
                client.table("predictions")
                .select("id")
                .eq("image_id", image_id)
                .limit(1)
                .execute()
            )
            if not other.data:
                client.table("images").delete().eq("id", image_id).eq("user_id", user_id).execute()

        logger.info(f"Deleted prediction {prediction_id} for {email}")
        return {"deleted": 1}
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Single history deletion failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete history item")


@app.get("/api/info", tags=["Information"])
async def get_info():
    """Get API and model information."""
    return {
        "api_name": "Deepfake Detection API",
        "version": API_VERSION,
        "model": "EfficientNet-B0",
        "classes": ["REAL", "DEEPFAKE"],
        "capabilities": ["image", "video"],
        "max_image_upload_mb": APIConfig.MAX_UPLOAD_SIZE / (1024 * 1024),
        "max_video_upload_mb": 100,
        "max_video_duration_sec": 60,
        "device": APIConfig.DEVICE,
        "allowed_image_formats": list(APIConfig.ALLOWED_EXTENSIONS),
        "allowed_video_formats": [".mp4", ".avi", ".mov", ".mkv", ".webm"],
    }


@app.get("/api/persistence-status", tags=["Information"])
async def get_persistence_status():
    """Expose Supabase persistence readiness without leaking secrets."""
    return {
        "supabase_package_available": create_client is not None,
        "supabase_url_set": bool(os.getenv("SUPABASE_URL", "").strip()),
        "supabase_service_role_key_set": bool(os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()),
        "supabase_enabled": AppState.supabase_enabled,
    }


# ==================== AUTHENTICATION ENDPOINTS ====================

@app.get("/auth/session", tags=["Authentication"])
async def get_auth_session(authorization: str | None = Header(default=None)):
    """Validate a Supabase access token and return user info."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty token")

    if not AppState.supabase_enabled or AppState.supabase_client is None:
        raise HTTPException(status_code=503, detail="Auth service unavailable")

    try:
        user_response = AppState.supabase_client.auth.get_user(token)
        auth_user = user_response.user
        if not auth_user:
            raise HTTPException(status_code=401, detail="Invalid token")

        _sync_auth_user_to_users_table(auth_user)

        meta = getattr(auth_user, "user_metadata", {}) or {}
        return {
            "user": {
                "id": str(auth_user.id),
                "email": auth_user.email,
                "name": meta.get("full_name") or meta.get("name") or (auth_user.email or "").split("@")[0],
                "avatar": meta.get("avatar_url") or meta.get("picture"),
                "provider": (getattr(auth_user, "app_metadata", {}) or {}).get("provider", "email"),
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Token verification failed: {e}")
        raise HTTPException(status_code=401, detail="Token verification failed")


# ==================== ERROR HANDLERS ====================

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions (but NOT HTTPExceptions — FastAPI handles those)."""
    from starlette.exceptions import HTTPException as StarletteHTTPException
    if isinstance(exc, StarletteHTTPException):
        # Let FastAPI / Starlette handle HTTP exceptions with their correct status codes.
        raise exc
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "detail": str(exc) if APIConfig.DEBUG else "An error occurred",
            "status_code": 500
        }
    )


# ==================== RUN SERVER ====================

if __name__ == "__main__":
    logger.info(f"\n{'='*70}")
    logger.info("DEEPFAKE DETECTION API")
    logger.info(f"{'='*70}")
    logger.info(f"Version: {API_VERSION}")
    logger.info(f"Host: {APIConfig.HOST}")
    logger.info(f"Port: {APIConfig.PORT}")
    logger.info(f"Device: {APIConfig.DEVICE}")
    logger.info(f"Debug: {APIConfig.DEBUG}")
    logger.info(f"{'='*70}\n")
    
    uvicorn.run(
        "api.main:app",
        host=APIConfig.HOST,
        port=APIConfig.PORT,
        reload=APIConfig.DEBUG,
        log_level="info"
    )
