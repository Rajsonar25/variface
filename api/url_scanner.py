"""
URL video scanner module.

Downloads videos from social-media / generic URLs using yt-dlp, saves to a
temp file, and hands off to the existing video prediction pipeline.
"""

import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Max video duration (seconds) we'll accept from a URL
MAX_URL_VIDEO_DURATION = 120
# Max file size we'll keep after download (bytes)
MAX_DOWNLOAD_SIZE = 150 * 1024 * 1024  # 150 MB

# Allowed URL schemes
_ALLOWED_SCHEMES = {"http", "https"}

# Regex to block private/internal IPs (SSRF protection)
_PRIVATE_HOST_RE = re.compile(
    r"^("
    r"localhost|"
    r"127\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"0\.0\.0\.0|"
    r"\[::1?\]|"
    r"169\.254\.\d{1,3}\.\d{1,3}"
    r")$",
    re.IGNORECASE,
)


def validate_url(url: str) -> str:
    """Validate & sanitize the URL. Returns the cleaned URL or raises ValueError."""
    url = url.strip()
    if len(url) > 2048:
        raise ValueError("URL is too long")

    parsed = urlparse(url)

    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'. Only http/https allowed.")

    host = parsed.hostname or ""
    if not host:
        raise ValueError("URL has no hostname")

    if _PRIVATE_HOST_RE.match(host):
        raise ValueError("URLs pointing to internal/private addresses are not allowed")

    return url


def download_video(url: str) -> str:
    """Download a video from *url* to a temp file using yt-dlp.

    Returns the path to the downloaded file.
    Raises RuntimeError on failure.
    """
    try:
        import yt_dlp  # type: ignore
    except ImportError as exc:
        raise RuntimeError("yt-dlp is not installed. Install with: pip install yt-dlp") from exc

    url = validate_url(url)

    tmpdir = tempfile.mkdtemp(prefix="variface_url_")
    output_template = os.path.join(tmpdir, "video.%(ext)s")

    # Resolve ffmpeg location – prefer system install, fall back to imageio bundle
    ffmpeg_path = _get_ffmpeg_path()

    ydl_opts: dict = {
        # Prefer single-stream formats that don't require merging;
        # fall back to merge if ffmpeg is available.
        "format": "best[ext=mp4]/best",
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "max_filesize": MAX_DOWNLOAD_SIZE,
        "socket_timeout": 30,
        # Limit duration at extraction stage
        "match_filter": _duration_filter,
    }

    if ffmpeg_path:
        # ffmpeg available → we can merge separate video+audio streams
        ydl_opts["format"] = (
            "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
            "bestvideo+bestaudio/"
            "best[ext=mp4]/best"
        )
        ydl_opts["ffmpeg_location"] = ffmpeg_path
        ydl_opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        if info is None:
            raise RuntimeError("yt-dlp returned no info for this URL")

        # Check if video was rejected by duration filter before looking for file
        duration = info.get("duration")
        if duration is not None and duration > MAX_URL_VIDEO_DURATION:
            raise RuntimeError(
                f"Video is too long ({int(duration)}s). "
                f"Maximum allowed duration is {MAX_URL_VIDEO_DURATION}s."
            )

        # Find the downloaded file
        downloaded = _find_downloaded_file(tmpdir)
        if downloaded is None:
            raise RuntimeError("Download completed but no video file was saved")

        # Double-check file size
        if Path(downloaded).stat().st_size > MAX_DOWNLOAD_SIZE:
            Path(downloaded).unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded file exceeds {MAX_DOWNLOAD_SIZE // (1024*1024)} MB limit")

        logger.info("Downloaded video from URL: %s → %s", url[:80], downloaded)
        return downloaded

    except RuntimeError:
        raise
    except Exception as e:
        logger.error("yt-dlp download failed: %s", e)
        raise RuntimeError(f"Failed to download video: {e}") from e


def _duration_filter(info_dict: dict, *, incomplete: bool = False) -> str | None:
    """yt-dlp match_filter: reject videos longer than MAX_URL_VIDEO_DURATION."""
    duration = info_dict.get("duration")
    if duration is not None and duration > MAX_URL_VIDEO_DURATION:
        return f"Video is {duration}s, exceeding maximum of {MAX_URL_VIDEO_DURATION}s"
    return None


def _find_downloaded_file(directory: str) -> str | None:
    """Find the first video file in *directory*."""
    video_exts = {".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv"}
    for entry in Path(directory).iterdir():
        if entry.is_file() and entry.suffix.lower() in video_exts:
            return str(entry)
    return None


def cleanup_download(file_path: str) -> None:
    """Remove the downloaded file and its parent temp directory."""
    try:
        p = Path(file_path)
        parent = p.parent
        p.unlink(missing_ok=True)
        # Only remove the parent if it's a temp dir we created
        if parent.name.startswith("variface_url_"):
            for remaining in parent.iterdir():
                remaining.unlink(missing_ok=True)
            parent.rmdir()
    except Exception as e:
        logger.warning("Cleanup failed for %s: %s", file_path, e)


def _get_ffmpeg_path() -> str | None:
    """Return a path to ffmpeg binary or its parent dir, or None if unavailable."""
    # 1. Check if ffmpeg is on the system PATH
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return os.path.dirname(system_ffmpeg)

    # 2. Try the bundled binary from imageio-ffmpeg
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            # yt-dlp expects either a directory with 'ffmpeg'/'ffmpeg.exe' or a
            # direct path to the binary.  imageio bundles a binary with a long
            # name, so we return the *file path* and let yt-dlp use it directly.
            return exe
    except (ImportError, Exception):
        pass

    return None
