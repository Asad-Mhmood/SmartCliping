"""
youtube_publisher.py
--------------------
Optional YouTube publishing. Only imported when ENABLE_YOUTUBE_PUBLISHING=true.
Requires GOOGLE_API_KEY and OAuth credentials set up separately.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)


def publish_clip(render_id: str, file_path: str) -> str:
    """Upload a rendered clip to YouTube. Returns a job/upload ID."""
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google_auth_oauthlib.flow import InstalledAppFlow
        import google.oauth2.credentials
    except ImportError:
        raise RuntimeError(
            "google-api-python-client is not installed. "
            "Run: pip install google-api-python-client google-auth-oauthlib"
        )

    # OAuth credentials are expected at data/youtube_credentials.json
    creds_path = Path(__file__).resolve().parent.parent.parent / "data" / "youtube_credentials.json"
    if not creds_path.exists():
        raise FileNotFoundError(
            f"YouTube OAuth credentials not found at {creds_path}. "
            "Follow the YouTube Data API v3 quickstart to generate them."
        )

    flow = InstalledAppFlow.from_client_secrets_file(
        str(creds_path),
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    credentials = flow.run_local_server(port=0)
    youtube = build("youtube", "v3", credentials=credentials)

    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": f"Clip {render_id}",
                "description": "Uploaded by Clip Strategist Agent",
                "tags": ["clip", "shorts"],
                "categoryId": "22",
            },
            "status": {"privacyStatus": "private"},
        },
        media_body=MediaFileUpload(file_path, chunksize=-1, resumable=True),
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info("Upload progress: %d%%", int(status.progress() * 100))

    upload_id = response.get("id", uuid.uuid4().hex)
    logger.info("YouTube upload complete. Video ID: %s", upload_id)
    return upload_id
