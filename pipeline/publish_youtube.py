"""YouTube publishing — OAuth (installed-app flow), metadata body building, resumable upload.

Phase 2 Task C. This is the ONLY pipeline module that imports Google API libraries
(swap-ready rule). Every function is offline-testable: unit tests mock the google
client with unittest.mock — no network, no real OAuth.

Spec: docs/superpowers/plans/2026-11-14-phase2-youtube-automation.md (Task C).
"""

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
CHUNKSIZE = 8 * 1024 * 1024  # 8 MB resumable chunks
QUOTA_REASONS = {"quotaExceeded", "uploadLimitExceeded"}

_MARKER_RE = re.compile(r"^(YT_TITLE|YT_DESCRIPTION|IG_CAPTION):\s*", re.MULTILINE)


class QuotaError(RuntimeError):
    """YouTube API daily quota or upload limit exhausted."""


def parse_post_md(path):
    """Parse output/post.md -> {"title": str, "description": str}.

    Splits on the YT_TITLE / YT_DESCRIPTION / IG_CAPTION markers; the IG caption
    block is ignored. Raises KeyError if a required YT marker is missing.
    """
    text = Path(path).read_text(encoding="utf-8")
    matches = list(_MARKER_RE.finditer(text))
    meta = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        meta[m.group(1)] = text[m.end():end].strip()
    return {"title": meta["YT_TITLE"], "description": meta["YT_DESCRIPTION"]}


def build_upload_body(meta, tags, publish_at, privacy):
    """Build the youtube.videos().insert request body.

    snippet: title truncated to YouTube's 100-char limit, description, tags
    (with "#Shorts" appended), categoryId "28" (Science & Technology).
    status: privacyStatus — "private" is forced when publish_at is given
    (YouTube requires scheduled videos to be private) — publishAt as UTC
    RFC-3339 when given, selfDeclaredMadeForKids False.
    """
    snippet = {
        "title": (meta.get("title") or "")[:100],
        "description": meta.get("description") or "",
        "tags": list(tags or []),
        "categoryId": "28",
    }
    if "#Shorts" not in snippet["tags"]:
        snippet["tags"].append("#Shorts")
    status = {
        "privacyStatus": "private" if publish_at is not None else privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at is not None:
        status["publishAt"] = _to_rfc3339_utc(publish_at)
    return {"snippet": snippet, "status": status}


def _to_rfc3339_utc(dt):
    """Aware datetime -> UTC RFC-3339 string ending in 'Z' (naive = local PC time)."""
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def auth(client_secrets, token_path):
    """Installed-app OAuth flow -> youtube v3 Resource.

    Reuses the token cache JSON at token_path when valid; auto-refreshes an
    expired cached token and rewrites it back to token_path; otherwise runs
    the consent flow in the browser and caches the fresh credentials.
    """
    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, [SCOPE])
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, scopes=[SCOPE])
            creds = flow.run_local_server(open_browser=True)
        Path(token_path).write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def _service(creds):
    """Accept either a Resource from auth() or raw OAuth credentials."""
    if hasattr(creds, "videos"):
        return creds
    return build("youtube", "v3", credentials=creds)


def _error_reason(err):
    """Pull the API error reason out of an HttpError response body."""
    try:
        data = json.loads(err.content.decode("utf-8"))
        for e in data.get("error", {}).get("errors", []):
            if e.get("reason"):
                return e["reason"]
    except Exception:
        pass
    return None


def upload(video_path, body, creds):
    """Resumable upload (8 MB chunks). Returns the new video id string.

    HttpError with reason quotaExceeded/uploadLimitExceeded -> QuotaError.
    Other HttpErrors propagate unchanged.
    """
    service = _service(creds)
    media = MediaFileUpload(video_path, chunksize=CHUNKSIZE, resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        try:
            _status, response = request.next_chunk()
        except HttpError as err:
            reason = _error_reason(err)
            if reason in QUOTA_REASONS:
                raise QuotaError(
                    "YouTube upload rejected: %s (daily quota/limit exhausted)" % reason
                ) from err
            raise
    return response["id"]


def main():
    ap = argparse.ArgumentParser(description="Publish pipeline videos to YouTube (official Data API).")
    ap.add_argument("--auth", action="store_true",
                    help="Run the OAuth consent flow and cache the token")
    ap.add_argument("--client-secrets", default=os.path.join("secrets", "youtube_client_secret.json"))
    ap.add_argument("--token", default=os.path.join("secrets", "youtube_token.json"))
    args = ap.parse_args()
    if args.auth:
        auth(args.client_secrets, args.token)
        print("Token cached at %s" % args.token)
    else:
        ap.error("nothing to do: pass --auth")


if __name__ == "__main__":
    main()
