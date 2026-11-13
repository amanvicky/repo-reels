"""Task C tests — publish_youtube metadata + upload, google libs MOCKED (no network, no real OAuth)."""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from unittest import mock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pipeline.publish_youtube as py  # noqa: E402

# Fixture copied verbatim from projects/astryx/output/post.md
POST_MD = """YT_TITLE: astryx — 26.5k stars ⭐

YT_DESCRIPTION:
Meta just open-sourced the design system behind thirteen thousand apps.

Repo: https://github.com/meta/astryx
Another find from the ghost 👻

Subscribe @thegitghost for a new repo every day.

#github design-systems #opensource

IG_CAPTION:
Meta just open-sourced the design system behind thirteen thousand apps. 👻

⭐ 26.5k stars | TypeScript
🔗 Link in bio — repo: meta/astryx

Follow for one killer repo every day

@the.gitghost · another find from the ghost 👻

#github #opensource #coding #programming #designsystems
"""


class _FakeResponse:
    def __init__(self, status, reason=""):
        self.status = status
        self.reason = reason  # real HttpError.__init__ reads resp.reason


def _http_error(reason, status=403):
    """Fake googleapiclient.errors.HttpError carrying an API error body (no network)."""
    content = json.dumps({
        "error": {
            "code": status,
            "message": reason,
            "errors": [{"message": reason, "domain": "youtube.global", "reason": reason}],
        }
    }).encode("utf-8")
    return py.HttpError(_FakeResponse(status, reason), content)


def test_parse_post_md_real_fixture(tmp_path):
    p = tmp_path / "post.md"
    p.write_text(POST_MD, encoding="utf-8")
    meta = py.parse_post_md(str(p))
    assert meta["title"] == "astryx — 26.5k stars ⭐"
    assert "github.com/meta/astryx" in meta["description"]
    assert "Subscribe @thegitghost" in meta["description"]
    assert "IG_CAPTION" not in meta["description"]


def test_build_upload_body_truncation_tags_category():
    meta = {"title": "x" * 250, "description": "desc"}
    body = py.build_upload_body(meta, ["python", "github"], None, "unlisted")
    assert len(body["snippet"]["title"]) == 100
    assert body["snippet"]["categoryId"] == "28"
    assert body["snippet"]["tags"] == ["python", "github", "#Shorts"]
    assert body["status"]["selfDeclaredMadeForKids"] is False
    assert body["status"]["privacyStatus"] == "unlisted"
    assert "publishAt" not in body["status"]


def test_build_upload_body_publish_at_utc_and_forced_private():
    publish_at = datetime(2026, 11, 15, 19, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    body = py.build_upload_body({"title": "t", "description": "d"}, ["python"], publish_at, "unlisted")
    assert body["status"]["publishAt"] == "2026-11-15T14:00:00Z"
    assert body["status"]["publishAt"].endswith("Z")
    assert body["status"]["privacyStatus"] == "private"
    assert body["snippet"]["tags"] == ["python", "#Shorts"]


def test_upload_resumable_success():
    svc = mock.MagicMock()
    insert = svc.videos.return_value.insert
    insert.return_value.next_chunk.side_effect = [
        (mock.MagicMock(), None),
        (None, {"id": "abc123XYZ"}),
    ]
    body = py.build_upload_body({"title": "t", "description": "d"}, [], None, "unlisted")
    with mock.patch.object(py, "MediaFileUpload") as media_cls:
        media = media_cls.return_value
        vid = py.upload("video.mp4", body, svc)
    assert vid == "abc123XYZ"
    media_cls.assert_called_once_with("video.mp4", chunksize=8 * 1024 * 1024, resumable=True)
    insert.assert_called_once_with(part="snippet,status", body=body, media_body=media)


def test_upload_quota_error_maps_to_quota_error():
    svc = mock.MagicMock()
    svc.videos.return_value.insert.return_value.next_chunk.side_effect = _http_error("quotaExceeded")
    with mock.patch.object(py, "MediaFileUpload"):
        with pytest.raises(py.QuotaError):
            py.upload("video.mp4", {"snippet": {}, "status": {}}, svc)
    assert issubclass(py.QuotaError, RuntimeError)

    svc2 = mock.MagicMock()
    svc2.videos.return_value.insert.return_value.next_chunk.side_effect = _http_error("uploadLimitExceeded")
    with mock.patch.object(py, "MediaFileUpload"):
        with pytest.raises(py.QuotaError):
            py.upload("video.mp4", {"snippet": {}, "status": {}}, svc2)


def test_auth_uses_installed_app_flow(tmp_path):
    client_secrets = tmp_path / "client_secret.json"
    client_secrets.write_text("{}", encoding="utf-8")
    token_path = tmp_path / "youtube_token.json"
    fake_creds = mock.MagicMock()
    fake_creds.to_json.return_value = json.dumps({"token": "fresh", "refresh_token": "r1"})
    flow_inst = mock.MagicMock()
    flow_inst.run_local_server.return_value = fake_creds
    fake_resource = mock.MagicMock()
    with mock.patch.object(py, "InstalledAppFlow") as flow_cls, \
            mock.patch.object(py, "build", return_value=fake_resource) as build_mock:
        flow_cls.from_client_secrets_file.return_value = flow_inst
        out = py.auth(str(client_secrets), str(token_path))
    assert out is fake_resource
    flow_cls.from_client_secrets_file.assert_called_once_with(
        str(client_secrets), scopes=["https://www.googleapis.com/auth/youtube.upload"])
    flow_inst.run_local_server.assert_called_once_with(open_browser=True)
    build_mock.assert_called_once_with("youtube", "v3", credentials=fake_creds)
    assert token_path.exists()
    assert json.loads(token_path.read_text(encoding="utf-8"))["refresh_token"] == "r1"


def test_auth_expired_token_refreshed_and_rewritten(tmp_path):
    token_path = tmp_path / "youtube_token.json"
    token_path.write_text(json.dumps({"token": "old"}), encoding="utf-8")
    old_creds = mock.MagicMock()
    old_creds.valid = False
    old_creds.expired = True
    old_creds.refresh_token = "old-refresh"
    old_creds.to_json.return_value = json.dumps({"token": "new", "refresh_token": "old-refresh"})
    fake_resource = mock.MagicMock()
    with mock.patch.object(py, "Credentials") as creds_cls, \
            mock.patch.object(py, "Request") as request_cls, \
            mock.patch.object(py, "InstalledAppFlow") as flow_cls, \
            mock.patch.object(py, "build", return_value=fake_resource):
        creds_cls.from_authorized_user_file.return_value = old_creds
        out = py.auth("secrets/youtube_client_secret.json", str(token_path))
    assert out is fake_resource
    creds_cls.from_authorized_user_file.assert_called_once_with(
        str(token_path), ["https://www.googleapis.com/auth/youtube.upload"])
    old_creds.refresh.assert_called_once_with(request_cls.return_value)
    flow_cls.from_client_secrets_file.assert_not_called()
    assert json.loads(token_path.read_text(encoding="utf-8"))["token"] == "new"
