"""
FastAPI Configuration and Schemas for Deepfake Detection API
Defines request/response models and API configuration.
"""

import os
from pydantic import BaseModel, Field, ConfigDict
from pathlib import Path


# ==================== API CONFIGURATION ====================

class APIConfig:
    """API configuration settings."""
    
    HOST = os.getenv("API_HOST", "0.0.0.0")
    PORT = int(os.getenv("API_PORT", 8000))
    DEBUG = os.getenv("DEBUG_MODE", "True").lower() == "true"
    
    # Upload settings
    UPLOAD_DIR = Path("uploads")
    MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10 MB in bytes
    ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif'}
    
    # Model settings
    MODEL_PATH = os.getenv("MODEL_PATH", "models/deepfake_detector_best.pth")
    DEVICE = "cuda" if os.getenv("USE_CUDA", "False").lower() == "true" else "cpu"
    
    # Create upload directory
    UPLOAD_DIR.mkdir(exist_ok=True)


# ==================== REQUEST MODELS (Pydantic) ====================

class PredictionRequest(BaseModel):
    """Request model for prediction endpoint."""
    
    image_data: str = Field(
        ...,
        description="Base64 encoded image or file path",
        example="base64_encoded_image_string"
    )
    return_heatmap: bool = Field(
        default=False,
        description="Whether to return attention heatmap"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "image_data": "base64_string_here",
                "return_heatmap": False
            }
        }


class BatchPredictionRequest(BaseModel):
    """Request model for batch prediction."""
    
    image_paths: list[str] = Field(
        ...,
        description="List of image file paths or URLs"
    )
    return_heatmaps: bool = Field(default=False)
    
    class Config:
        json_schema_extra = {
            "example": {
                "image_paths": ["/path/to/image1.jpg", "/path/to/image2.jpg"],
                "return_heatmaps": False
            }
        }


class HealthCheckResponse(BaseModel):
    """Response model for health check endpoint."""

    model_config = ConfigDict(
        protected_namespaces=(),
        json_schema_extra={
            "example": {
                "status": "healthy",
                "model_loaded": True,
                "version": "1.0.0"
            }
        },
    )
    
    status: str = Field(description="API status")
    model_loaded: bool = Field(description="Whether model is loaded")
    version: str = Field(description="API version")
    
# ==================== RESPONSE MODELS ====================

class PredictionResult(BaseModel):
    """Single prediction result."""
    
    label: str = Field(
        description="Predicted class: 'REAL' or 'DEEPFAKE'",
        example="DEEPFAKE"
    )
    confidence: float = Field(
        description="Confidence score [0-1]",
        example=0.87
    )
    probabilities: dict = Field(
        description="Probability for each class",
        example={"REAL": 0.13, "DEEPFAKE": 0.87}
    )
    processed_time_ms: float = Field(
        description="Processing time in milliseconds",
        example=245.5
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "label": "DEEPFAKE",
                "confidence": 0.87,
                "probabilities": {"REAL": 0.13, "DEEPFAKE": 0.87},
                "processed_time_ms": 245.5
            }
        }


class PredictionWithHeatmap(PredictionResult):
    """Prediction result with heatmap."""
    
    heatmap_base64: str = Field(
        description="Base64 encoded heatmap image",
        example="iVBORw0KGgoAAAANSUhEUgAA..."
    )
    blended_base64: str = Field(
        description="Base64 encoded blended image (original + heatmap)",
        example="iVBORw0KGgoAAAANSUhEUgAA..."
    )


class BatchPredictionResponse(BaseModel):
    """Response model for batch predictions."""
    
    results: list[PredictionResult] = Field(
        description="List of individual prediction results"
    )
    total_processed: int = Field(
        description="Total images processed"
    )
    total_real: int = Field(
        description="Count of images predicted as REAL"
    )
    total_deepfake: int = Field(
        description="Count of images predicted as DEEPFAKE"
    )
    total_time_ms: float = Field(
        description="Total processing time in milliseconds"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "results": [
                    {
                        "label": "REAL",
                        "confidence": 0.95,
                        "probabilities": {"REAL": 0.95, "DEEPFAKE": 0.05},
                        "processed_time_ms": 200
                    }
                ],
                "total_processed": 1,
                "total_real": 1,
                "total_deepfake": 0,
                "total_time_ms": 200
            }
        }


class AggregationDetail(BaseModel):
    """Breakdown of aggregation methods used for the final verdict."""
    trimmed_mean: float = Field(description="Trimmed mean (10% each tail)", default=0.0)
    simple_mean: float = Field(description="Simple arithmetic mean", default=0.0)
    median: float = Field(description="Median score", default=0.0)
    majority_vote: str = Field(description="Majority-vote label", default="REAL")


class FrameTimelineEntry(BaseModel):
    """Single point in the frame-level timeline."""
    time_sec: float = Field(description="Timestamp in seconds")
    score: float = Field(description="Deepfake probability [0-1]")
    frame_index: int = Field(description="Frame number in sampled sequence")


class AudioAnalysisResult(BaseModel):
    """Audio deepfake analysis sub-result."""
    audio_score: float = Field(description="Audio deepfake probability [0-1]")
    audio_label: str = Field(description="'REAL' or 'DEEPFAKE' from audio analysis")
    audio_available: bool = Field(description="Whether audio analysis was performed", default=True)


class CombinedScoreResult(BaseModel):
    """Fused visual + audio deepfake score."""
    combined_score: float = Field(description="Weighted combined deepfake probability")
    combined_label: str = Field(description="'REAL' or 'DEEPFAKE' from combined analysis")
    visual_score: float = Field(description="Visual-only deepfake probability")
    audio_score: float | None = Field(description="Audio deepfake probability (null if unavailable)", default=None)
    audio_label: str | None = Field(description="Audio label (null if unavailable)", default=None)
    audio_available: bool = Field(description="Whether audio analysis was performed", default=False)


class UrlAnalyzeRequest(BaseModel):
    """Request model for URL-based video analysis."""
    url: str = Field(description="URL of the video to analyse (YouTube, social media, direct link)")


class UrlAnalyzeResponse(BaseModel):
    """Response for URL-based video analysis — extends video result with source info."""
    prediction: str
    confidence: float
    frames_analyzed: int
    deepfake_ratio: float
    frame_scores: list[float] = Field(default_factory=list)
    frame_timeline: list[FrameTimelineEntry] = Field(default_factory=list)
    duration_sec: float
    processed_time_ms: float
    faces_detected: int = 0
    frames_without_face: int = 0
    aggregation_detail: AggregationDetail | None = None
    audio: AudioAnalysisResult | None = None
    combined: CombinedScoreResult | None = None
    source_url: str = Field(description="Original URL that was analysed")


class VideoPredictionResult(BaseModel):
    """Video deepfake detection result."""

    prediction: str = Field(description="'REAL' or 'DEEPFAKE'", example="DEEPFAKE")
    confidence: float = Field(description="Aggregated confidence [0-1]", example=0.87)
    frames_analyzed: int = Field(description="Number of face crops analysed", example=42)
    deepfake_ratio: float = Field(description="Fraction of frames classified as deepfake", example=0.71)
    frame_scores: list[float] = Field(description="Per-frame deepfake probability", default_factory=list)
    frame_timeline: list[FrameTimelineEntry] = Field(description="Frame scores with timestamps", default_factory=list)
    duration_sec: float = Field(description="Video duration in seconds", example=12.5)
    processed_time_ms: float = Field(description="Processing time in ms", example=3200.0)
    faces_detected: int = Field(description="Number of frames where a face was found", default=0)
    frames_without_face: int = Field(description="Frames skipped (no face detected)", default=0)
    aggregation_detail: AggregationDetail | None = Field(description="Aggregation method breakdown", default=None)
    audio: AudioAnalysisResult | None = Field(description="Audio analysis result (if available)", default=None)
    combined: CombinedScoreResult | None = Field(description="Combined visual+audio score", default=None)

    class Config:
        json_schema_extra = {
            "example": {
                "prediction": "DEEPFAKE",
                "confidence": 0.87,
                "frames_analyzed": 42,
                "deepfake_ratio": 0.71,
                "frame_scores": [0.82, 0.77, 0.91],
                "duration_sec": 12.5,
                "processed_time_ms": 3200.0,
                "faces_detected": 42,
                "frames_without_face": 8,
                "aggregation_detail": {
                    "trimmed_mean": 0.83,
                    "simple_mean": 0.84,
                    "median": 0.82,
                    "majority_vote": "DEEPFAKE",
                },
            }
        }


class ErrorResponse(BaseModel):
    """Error response model."""
    
    error: str = Field(description="Error message")
    detail: str = Field(description="Detailed error information")
    status_code: int = Field(description="HTTP status code")
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "Invalid file format",
                "detail": "Only JPG, PNG, BMP files are supported",
                "status_code": 400
            }
        }


# ==================== STATISTICS MODELS ====================

class ModelStats(BaseModel):
    """Model statistics."""

    model_config = ConfigDict(
        protected_namespaces=(),
        json_schema_extra={
            "example": {
                "model_name": "EfficientNet-B0",
                "total_parameters": 4150499,
                "model_size_mb": 16.75,
                "num_classes": 2,
                "input_size": 224
            }
        },
    )
    
    model_name: str = Field(example="EfficientNet-B0")
    total_parameters: int = Field(example=4150499)
    model_size_mb: float = Field(example=16.75)
    num_classes: int = Field(example=2)
    input_size: int = Field(example=224)
    
class APIStats(BaseModel):
    """API statistics."""
    
    total_predictions: int = Field(description="Total predictions made")
    real_count: int = Field(description="Total images predicted as REAL")
    deepfake_count: int = Field(description="Total images predicted as DEEPFAKE")
    avg_processing_time_ms: float = Field(description="Average processing time")
    uptime_seconds: int = Field(description="API uptime in seconds")


if __name__ == "__main__":
    print("✓ API schemas defined successfully!")
