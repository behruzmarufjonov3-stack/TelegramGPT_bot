import os
import uuid
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
import re

# 🔥 SET YOUR FFMPEG PATH HERE (IMPORTANT)
FFMPEG_PATH = r"C:\ffmpeg-2026-04-26-git-4867d251ad-full_build\bin"
os.environ["PATH"] += os.pathsep + FFMPEG_PATH

# 50 MB limit (Telegram bots)
MAX_FILE_SIZE = 50 * 1024 * 1024


# -----------------------------
# Helper
# -----------------------------
def _find_downloaded_file(output_dir: str, file_id: str) -> str | None:
    for f in os.listdir(output_dir):
        if file_id in f:
            return os.path.join(output_dir, f)
    return None


# -----------------------------
# GET VIDEO INFO (thumbnail, title, formats)
# Returns: {title, thumbnail, duration, url, formats} or {error}
# -----------------------------
def get_video_info(url: str) -> dict:
    ydl_opts = {
        "quiet": True,
        "noplaylist": True,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        title     = info.get("title", "Unknown Title")
        thumbnail = info.get("thumbnail", None)
        duration  = info.get("duration", 0)
        webpage   = info.get("webpage_url", url)

        # Collect available video heights (all codecs — we re-encode anyway)
        formats = info.get("formats", [])
        heights = sorted(set(
            f["height"] for f in formats
            if f.get("height") and f.get("vcodec") not in (None, "none")
        ))

        return {
            "title":     title,
            "thumbnail": thumbnail,
            "duration":  duration,
            "url":       webpage,
            "heights":   heights,
        }
    except Exception as e:
        return {"error": str(e)}


# -----------------------------
# VIDEO DOWNLOAD by quality height
# Returns: {filepath, title, duration, filesize, url} or {error}
# -----------------------------
def download_video(url: str, output_dir: str = "downloads", quality: str = "high", height: int = None) -> dict:
    os.makedirs(output_dir, exist_ok=True)
    file_id = str(uuid.uuid4())

    if height:
        # Priority: H.264 (avc1) at exact height → any codec at exact height → fallback
        format_str = (
            f"bestvideo[height<={height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
            f"bestvideo[height<={height}][vcodec^=avc1]+bestaudio/"
            f"bestvideo[height<={height}]+bestaudio/"
            f"best[height<={height}]/best"
        )
    elif quality == "high":
        format_str = (
            "bestvideo[vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
            "bestvideo[vcodec^=avc1]+bestaudio/"
            "bestvideo+bestaudio/best"
        )
    else:
        format_str = (
            "worstvideo[vcodec^=avc1]+worstaudio/"
            "worstvideo+worstaudio/worst"
        )

    ydl_opts = {
        "format":              format_str,
        "outtmpl":             f"{output_dir}/{file_id}.%(ext)s",
        "ffmpeg_location":     FFMPEG_PATH,
        "noplaylist":          True,
        "quiet":               True,
        "merge_output_format": "mp4",
        # Always re-encode to H.264/AAC so it plays on all phones (iOS & Android)
        "postprocessors": [{
            "key":            "FFmpegVideoRemuxer",
            "preferedformat": "mp4",
        }],
        "postprocessor_args": {
            # runs during merge (two-stream videos like YouTube 720p+)
            "merger": [
                "-vcodec", "libx264",
                "-acodec", "aac",
                "-preset", "fast",
                "-crf", "23",
                "-movflags", "+faststart",
                "-vf", "setsar=1",
            ],
            # runs on single-stream videos (Instagram, some YouTube formats)
            "remuxer": [
                "-vcodec", "libx264",
                "-acodec", "aac",
                "-preset", "fast",
                "-crf", "23",
                "-movflags", "+faststart",
                "-vf", "setsar=1",
            ],
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        filepath = _find_downloaded_file(output_dir, file_id)
        if not filepath:
            return {"error": "Download failed."}

        filesize = os.path.getsize(filepath)
        if filesize > MAX_FILE_SIZE:
            os.remove(filepath)
            return {"error": "File too large for Telegram (50MB limit)."}

        title    = info.get("title", "Unknown Title") if info else "Unknown Title"
        duration = info.get("duration", 0) if info else 0
        webpage  = info.get("webpage_url", url) if info else url
        res      = height or (info.get("height") if info else None)
        width    = info.get("width") if info else None

        return {
            "filepath": filepath,
            "title":    title,
            "duration": duration,
            "filesize": filesize,
            "url":      webpage,
            "height":   res,
            "width":    width,
        }
    except Exception as e:
        return {"error": str(e)}


# -----------------------------
# AUDIO DOWNLOAD
# Returns: {filepath, title, duration, filesize} or {error}
# -----------------------------
def download_audio(url: str, output_dir: str = "downloads") -> dict:
    os.makedirs(output_dir, exist_ok=True)
    file_id = str(uuid.uuid4())

    ydl_opts = {
        "format":         "bestaudio/best",
        "outtmpl":        f"{output_dir}/{file_id}.%(ext)s",
        "ffmpeg_location": FFMPEG_PATH,
        "postprocessors": [{
            "key":             "FFmpegExtractAudio",
            "preferredcodec":  "mp3",
            "preferredquality": "192",
        }],
        "noplaylist": True,
        "quiet":      True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        filepath = _find_downloaded_file(output_dir, file_id)
        if not filepath:
            return {"error": "Audio download failed."}

        filesize = os.path.getsize(filepath)
        if filesize > MAX_FILE_SIZE:
            os.remove(filepath)
            return {"error": "Audio too large for Telegram (50MB limit)."}

        title    = info.get("title", "Unknown Title") if info else "Unknown Title"
        duration = info.get("duration", 0) if info else 0

        return {
            "filepath": filepath,
            "title":    title,
            "duration": duration,
            "filesize": filesize,
        }
    except Exception as e:
        return {"error": str(e)}


# -----------------------------
# MUSIC SEARCH
# Returns: {filepath, title, artist, duration, filesize} or {error}
# -----------------------------
def search_and_download_music(query: str, output_dir: str = "downloads") -> dict:
    os.makedirs(output_dir, exist_ok=True)
    file_id = str(uuid.uuid4())

    ydl_opts = {
        "format":         "bestaudio/best",
        "outtmpl":        f"{output_dir}/{file_id}.%(ext)s",
        "ffmpeg_location": FFMPEG_PATH,
        "postprocessors": [{
            "key":             "FFmpegExtractAudio",
            "preferredcodec":  "mp3",
            "preferredquality": "192",
        }],
        "noplaylist":     True,
        "quiet":          True,
        "default_search": "ytsearch",
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch1:{query}", download=True)

        # ytsearch wraps in entries list
        track = info["entries"][0] if (info and "entries" in info and info["entries"]) else info

        filepath = _find_downloaded_file(output_dir, file_id)
        if not filepath:
            return {"error": "Music download failed."}

        filesize = os.path.getsize(filepath)
        if filesize > MAX_FILE_SIZE:
            os.remove(filepath)
            return {"error": "Audio too large for Telegram (50MB limit)."}

        title    = track.get("title", query)       if track else query
        artist   = (track.get("artist") or track.get("uploader", "Unknown Artist")) if track else "Unknown Artist"
        duration = track.get("duration", 0)        if track else 0

        return {
            "filepath": filepath,
            "title":    title,
            "artist":   artist,
            "duration": duration,
            "filesize": filesize,
        }
    except Exception as e:
        return {"error": str(e)}


# -----------------------------
# YOUTUBE TRANSCRIPT
# -----------------------------
def get_youtube_transcript(url: str) -> str | None:
    try:
        match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11}).*", url)
        video_id = match.group(1) if match else None

        if not video_id:
            return "Error: Invalid YouTube URL."

        transcript = YouTubeTranscriptApi.get_transcript(video_id)
        return " ".join([t["text"] for t in transcript])
    except Exception as e:
        return f"Error getting transcript: {str(e)}"


# -----------------------------
# AUDIO FOR AI SUMMARY
# -----------------------------
def download_video_audio_for_ai(url: str, output_dir: str = "downloads", max_duration: int = 1800) -> dict:
    os.makedirs(output_dir, exist_ok=True)
    file_id = str(uuid.uuid4())

    ydl_opts = {
        "format":         "bestaudio/best",
        "outtmpl":        f"{output_dir}/{file_id}.%(ext)s",
        "ffmpeg_location": FFMPEG_PATH,
        "postprocessors": [{
            "key":             "FFmpegExtractAudio",
            "preferredcodec":  "mp3",
            "preferredquality": "128",
        }],
        "noplaylist": True,
        "quiet":      True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            duration = info.get("duration", 0)
            if duration > max_duration:
                return {"error": f"Video too long ({duration}s). Max is {max_duration}s."}
            ydl.download([url])

        filepath = _find_downloaded_file(output_dir, file_id)
        if not filepath:
            return {"error": "Audio download failed."}

        return {"filepath": filepath}
    except Exception as e:
        return {"error": str(e)}