"""
Stage 9 — Rendering
Crop 16:9 to 9:16, burn word-level captions, normalise audio,
and export H.264 MP4 at 1080x1920.

Face tracking: use MediaPipe face detection to centre on the active speaker.
Falls back to centre crop when no face is detected.
"""

from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920
TARGET_LUFS = -14.0


def render_clip(
    render_id: str,
    candidate_id: str,
    video_id: str,
    video_path: Path,
    start_sec: float,
    end_sec: float,
    caption_style: str,
    db: Session,
) -> Path:
    """
    Render a 9:16 clip with captions from video_path[start_sec:end_sec].
    Returns the path to the rendered MP4.
    """
    from config import settings

    settings.renders_dir.mkdir(parents=True, exist_ok=True)

    out_filename = f"{video_id}_{candidate_id}_{render_id}.mp4"
    out_path = settings.renders_dir / out_filename

    if out_path.exists():
        logger.info("Render cache hit: %s", out_path)
        return out_path

    # 1. Get source video dimensions
    src_w, src_h, src_fps = _probe_video(video_path)

    # 2. Determine crop X offset (face tracking or centre)
    crop_x = _get_crop_x(video_path, start_sec, end_sec, src_w, src_h)

    # 3. Determine fps cap
    fps = min(src_fps, 30)

    # 4. Build caption file (ASS subtitles)
    ass_path = _build_ass_captions(candidate_id, video_id, start_sec, end_sec, caption_style, db)

    # 5. Build and run FFmpeg command
    _run_ffmpeg(
        video_path=video_path,
        out_path=out_path,
        start_sec=start_sec,
        end_sec=end_sec,
        src_w=src_w,
        src_h=src_h,
        crop_x=crop_x,
        fps=fps,
        ass_path=ass_path,
    )

    logger.info("Render complete: %s", out_path)
    return out_path


# ---------------------------------------------------------------------------
# FFmpeg
# ---------------------------------------------------------------------------

def _run_ffmpeg(
    video_path: Path,
    out_path: Path,
    start_sec: float,
    end_sec: float,
    src_w: int,
    src_h: int,
    crop_x: int,
    fps: float,
    ass_path: Optional[Path],
) -> None:
    """Compose and execute the FFmpeg render command."""
    # Crop height: take full source height, derive width for 9:16
    # Then scale to 1080x1920
    crop_h = src_h
    crop_w = int(src_h * OUTPUT_WIDTH / OUTPUT_HEIGHT)
    if crop_w > src_w:
        crop_w = src_w
        crop_x = 0
    crop_x = max(0, min(crop_x, src_w - crop_w))

    duration = end_sec - start_sec

    # Build vf filter chain
    vf_parts = [
        f"crop={crop_w}:{crop_h}:{crop_x}:0",
        f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}",
        f"fps={fps}",
    ]
    if ass_path and ass_path.exists():
        # Escape Windows backslashes for FFmpeg filter syntax
        ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
        vf_parts.append(f"ass='{ass_escaped}'")

    vf = ",".join(vf_parts)

    # Loudness normalisation via two-pass or dynaudnorm
    af = f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start_sec),
        "-i", str(video_path),
        "-t", str(duration),
        "-vf", vf,
        "-af", af,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(out_path),
    ]

    logger.info("FFmpeg command: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed:\n{proc.stderr[-2000:]}")


# ---------------------------------------------------------------------------
# Video probing
# ---------------------------------------------------------------------------

def _probe_video(video_path: Path) -> tuple[int, int, float]:
    """Return (width, height, fps) of the source video."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate",
        "-of", "csv=p=0",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")

    parts = result.stdout.strip().split(",")
    w, h = int(parts[0]), int(parts[1])
    # r_frame_rate is a fraction like "30000/1001"
    fps_parts = parts[2].split("/")
    fps = float(fps_parts[0]) / float(fps_parts[1]) if len(fps_parts) == 2 else float(fps_parts[0])
    return w, h, fps


# ---------------------------------------------------------------------------
# Face tracking
# ---------------------------------------------------------------------------

def _get_crop_x(
    video_path: Path,
    start_sec: float,
    end_sec: float,
    src_w: int,
    src_h: int,
) -> int:
    """
    Detect the dominant face position in the clip and return the crop X offset.
    Falls back to centre crop if face tracking is disabled or fails.
    """
    from config import settings

    crop_w = int(src_h * OUTPUT_WIDTH / OUTPUT_HEIGHT)
    centre_x = max(0, (src_w - crop_w) // 2)

    if not settings.enable_face_tracking:
        return centre_x

    try:
        return _detect_face_x(video_path, start_sec, end_sec, src_w, src_h, crop_w)
    except Exception as exc:
        logger.warning("Face tracking failed (%s), using centre crop.", exc)
        return centre_x


def _detect_face_x(
    video_path: Path,
    start_sec: float,
    end_sec: float,
    src_w: int,
    src_h: int,
    crop_w: int,
) -> int:
    """Sample frames and return the median face-centred crop X."""
    import cv2
    import mediapipe as mp
    import statistics

    face_detection = mp.solutions.face_detection.FaceDetection(
        model_selection=1,
        min_detection_confidence=0.5,
    )

    cap = cv2.VideoCapture(str(video_path))
    sample_times = [
        start_sec + i * (end_sec - start_sec) / 5
        for i in range(1, 5)
    ]
    face_xs = []

    for t in sample_times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ret, frame = cap.read()
        if not ret:
            continue
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = face_detection.process(rgb)
        if results.detections:
            det = results.detections[0]
            bb = det.location_data.relative_bounding_box
            face_centre_x = int((bb.xmin + bb.width / 2) * src_w)
            crop_x = face_centre_x - crop_w // 2
            face_xs.append(crop_x)

    cap.release()
    face_detection.close()

    if not face_xs:
        raise ValueError("No faces detected")

    return max(0, min(int(statistics.median(face_xs)), src_w - crop_w))


# ---------------------------------------------------------------------------
# Caption generation
# ---------------------------------------------------------------------------

def _build_ass_captions(
    candidate_id: str,
    video_id: str,
    start_sec: float,
    end_sec: float,
    style: str,
    db: Session,
) -> Optional[Path]:
    """
    Build an ASS subtitle file from word-level transcript segments.
    Returns the path to the .ass file, or None if no transcript is found.
    """
    from database import TranscriptRow
    from config import settings

    transcript_row = db.query(TranscriptRow).filter(TranscriptRow.video_id == video_id).first()
    if not transcript_row:
        logger.warning("No transcript for video %s, skipping captions.", video_id)
        return None

    segments = json.loads(transcript_row.segments_json)

    # Filter to clip window and shift timestamps to clip-relative
    clip_segs = [
        {**s, "start": s["start"] - start_sec, "end": s["end"] - start_sec}
        for s in segments
        if s["start"] >= start_sec and s["end"] <= end_sec
    ]

    if not clip_segs:
        return None

    ass_path = settings.renders_dir / f"{candidate_id}.ass"
    _write_ass(clip_segs, ass_path, style)
    return ass_path


def _write_ass(segments: list, out_path: Path, style: str) -> None:
    """Write an ASS subtitle file from word-level segments."""
    # Group words into lines of max 2 words for readability
    lines = []
    buf = []
    buf_start = None

    for seg in segments:
        if buf_start is None:
            buf_start = seg["start"]
        buf.append(seg["text"].strip())
        if len(buf) >= 6:  # ~2 lines of 3 words each
            lines.append({"start": buf_start, "end": seg["end"], "text": " ".join(buf)})
            buf = []
            buf_start = None

    if buf:
        lines.append({"start": buf_start, "end": segments[-1]["end"], "text": " ".join(buf)})

    ass_header = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Arial,72,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,80,80,120,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""

    def _ts(sec: float) -> str:
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = sec % 60
        return f"{h:d}:{m:02d}:{s:05.2f}"

    event_lines = []
    for line in lines:
        start = _ts(max(0, line["start"]))
        end = _ts(max(0, line["end"]))
        text = line["text"].replace("\n", "\\N")
        event_lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(ass_header)
        f.write("\n".join(event_lines))
