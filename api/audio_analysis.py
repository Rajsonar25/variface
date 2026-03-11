"""
Audio deepfake analysis module.

Extracts audio from video files, computes spectral features (MFCCs, spectral
centroid, spectral rolloff, zero-crossing rate, chroma), and produces an
audio deepfake score based on statistical anomaly detection in the feature
distributions.

This is a heuristic / feature-based classifier that flags audio with
unnatural spectral characteristics commonly found in synthesized speech.
"""

import logging
import shutil
import subprocess
import tempfile
import os
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Feature extraction helpers (uses librosa)
# ---------------------------------------------------------------------------

_librosa = None


def _get_librosa():
    """Lazy-import librosa to avoid startup cost."""
    global _librosa
    if _librosa is None:
        import librosa  # type: ignore
        _librosa = librosa
    return _librosa


def extract_audio_from_video(video_path: str, output_path: str | None = None) -> str | None:
    """Extract audio track from *video_path* to a WAV file using ffmpeg.

    Returns the path to the WAV file on success, or ``None`` if there is no
    audio stream.
    """
    # Locate ffmpeg binary
    ffmpeg_exe = shutil.which("ffmpeg")
    if ffmpeg_exe is None:
        try:
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    if ffmpeg_exe is None:
        logger.error("ffmpeg not found – audio analysis unavailable")
        return None

    if output_path is None:
        fd, output_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)

    try:
        result = subprocess.run(
            [
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-vn",              # drop video
                "-acodec", "pcm_s16le",
                "-ar", "16000",     # 16 kHz mono
                "-ac", "1",
                output_path,
            ],
            capture_output=True,
            timeout=60,
        )
        if result.returncode != 0:
            logger.warning("ffmpeg audio extraction failed: %s", result.stderr.decode(errors="replace")[:500])
            Path(output_path).unlink(missing_ok=True)
            return None
        # Check the output actually contains data
        if Path(output_path).stat().st_size < 1000:
            logger.info("Audio track too short or empty")
            Path(output_path).unlink(missing_ok=True)
            return None
        return output_path
    except FileNotFoundError:
        logger.error("ffmpeg not found – audio analysis unavailable")
        return None
    except subprocess.TimeoutExpired:
        logger.warning("ffmpeg timed out extracting audio")
        Path(output_path).unlink(missing_ok=True)
        return None


def compute_audio_features(audio_path: str) -> dict | None:
    """Compute spectral features from a WAV file.

    Returns a dict of summary statistics across all features, or ``None`` on
    failure.
    """
    try:
        librosa = _get_librosa()
        y, sr = librosa.load(audio_path, sr=16000, mono=True, duration=60)

        if len(y) < sr:
            logger.info("Audio clip shorter than 1 s – skipping")
            return None

        # Core features
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
        spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
        zcr = librosa.feature.zero_crossing_rate(y)[0]
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)
        spectral_bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr)[0]
        rms = librosa.feature.rms(y=y)[0]

        features: dict = {
            # MFCC statistics (20 coefficients × mean/std)
            "mfcc_mean": mfccs.mean(axis=1).tolist(),
            "mfcc_std": mfccs.std(axis=1).tolist(),
            # Spectral features
            "spectral_centroid_mean": float(np.mean(spectral_centroid)),
            "spectral_centroid_std": float(np.std(spectral_centroid)),
            "spectral_rolloff_mean": float(np.mean(spectral_rolloff)),
            "spectral_rolloff_std": float(np.std(spectral_rolloff)),
            "spectral_bandwidth_mean": float(np.mean(spectral_bandwidth)),
            "spectral_bandwidth_std": float(np.std(spectral_bandwidth)),
            # Temporal features
            "zcr_mean": float(np.mean(zcr)),
            "zcr_std": float(np.std(zcr)),
            "rms_mean": float(np.mean(rms)),
            "rms_std": float(np.std(rms)),
            # Chroma
            "chroma_mean": float(np.mean(chroma)),
            "chroma_std": float(np.std(chroma)),
        }
        return features
    except Exception as e:
        logger.error("Audio feature extraction failed: %s", e)
        return None


# ---------------------------------------------------------------------------
# Heuristic scoring
# ---------------------------------------------------------------------------

# Thresholds derived from analysis of natural vs. synthesized speech.
# A production system would replace this with a trained classifier.

_ANOMALY_RULES: list[tuple[str, float, float, float]] = [
    # (feature_key, natural_low, natural_high, weight)
    ("spectral_centroid_std",  200,   1800, 0.15),
    ("spectral_rolloff_std",   400,   3500, 0.10),
    ("zcr_mean",               0.02,  0.15, 0.15),
    ("zcr_std",                0.01,  0.08, 0.10),
    ("rms_std",                0.005, 0.12, 0.10),
    ("spectral_bandwidth_std", 100,   1500, 0.10),
    ("chroma_std",             0.05,  0.35, 0.10),
]

_MFCC_VARIANCE_WEIGHT = 0.20  # remaining weight budget


def score_audio(features: dict) -> float:
    """Return a deepfake probability [0-1] based on spectral anomalies.

    Higher = more likely deepfake.
    """
    anomaly_score = 0.0

    # Rule-based feature checks
    for key, lo, hi, weight in _ANOMALY_RULES:
        val = features.get(key)
        if val is None:
            continue
        if val < lo or val > hi:
            # Distance-based anomaly (clamped sigmoid-like)
            if val < lo:
                dist = (lo - val) / max(lo, 1e-6)
            else:
                dist = (val - hi) / max(hi, 1e-6)
            contribution = min(1.0, dist) * weight
            anomaly_score += contribution

    # MFCC variance check: very low variance across coefficients suggests
    # synthesized/flat audio.
    mfcc_std = features.get("mfcc_std")
    if mfcc_std is not None:
        avg_mfcc_var = float(np.mean(mfcc_std))
        if avg_mfcc_var < 3.0:
            anomaly_score += _MFCC_VARIANCE_WEIGHT * min(1.0, (3.0 - avg_mfcc_var) / 3.0)
        elif avg_mfcc_var > 25.0:
            anomaly_score += _MFCC_VARIANCE_WEIGHT * min(1.0, (avg_mfcc_var - 25.0) / 25.0)

    # Clamp to [0, 1]
    return round(min(1.0, max(0.0, anomaly_score)), 4)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_audio(video_path: str) -> dict | None:
    """Full pipeline: extract audio → compute features → score.

    Returns a dict with ``audio_score``, ``audio_label``, and ``features``
    or ``None`` when audio cannot be analysed (no audio track / no ffmpeg).
    """
    audio_path = extract_audio_from_video(video_path)
    if audio_path is None:
        return None

    try:
        features = compute_audio_features(audio_path)
        if features is None:
            return None

        audio_score = score_audio(features)
        audio_label = "DEEPFAKE" if audio_score >= 0.5 else "REAL"

        return {
            "audio_score": audio_score,
            "audio_label": audio_label,
            "features": features,
        }
    finally:
        Path(audio_path).unlink(missing_ok=True)


def combine_scores(visual_score: float, audio_result: dict | None, visual_weight: float = 0.7) -> dict:
    """Combine visual and audio deepfake scores into a fused verdict.

    Parameters
    ----------
    visual_score : float
        Deepfake probability from the visual pipeline [0-1].
    audio_result : dict | None
        Return value of :func:`analyze_audio` (may be None).
    visual_weight : float
        Weight given to the visual score (audio gets 1 - visual_weight).

    Returns
    -------
    dict with ``combined_score``, ``combined_label``, ``visual_score``,
    ``audio_score``, ``audio_label``, ``audio_available``.
    """
    if audio_result is None:
        return {
            "combined_score": visual_score,
            "combined_label": "DEEPFAKE" if visual_score >= 0.5 else "REAL",
            "visual_score": visual_score,
            "audio_score": None,
            "audio_label": None,
            "audio_available": False,
        }

    audio_score = audio_result["audio_score"]
    audio_weight = 1.0 - visual_weight
    combined = visual_score * visual_weight + audio_score * audio_weight
    combined_label = "DEEPFAKE" if combined >= 0.5 else "REAL"

    return {
        "combined_score": round(combined, 4),
        "combined_label": combined_label,
        "visual_score": visual_score,
        "audio_score": audio_score,
        "audio_label": audio_result["audio_label"],
        "audio_available": True,
    }
