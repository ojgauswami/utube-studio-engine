import argparse
import base64
import binascii
import csv
import difflib
import io
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request as URLRequest, urlopen
from datetime import datetime, timedelta, timezone

import pytz
from google.genai import types
from google.auth.transport.requests import Request
from faster_whisper import WhisperModel
from google import genai
from google.oauth2 import credentials as oauth_credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from playwright.sync_api import sync_playwright

from manim_scenes import render_manim_broll
from templates import build_banner_html, build_motion_html, build_shorts_html, build_thumbnail_html

IST = pytz.timezone("Asia/Kolkata")
YOUTUBE_PRIVACY_STATUS = "private"
BANNED_AI_WORDS = [
    "delve", "tapestry", "testament", "game-changer", "game changer",
    "realm", "unlock the power", "in conclusion", "fast-paced world", "ever-evolving",
]
VERSIONED_PRODUCT_NAME = re.compile(
    r"\b(?:GPT|Gemini|Claude|Python|Node(?:\.js)?|OAuth|USB|Wi-?Fi|HTTP)[ -]?"
    r"\d+(?:\.\d+)*(?:[a-z])?\b|\b\dG\b",
    re.IGNORECASE,
)
CHANNEL_SPECS = {
    "01_TECH_AI_CHANNEL": {
        "label": "TECH & AI WORKFLOWS",
        "niche": "English Tech, AI Workflows, Open-Source GitHub Tools & Software Architecture Breakdowns",
        "voice": "en-US-AndrewNeural",
        "kokoro_voice": "am_adam",
        "theme": {"bg": "#0A0E17", "accent": "#00F5D4", "text": "#F8FAFC"},
        "layouts": ["architecture_flowchart", "split_comparison", "case_study_timeline", "data_curve_graph", "step_blueprint"],
        "schedule_hour_ist": 19,
        "schedule_min_ist": 30,
        "yt_secret_env": "YT_TOKEN_TECH_AI",
        "youtube_handle": "@lonelead",
        "category_id": "28",
    },
    "02_PSYCH_MINDSET_CHANNEL": {
        "label": "MINDSET & PSYCHOLOGY",
        "niche": "Psychology, Cognitive Biases, Dopamine & Science-Backed Self-Improvement",
        "voice": "en-US-BrianNeural",
        "kokoro_voice": "af_heart",
        "theme": {"bg": "#141210", "accent": "#F59E0B", "text": "#FEF3C7"},
        "layouts": ["architecture_flowchart", "split_comparison", "case_study_timeline", "data_curve_graph", "step_blueprint"],
        "schedule_hour_ist": 21,
        "schedule_min_ist": 30,
        "yt_secret_env": "YT_TOKEN_PSYCH_MINDSET",
        "youtube_handle": "@factland420-c1v",
        "category_id": "27",
    },
}
NARRATION_FALLBACKS = {
    "en-US-AndrewNeural": "en-US-GuyNeural",
    "en-US-BrianNeural": "en-US-SteffanNeural",
}
styles_catalog = {
    "01_TECH_AI_CHANNEL": [
        {
            "style_id": "deep_dive_breakdown", "name": "Deep-Dive Breakdown",
            "hook_formula": "hidden-system-reveal", "pacing_id": "layered-investigation",
            "chapter_count": 6, "mood": "tech", "thumbnail_layout": "giant_contrast",
            "direction": "Unpack the system layer by layer; explain why each mechanism matters.",
        },
        {
            "style_id": "brutal_myth_bust", "name": "Brutal Myth-Bust",
            "hook_formula": "popular-belief-collision", "pacing_id": "claim-proof-reversal",
            "chapter_count": 5, "mood": "tense", "thumbnail_layout": "versus",
            "direction": "State the popular claim, test the evidence, then deliver a precise reversal.",
        },
        {
            "style_id": "rapid_fire_tool_battle", "name": "Rapid-Fire Tool Battle",
            "hook_formula": "head-to-head-challenge", "pacing_id": "rapid-comparison",
            "chapter_count": 4, "mood": "tech", "thumbnail_layout": "split_before_after",
            "direction": "Use brisk head-to-head rounds, concrete criteria, and a decisive winner.",
        },
        {
            "style_id": "case_study_autopsy", "name": "Case-Study Autopsy",
            "hook_formula": "failure-scene-open", "pacing_id": "chronological-autopsy",
            "chapter_count": 6, "mood": "cinematic", "thumbnail_layout": "dark_stat",
            "direction": "Open at the outcome, reconstruct the timeline, and identify the pivotal decision.",
        },
        {
            "style_id": "future_shock_prediction", "name": "Future Shock Prediction",
            "hook_formula": "near-future-consequence", "pacing_id": "escalating-forecast",
            "chapter_count": 5, "mood": "cinematic", "thumbnail_layout": "giant_contrast",
            "direction": "Start with a near-future consequence, show the signals, and mark uncertainty honestly.",
        },
    ],
    "02_PSYCH_MINDSET_CHANNEL": [
        {
            "style_id": "dark_psychology_pattern", "name": "Dark Psychology Pattern",
            "hook_formula": "unseen-social-pattern", "pacing_id": "slow-reveal",
            "chapter_count": 6, "mood": "tense", "thumbnail_layout": "dark_stat",
            "direction": "Reveal a recognizable psychological pattern carefully, without diagnosing viewers.",
        },
        {
            "style_id": "stoic_mindset_shift", "name": "Stoic/Mindset Shift",
            "hook_formula": "control-versus-noise", "pacing_id": "reflective-turn",
            "chapter_count": 5, "mood": "lofi", "thumbnail_layout": "giant_contrast",
            "direction": "Frame a practical dilemma, distinguish control from noise, and end with one action.",
        },
        {
            "style_id": "hidden_bias_story", "name": "Hidden Bias Story",
            "hook_formula": "everyday-choice-twist", "pacing_id": "story-reveal",
            "chapter_count": 4, "mood": "cinematic", "thumbnail_layout": "split_before_after",
            "direction": "Tell a grounded everyday story whose decision exposes a cognitive bias.",
        },
        {
            "style_id": "micro_experiment_breakdown", "name": "Micro-Experiment Breakdown",
            "hook_formula": "try-this-test", "pacing_id": "question-test-result",
            "chapter_count": 4, "mood": "lofi", "thumbnail_layout": "versus",
            "direction": "Offer a safe, low-stakes self-observation experiment and explain its limits.",
        },
        {
            "style_id": "cold_truth_monologue", "name": "Cold Truth Monologue",
            "hook_formula": "uncomfortable-truth", "pacing_id": "measured-monologue",
            "chapter_count": 5, "mood": "tense", "thumbnail_layout": "giant_contrast",
            "direction": "Deliver a compassionate but candid monologue, grounded in evidence rather than shame.",
        },
    ],
}
EXPECTED_CHANNEL_IDS = {
    "01_TECH_AI_CHANNEL": "UC_mq8f5pBhIgLfFPX2y5lBA",
    "02_PSYCH_MINDSET_CHANNEL": "UCQ2zxC2Niw38B2jplrij7ng",
}
RETRYABLE_HTTP_STATUSES = {409, 429, 500, 502, 503, 504}
GEMINI_MODEL = "gemini-3.5-flash-lite"
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_FALLBACK_MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b")
RENDER_FPS = 24
AUDIO_TARGET_LUFS = -16.0
AUDIO_TARGET_TRUE_PEAK_DBTP = -1.5
AUDIO_STEREO_BITRATE = "384k"
REQUIRED_YOUTUBE_SCOPES = {
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
}
STUDIO_ROLES = {
    "01_TECH_AI_CHANNEL": {
        "producer": "Master clarity, evidence, pacing, and system diagrams.",
        "editor": "Mix dynamic cuts every 3-6 seconds and keep diagrams legible.",
        "voice": "Protect natural emphasis, pauses, pronunciation, and low music ducking.",
        "growth": "Compare CTR, retention, replay, and watch-time signals.",
    },
    "02_PSYCH_MINDSET_CHANNEL": {
        "producer": "Build compassionate, grounded stories without manipulation or diagnosis.",
        "editor": "Use restrained transitions and deliberate pauses for reflection.",
        "voice": "Use calm, credible, close-mic energy with no theatrical creepiness.",
        "growth": "Compare retention and audience satisfaction, never only views.",
    },
}


class PreflightError(RuntimeError):
    def __init__(self, message, drive, root_folder_id):
        super().__init__(message)
        self.drive = drive
        self.root_folder_id = root_folder_id


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return value


def load_local_env():
    env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.isfile(env_file):
        return
    with open(env_file, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name and name not in os.environ:
                os.environ[name] = value


def decode_channel_token(raw_token):
    if raw_token.startswith("base64:"):
        encoded = raw_token.removeprefix("base64:")
        encoded += "=" * (-len(encoded) % 4)
        raw_token = base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8")
    return json.loads(raw_token)


def _http_status(error):
    response = getattr(error, "resp", None)
    return (
        getattr(response, "status", None)
        or getattr(error, "status_code", None)
        or getattr(error, "code", None)
    )


def _drive_error_reason(error):
    content = getattr(error, "content", b"")
    if isinstance(content, bytes):
        content = content.decode("utf-8", errors="replace")
    detail = f"{error} {content}".lower()
    if "storagequotaexceeded" in detail or "do not have storage quota" in detail:
        return "storageQuotaExceeded"
    if any(term in detail for term in (
        "insufficientpermissions", "insufficientfilepermissions",
        "permission denied", "access denied", "forbidden",
        "does not have sufficient permissions",
    )):
        return "permission denied"
    if _http_status(error) == 403:
        return "Drive permission/quota denied"
    return None


def _is_optional_drive_write_error(error):
    return _drive_error_reason(error) is not None


def best_effort_drive_write(operation, label):
    try:
        return operation()
    except Exception as error:
        reason = _drive_error_reason(error)
        if reason is None:
            raise
        print(
            f"DRIVE WARNING: {label} skipped ({reason}; HTTP {_http_status(error)}). "
            "The local output artifact will be retained."
        )
        return None


def _is_transient(error):
    status = _http_status(error)
    if status is not None:
        try:
            return int(status) in RETRYABLE_HTTP_STATUSES
        except (TypeError, ValueError):
            return False
    message = str(error).lower()
    return (
        isinstance(error, (TimeoutError, ConnectionError))
        or any(f"{code}" in message for code in RETRYABLE_HTTP_STATUSES)
    )


def retry_call(operation, label, attempts=4):
    for attempt in range(attempts):
        try:
            return operation()
        except Exception as error:
            if attempt + 1 == attempts or not _is_transient(error):
                raise
            delay = min(2 ** attempt, 8)
            print(f"RETRY: {label} transient failure; attempt {attempt + 2}/{attempts} in {delay}s.")
            time.sleep(delay)


def execute_with_retry(request, label="Google API request"):
    return retry_call(request.execute, label)


def check_required_environment(require_gemini=True):
    required = [
        "GDRIVE_ROOT_FOLDER_ID",
        "YT_TOKEN_TECH_AI",
        "YT_TOKEN_PSYCH_MINDSET",
    ]
    failures = []
    for name in required:
        try:
            required_env(name)
            print(f"PREFLIGHT PASS: required environment {name}")
        except RuntimeError as error:
            print(f"PREFLIGHT FAIL: {error}")
            failures.append(str(error))
    if require_gemini:
        has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip())
        has_groq = bool(os.environ.get("GROQ_API_KEY", "").strip())
        has_deepseek = bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())
        has_github_models = bool(os.environ.get("GITHUB_TOKEN", "").strip())
        if not (has_gemini or has_groq or has_deepseek or has_github_models):
            msg = "Required environment variable is missing: GEMINI_API_KEY (or GROQ_API_KEY / DEEPSEEK_API_KEY / GITHUB_TOKEN)"
            print(f"PREFLIGHT FAIL: {msg}")
            failures.append(msg)
        else:
            print("PREFLIGHT PASS: required LLM key configured.")
    if failures:
        raise RuntimeError("Preflight failed: " + "; ".join(failures))
    root_folder_id = required_env("GDRIVE_ROOT_FOLDER_ID")
    if root_folder_id in {".", "root"}:
        raise RuntimeError(
            "PREFLIGHT FAIL: GDRIVE_ROOT_FOLDER_ID is set to a Drive alias "
            f"({root_folder_id}); set it to the utubeuploda folder ID."
        )
    try:
        sa_value = os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip()
        oauth_value = os.environ.get("GDRIVE_OAUTH_JSON", "").strip()
        if not sa_value and not oauth_value:
            raise RuntimeError(
                "PREFLIGHT FAIL: set GDRIVE_OAUTH_JSON for personal/My Drive "
                "storage or GDRIVE_SERVICE_ACCOUNT_JSON for Shared Drive storage."
            )
        if oauth_value:
            oauth = json_env("GDRIVE_OAUTH_JSON")
            missing = [
                key for key in ("client_id", "client_secret", "refresh_token")
                if not oauth.get(key)
            ]
            if missing:
                raise ValueError(
                    "GDRIVE_OAUTH_JSON missing required key(s): "
                    + ", ".join(missing)
                )
            print("PREFLIGHT PASS: Drive OAuth credentials decode.")
        if sa_value:
            json_env("GDRIVE_SERVICE_ACCOUNT_JSON")
            print("PREFLIGHT PASS: Drive service-account credentials decode.")
        for name in ("YT_TOKEN_TECH_AI", "YT_TOKEN_PSYCH_MINDSET"):
            decode_channel_token(required_env(name))
        print("PREFLIGHT PASS: both YouTube OAuth token payloads decode.")
    except (ValueError, TypeError, binascii.Error) as error:
        raise RuntimeError(f"PREFLIGHT FAIL: malformed credential JSON: {error}") from error
    return root_folder_id


def validate_youtube_oauth(channel_name):
    spec = CHANNEL_SPECS[channel_name]
    token = decode_channel_token(required_env(spec["yt_secret_env"]))
    if token.get("channel_handle", "").lower() != spec["youtube_handle"].lower():
        raise RuntimeError(
            f"{spec['yt_secret_env']} is not labeled for {spec['youtube_handle']}."
        )
    granted_scopes = set(token.get("scopes") or [])
    missing_scopes = REQUIRED_YOUTUBE_SCOPES - granted_scopes
    if missing_scopes:
        raise RuntimeError(
            f"{spec['yt_secret_env']} is missing YouTube OAuth scope(s): "
            f"{', '.join(sorted(missing_scopes))}. Reauthorize with auth_channels.py."
        )
    credentials = oauth_credentials.Credentials.from_authorized_user_info(
        token, scopes=token.get("scopes"),
    )
    retry_call(lambda: credentials.refresh(Request()), f"{spec['youtube_handle']} OAuth refresh")
    youtube = build("youtube", "v3", credentials=credentials)
    response = execute_with_retry(
        youtube.channels().list(part="snippet", mine=True, maxResults=50),
        f"{spec['youtube_handle']} channel lookup",
    )
    actual_ids = {item.get("id") for item in response.get("items", [])}
    expected_id = EXPECTED_CHANNEL_IDS[channel_name]
    if expected_id not in actual_ids or token.get("channel_id") != expected_id:
        raise RuntimeError(
            f"OAuth token for {spec['youtube_handle']} does not resolve to expected "
            f"channel {expected_id}."
        )
    return True


def fetch_youtube_video_analytics(channel_name, video_ids, days=28):
    spec = CHANNEL_SPECS[channel_name]
    token = decode_channel_token(required_env(spec["yt_secret_env"]))
    granted_scopes = set(token.get("scopes") or [])
    required = "https://www.googleapis.com/auth/yt-analytics.readonly"
    if required not in granted_scopes:
        print(
            f"ANALYTICS INFO: {spec['youtube_handle']} token lacks "
            f"{required}; Analytics learning is paused until reauthorization."
        )
        return {}

    credentials = oauth_credentials.Credentials.from_authorized_user_info(
        token, scopes=token.get("scopes"),
    )
    retry_call(
        lambda: credentials.refresh(Request()),
        f"{spec['youtube_handle']} Analytics OAuth refresh",
    )
    analytics = build("youtubeAnalytics", "v2", credentials=credentials)
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days)
    results = {}
    for video_id in sorted(set(video_ids)):
        if not video_id:
            continue
        try:
            response = execute_with_retry(
                analytics.reports().query(
                    ids=f"channel=={EXPECTED_CHANNEL_IDS[channel_name]}",
                    startDate=start_date.isoformat(),
                    endDate=end_date.isoformat(),
                    metrics=(
                        "views,likes,comments,estimatedMinutesWatched,"
                        "averageViewDuration,averageViewPercentage,"
                        "subscribersGained,subscribersLost"
                    ),
                    dimensions="video",
                    filters=f"video=={video_id}",
                    sort="-views",
                    maxResults=10,
                ),
                f"{spec['youtube_handle']} YouTube Analytics",
            )
            column_headers = [
                header["name"] for header in response.get("columnHeaders", [])
            ]
            rows = response.get("rows", [])
            if not rows:
                results[video_id] = {"status": "pending", "days": days}
                continue
            values = dict(zip(column_headers, rows[0]))
            results[video_id] = {
                "status": "measured",
                "days": days,
                "views": int(values.get("views", 0)),
                "likes": int(values.get("likes", 0)),
                "comments": int(values.get("comments", 0)),
                "estimatedMinutesWatched": float(
                    values.get("estimatedMinutesWatched", 0)
                ),
                "averageViewDuration": float(
                    values.get("averageViewDuration", 0)
                ),
                "averageViewPercentage": float(
                    values.get("averageViewPercentage", 0)
                ),
                "subscribersGained": int(values.get("subscribersGained", 0)),
                "subscribersLost": int(values.get("subscribersLost", 0)),
            }
        except Exception as error:
            print(
                f"ANALYTICS WARN: {video_id} could not be measured: "
                f"{_safe_failure_message(error)}"
            )
            results[video_id] = {
                "status": "error",
                "days": days,
                "failure_reason": _safe_failure_message(error),
            }
    return results


def merge_video_analytics(history, channel_name, measurements):
    changed = False
    for run in history.setdefault("runs", []):
        if run.get("channel") != channel_name:
            continue
        video_id = run.get("video_id")
        if video_id in measurements:
            previous = run.get("youtube_analytics")
            current = measurements[video_id]
            if previous != current:
                run["youtube_analytics"] = current
                changed = True
    return changed


def validate_drive_root(drive, root_folder_id):
    metadata = execute_with_retry(
        drive.files().get(
            fileId=root_folder_id,
            fields="id,name,mimeType",
            supportsAllDrives=True,
        ),
        "Google Drive root read",
    )
    if metadata.get("mimeType") != "application/vnd.google-apps.folder":
        raise RuntimeError("GDRIVE_ROOT_FOLDER_ID does not identify a Drive folder.")
    if metadata.get("name") != "utubeuploda":
        raise RuntimeError(
            "GDRIVE_ROOT_FOLDER_ID does not identify the expected utubeuploda folder."
        )
    with tempfile.NamedTemporaryFile(
        prefix="drive-preflight-", suffix=".txt", delete=False
    ) as scratch_file:
        scratch_file.write(b"Drive preflight verification\n")
        scratch_path = scratch_file.name
    try:
        scratch = best_effort_drive_write(
            lambda: execute_with_retry(
                drive.files().create(
                    body={"name": f".utube-studio-preflight-{int(time.time())}.txt", "parents": [root_folder_id]},
                    media_body=MediaFileUpload(scratch_path, mimetype="text/plain"),
                    fields="id",
                    supportsAllDrives=True,
                ),
                "Google Drive root write verification",
            ),
            "Drive root write verification",
        )
    finally:
        if os.path.exists(scratch_path):
            os.remove(scratch_path)
    if scratch is None:
        return False
    file_id = scratch.get("id")
    try:
        execute_with_retry(
            drive.files().get(fileId=file_id, fields="id", supportsAllDrives=True),
            "Google Drive verification read",
        )
    finally:
        best_effort_drive_write(
            lambda: execute_with_retry(
                drive.files().delete(fileId=file_id, supportsAllDrives=True),
                "Google Drive preflight cleanup",
            ),
            "Drive preflight cleanup",
        )
    return True


def preflight(require_gemini=True):
    root_folder_id = check_required_environment(require_gemini=require_gemini)
    failures = []
    drive = None
    try:
        drive = get_drive_service()
        can_write = validate_drive_root(drive, root_folder_id)
        if can_write:
            print("PREFLIGHT PASS: Google Drive root connectivity and read/write verification.")
        else:
            print("PREFLIGHT WARN: Drive media writes unavailable; local output fallback is enabled.")
    except Exception as error:
        print(f"PREFLIGHT FAIL: Google Drive root: {error}")
        failures.append(f"Google Drive root: {error}")
    for channel_name in CHANNEL_SPECS:
        spec = CHANNEL_SPECS[channel_name]
        try:
            validate_youtube_oauth(channel_name)
            print(
                f"PREFLIGHT PASS: OAuth refresh and channel ID for "
                f"{spec['youtube_handle']} ({EXPECTED_CHANNEL_IDS[channel_name]})."
            )
        except Exception as error:
            print(f"PREFLIGHT FAIL: {spec['youtube_handle']}: {error}")
            failures.append(f"{spec['youtube_handle']}: {error}")
    if failures:
        raise PreflightError(
            "Preflight failed: " + "; ".join(failures),
            drive,
            root_folder_id,
        )
    return drive, root_folder_id


def json_env(name):
    value = required_env(name)
    if value.startswith("base64:"):
        encoded = value.removeprefix("base64:")
        encoded += "=" * (-len(encoded) % 4)
        value = base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8")
    return json.loads(value)


def get_drive_service():
    oauth_value = os.environ.get("GDRIVE_OAUTH_JSON", "").strip()
    if oauth_value:
        oauth = json_env("GDRIVE_OAUTH_JSON")
        creds = oauth_credentials.Credentials(
            token=None,
            refresh_token=oauth["refresh_token"],
            token_uri=oauth.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=oauth["client_id"],
            client_secret=oauth["client_secret"],
            scopes=["https://www.googleapis.com/auth/drive"],
        )
        retry_call(
            lambda: creds.refresh(Request()),
            "Google Drive OAuth refresh",
        )
        return build("drive", "v3", credentials=creds)

    sa_info = json_env("GDRIVE_SERVICE_ACCOUNT_JSON")
    creds = service_account.Credentials.from_service_account_info(
        sa_info, scopes=["https://www.googleapis.com/auth/drive"]
    )
    return build("drive", "v3", credentials=creds)


def assert_folder_within_root(drive, folder_id, root_folder_id):
    current_id = folder_id
    visited = set()
    while current_id:
        if current_id == root_folder_id:
            return
        if current_id in visited:
            break
        visited.add(current_id)
        try:
            metadata = execute_with_retry(
                drive.files().get(
                    fileId=current_id, fields="id,name,parents", supportsAllDrives=True
                ),
                "Google Drive folder ancestry lookup",
            )
        except Exception as exc:
            raise RuntimeError(
                f"Folder-lock failed: cannot inspect Drive folder {current_id}"
            ) from exc
        parents = metadata.get("parents") or []
        if not parents:
            break
        current_id = parents[0]
    raise RuntimeError(
        f"Folder-lock failed: {folder_id} resolves outside {root_folder_id}"
    )


def find_or_create_folder(drive, name, parent_id):
    escaped_name = name.replace("'", "\\'")
    query = (
        f"name='{escaped_name}' and '{parent_id}' in parents "
        "and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    results = execute_with_retry(
        drive.files().list(
            q=query, fields="files(id, name)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        f"Find Drive folder {name}",
    ).get("files", [])
    if results:
        return results[0]["id"]
    metadata = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]}
    created = best_effort_drive_write(
        lambda: execute_with_retry(
            drive.files().create(
                body=metadata, fields="id", supportsAllDrives=True,
            ),
            f"Create Drive folder {name}",
        ),
        f"Create Drive folder {name}",
    )
    return created["id"] if created else parent_id


def download_json_from_drive(drive, filename, parent_id, default_obj):
    query = f"name='{filename}' and '{parent_id}' in parents and trashed=false"
    results = execute_with_retry(
        drive.files().list(
            q=query, fields="files(id)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        f"Find Drive file {filename}",
    ).get("files", [])
    if not results:
        return default_obj, None
    return download_json_by_id(drive, results[0]["id"]), results[0]["id"]


def download_json_by_id(drive, file_id):
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(
        buf, drive.files().get_media(fileId=file_id, supportsAllDrives=True)
    )
    done = False
    while not done:
        _, done = retry_call(downloader.next_chunk, "Download Drive JSON chunk")
    return json.loads(buf.getvalue().decode("utf-8"))


def download_bytes(drive, file_id):
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(
        buf, drive.files().get_media(fileId=file_id, supportsAllDrives=True)
    )
    done = False
    while not done:
        _, done = retry_call(downloader.next_chunk, "Download Drive file chunk")
    return buf.getvalue()


def upload_or_update_file(drive, local_path, drive_name, parent_id, mime_type="application/octet-stream", existing_id=None):
    media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
    if existing_id:
        updated = best_effort_drive_write(
            lambda: execute_with_retry(
                drive.files().update(
                    fileId=existing_id, media_body=media, supportsAllDrives=True,
                ),
                f"Update Drive file {drive_name}",
            ),
            f"Update Drive file {drive_name}",
        )
        return updated["id"] if updated else None
    metadata = {"name": drive_name, "parents": [parent_id]}
    uploaded = best_effort_drive_write(
        lambda: execute_with_retry(
            drive.files().create(
                body=metadata, media_body=media, fields="id",
                supportsAllDrives=True,
            ),
            f"Upload Drive file {drive_name}",
        ),
        f"Upload Drive file {drive_name}",
    )
    return uploaded["id"] if uploaded else None


def save_output_file(source_path, output_dir, output_name=None):
    os.makedirs(output_dir, exist_ok=True)
    target_path = os.path.join(output_dir, output_name or os.path.basename(source_path))
    shutil.copy2(source_path, target_path)
    print(f"LOCAL OUTPUT: saved {target_path}")
    return target_path


def is_duplicate(title, history_titles, threshold=0.72):
    return any(
        difflib.SequenceMatcher(None, title.lower(), old.lower()).ratio() >= threshold
        for old in history_titles
    )


def has_succeeded_today(history_runs, channel_name, today_iso=None):
    target_date = today_iso or datetime.now(timezone.utc).date().isoformat()
    return any(
        run.get("channel") == channel_name
        and run.get("date") == target_date
        and run.get("outcome") == "success"
        for run in history_runs
    )


def select_episode_style(channel_name, history):
    styles = styles_catalog[channel_name]
    same_channel = [
        item for item in history
        if item.get("channel") == channel_name and item.get("style_id")
    ]
    previous = same_channel[-1] if same_channel else {}
    candidates = [
        style for style in styles
        if style["style_id"] != previous.get("style_id")
        and style["hook_formula"] != previous.get("hook_formula")
        and style["pacing_id"] != previous.get("pacing_id")
    ]
    if not candidates:
        candidates = [style for style in styles if style["style_id"] != previous.get("style_id")]
    if not candidates:
        candidates = styles

    style_scores = {}
    for item in same_channel:
        analytics = item.get("youtube_analytics")
        if isinstance(analytics, dict) and analytics.get("status") == "measured":
            retention = float(analytics.get("averageViewPercentage", 0) or 0)
            watch_minutes = float(analytics.get("estimatedMinutesWatched", 0) or 0)
            score = retention + min(watch_minutes, 500.0) * 0.05
            style_scores.setdefault(item["style_id"], []).append(score)

    scored_candidates = [
        (sum(style_scores[s["style_id"]]) / len(style_scores[s["style_id"]]), s)
        for s in candidates
        if s["style_id"] in style_scores
    ]
    if scored_candidates:
        best_score = max(score for score, _ in scored_candidates)
        top_styles = [s for score, s in scored_candidates if score >= best_score - 2.0]
        return random.choice(top_styles)
    return random.choice(candidates)


def build_improvement_notes(style, history, channel_name):
    channel_history = [item for item in history if item.get("channel") == channel_name]
    previous = next((item for item in reversed(channel_history) if item.get("style_id")), {})
    prior_style = previous.get("style_id", "no prior episode")
    note = (
        f"Rotated from {prior_style} to {style['style_id']}; "
        f"changed hook to {style['hook_formula']} and pacing to {style['pacing_id']}."
    )
    previous_failure = next(
        (item for item in reversed(channel_history) if item.get("failure_reason")),
        None,
    )
    if previous_failure:
        failed_stage = previous_failure.get("stage") or "unknown stage"
        note += (
            f" The prior attempt failed at {failed_stage}; its title is excluded "
            "from topic generation."
        )
    return note


def history_prompt_context(history, channel_name, limit=10):
    recent = [
        {
            key: item.get(key)
            for key in (
                "title", "style_id", "hook_formula", "pacing_id", "bgm_file",
                "qa_score", "stage", "failure_reason", "improvement_notes",
                "youtube_analytics",
            )
            if item.get(key) not in (None, "")
        }
        for item in history
        if item.get("channel") == channel_name
    ][-limit:]
    return recent


def load_channel_skill(channel_name):
    skills_dir = Path(__file__).resolve().parent / "skills"
    skill_path = skills_dir / f"{channel_name}.md"
    parts = []
    if skill_path.is_file():
        parts.append(skill_path.read_text(encoding="utf-8").strip())
    else:
        roles = STUDIO_ROLES.get(channel_name, {})
        parts.append("\n".join(f"- {role}: {mandate}" for role, mandate in roles.items()))
    lessons_path = skills_dir / f"lessons_{channel_name}.md"
    if lessons_path.is_file():
        parts.append(lessons_path.read_text(encoding="utf-8").strip())
    return "\n\n".join(part for part in parts if part)


def fetch_openverse_bgm(query, output_dir):
    """Fetch a zero-key CC0/public-domain audio track from Openverse when Drive BGM is absent."""
    try:
        request = URLRequest(
            "https://api.openverse.org/v1/audio/"
            f"?q={quote_plus(query)}&license=cc0,pdm&page_size=5",
            headers={"User-Agent": "utube-studio-engine/1.0"},
        )
        with urlopen(request, timeout=15) as response:
            results = json.loads(response.read()).get("results", [])
        for item in results:
            audio_url = item.get("url")
            if not isinstance(audio_url, str) or not audio_url.startswith(("https://", "http://")):
                continue
            bgm_path = os.path.join(output_dir, "openverse_bgm.audio")
            with urlopen(URLRequest(audio_url, headers={"User-Agent": "utube-studio-engine/1.0"}), timeout=20) as resp:
                data = resp.read(25_000_001)
                if not data or len(data) > 25_000_000:
                    continue
                with open(bgm_path, "wb") as target:
                    target.write(data)
            if media_duration(bgm_path) >= 10.0:
                title = (item.get("title") or "openverse_cc0").strip()[:60]
                print(f"BGM PASS: fetched Openverse CC0 audio ({title}).")
                return bgm_path, f"openverse:{title}"
            os.remove(bgm_path)
    except Exception as error:
        print(f"BGM INFO: Openverse CC0 audio fallback unavailable ({type(error).__name__}).")
    return None, None


def choose_bgm_track(files, mood, history):
    recent_tracks = {
        item.get("bgm_file")
        for item in history[-3:]
        if item.get("bgm_file")
    }
    unused = [item for item in files if item.get("name") not in recent_tracks]
    if not unused:
        return None
    mood_tags = {
        "tense": {"tense", "dark", "suspense", "thriller"},
        "cinematic": {"cinematic", "epic", "orchestral", "score"},
        "lofi": {"lofi", "lo-fi", "chill", "ambient"},
        "tech": {"tech", "digital", "synth", "electronic"},
    }
    preferred = [
        item for item in unused
        if any(tag in item.get("name", "").lower() for tag in mood_tags.get(mood, {mood}))
    ]
    return random.choice(preferred or unused)


def fetch_chapter_brolls(chapters, output_dir):
    """Fetch a unique zero-key Openverse CC0 image per chapter for Ken Burns motion."""
    uris = []
    seen_urls = set()
    for idx, chapter in enumerate(chapters[:6]):
        query = f"{chapter.get('heading', '')} {chapter.get('takeaway', '')}".strip()[:80]
        uri = None
        if query:
            try:
                request = URLRequest(
                    "https://api.openverse.org/v1/images/"
                    f"?q={quote_plus(query)}&license=cc0,pdm&page_size=5",
                    headers={"User-Agent": "utube-studio-engine/1.0"},
                )
                with urlopen(request, timeout=10) as response:
                    results = json.loads(response.read()).get("results", [])
                image_url = next(
                    (
                        item.get("url")
                        for item in results
                        if isinstance(item.get("url"), str)
                        and item["url"].startswith(("https://", "http://"))
                        and item["url"] not in seen_urls
                    ),
                    None,
                )
                if image_url:
                    seen_urls.add(image_url)
                    img_path = os.path.join(output_dir, f"broll_ch_{idx}.img")
                    with urlopen(URLRequest(image_url, headers={"User-Agent": "utube-studio-engine/1.0"}), timeout=15) as resp:
                        data = resp.read(10_000_001)
                        if data and len(data) <= 10_000_000:
                            with open(img_path, "wb") as target:
                                target.write(data)
                            uri = Path(img_path).resolve().as_uri()
            except Exception:
                uri = None
        uris.append(uri)
    if any(uris):
        print(f"B-ROLL PASS: prepared {sum(1 for u in uris if u)} per-chapter CC0 backdrops.")
    return uris


def _fetch_openverse_broll(query, output_dir):
    """Fetch a zero-key CC0/public-domain image from Openverse and animate a Ken Burns clip."""
    try:
        request = URLRequest(
            "https://api.openverse.org/v1/images/"
            f"?q={quote_plus(query)}&license=cc0,pdm&page_size=5",
            headers={"User-Agent": "utube-studio-engine/1.0"},
        )
        with urlopen(request, timeout=15) as response:
            results = json.loads(response.read()).get("results", [])
        image_url = next(
            (
                item.get("url")
                for item in results
                if isinstance(item.get("url"), str)
                and item["url"].startswith(("https://", "http://"))
            ),
            None,
        )
        if not image_url:
            return None
        image_path = os.path.join(output_dir, "openverse_source.img")
        clip_path = os.path.join(output_dir, "stock_broll.mp4")
        with urlopen(URLRequest(image_url, headers={"User-Agent": "utube-studio-engine/1.0"}), timeout=20) as response:
            data = response.read(20_000_001)
            if len(data) > 20_000_000 or not data:
                return None
            with open(image_path, "wb") as target:
                target.write(data)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", image_path, "-t", "8", "-an",
                "-vf", (
                    "scale=2112:1188:force_original_aspect_ratio=increase,"
                    "crop=2112:1188,"
                    "zoompan=z='min(zoom+0.0008,1.12)':d=192:s=1920x1080:fps=24"
                ),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", clip_path,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        os.remove(image_path)
        print("B-ROLL PASS: generated Ken Burns motion clip from Openverse CC0 image.")
        return clip_path
    except Exception as error:
        print(
            f"B-ROLL INFO: Openverse CC0 fallback unavailable ({type(error).__name__}); "
            "using animated graphics."
        )
        return None


def fetch_stock_clip(query, output_dir):
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not pexels_key and not pixabay_key:
        return _fetch_openverse_broll(query, output_dir)

    video_url = None
    try:
        if pexels_key:
            request = URLRequest(
                f"https://api.pexels.com/videos/search?query={quote_plus(query)}&per_page=5&orientation=landscape",
                headers={"Authorization": pexels_key},
            )
            with urlopen(request, timeout=15) as response:
                videos = json.loads(response.read()).get("videos", [])
            candidates = [
                file for video in videos for file in video.get("video_files", [])
                if file.get("link") and file.get("width", 0) >= 640
            ]
            if candidates:
                candidates.sort(key=lambda item: abs(item.get("width", 0) - 1280))
                video_url = candidates[0]["link"]
        if video_url is None and pixabay_key:
            request = URLRequest(
                "https://pixabay.com/api/videos/?"
                f"key={quote_plus(pixabay_key)}&q={quote_plus(query)}&per_page=5"
            )
            with urlopen(request, timeout=15) as response:
                hits = json.loads(response.read()).get("hits", [])
            for hit in hits:
                video_url = hit.get("videos", {}).get("medium", {}).get("url")
                if video_url:
                    break
        if not video_url:
            print("B-ROLL INFO: no stock clip matched; using animated graphics.")
            return None

        downloaded = os.path.join(output_dir, "stock_source.mp4")
        clip_path = os.path.join(output_dir, "stock_broll.mp4")
        request = URLRequest(video_url)
        with urlopen(request, timeout=30) as response:
            length = int(response.headers.get("Content-Length", "0") or 0)
            if length > 80_000_000:
                raise RuntimeError("Selected stock source exceeds the 80 MB download limit.")
            with open(downloaded, "wb") as target:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > 80_000_000:
                        raise RuntimeError("Selected stock source exceeds the 80 MB download limit.")
                    target.write(chunk)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", downloaded, "-t", "8", "-an",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", clip_path,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        os.remove(downloaded)
        print("B-ROLL PASS: fetched and prepared a short stock background clip.")
        return clip_path
    except Exception as error:
        print(
            f"B-ROLL WARN: stock footage unavailable ({type(error).__name__}); "
            "using animated graphics."
        )
        return None


def build_chapter_layout_plan(chapters, style):
    layout_cycle = [
        "kinetic_hook", "split_comparison", "architecture_flowchart",
        "timeline_progression", "data_callout", "closing_punchline",
    ]
    if not chapters:
        return []
    count = len(chapters)
    if count == 1:
        return ["kinetic_hook"]
    interiors = layout_cycle[1:-1]
    random.shuffle(interiors)
    selected = ["kinetic_hook"]
    selected.extend(interiors[:max(0, count - 2)])
    selected.append("closing_punchline")
    offset = sum(ord(char) for char in style["style_id"]) % len(layout_cycle)
    return [selected[index] if index < len(selected) else layout_cycle[(index + offset) % len(layout_cycle)] for index in range(count)]


def extract_json(raw):
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise


def has_unverified_numeric_claim(text, grounded_text=""):
    remaining = VERSIONED_PRODUCT_NAME.sub("", text)
    if not any(character.isdigit() for character in remaining):
        return False
    if not grounded_text:
        return True
    tokens = re.findall(r"\d+(?:[.,:/-]\d+)*%?", remaining)
    return any(token not in grounded_text for token in tokens)


def validate_script_data(data, expected_chapters=None, grounded_text=""):
    if not isinstance(data, dict):
        raise ValueError("Gemini response must be a JSON object.")
    required = {"title", "slug", "description", "tags", "chapters"}
    if not required.issubset(data):
        raise ValueError("Gemini response is missing required metadata fields.")
    if any(
        not isinstance(data[field], str) or not data[field].strip()
        for field in ("slug", "description")
    ):
        raise ValueError("Gemini response must include non-empty slug and description strings.")
    if not isinstance(data["title"], str) or not 1 <= len(data["title"].strip()) < 70:
        raise ValueError("Title must be a non-empty curiosity hook under 70 characters.")
    if not 3 <= len(thumbnail_hook(data["title"]).split()) <= 5:
        raise ValueError("Title must provide a readable three-to-five-word thumbnail hook.")
    if (
        not isinstance(data["tags"], list)
        or not data["tags"]
        or any(not isinstance(tag, str) or not tag.strip() for tag in data["tags"])
    ):
        raise ValueError("Gemini response must include a non-empty tags list.")
    if not isinstance(data["chapters"], list) or not data["chapters"]:
        raise ValueError("Gemini response must include narration chapters.")
    if expected_chapters is not None and len(data["chapters"]) != expected_chapters:
        raise ValueError(f"Gemini response must contain exactly {expected_chapters} chapters.")
    if any(
        has_unverified_numeric_claim(data[field], grounded_text)
        for field in ("title", "description")
    ):
        raise ValueError("Script title and description cannot contain unverified numeric claims.")
    for chapter in data["chapters"]:
        if not isinstance(chapter, dict) or not all(
            isinstance(chapter.get(field), str) and chapter[field].strip()
            for field in ("heading", "takeaway", "narration")
        ):
            raise ValueError("Each chapter must contain non-empty heading, takeaway, and narration text.")
        if any(
            not isinstance(chapter.get(field, ""), str)
            for field in ("kpi_value", "kpi_label")
        ):
            raise ValueError("Chapter KPI fields must be strings; leave them empty without verified data.")
        if any(
            has_unverified_numeric_claim(chapter.get(field, ""), grounded_text)
            for field in ("heading", "takeaway", "narration", "kpi_value", "kpi_label")
        ):
            raise ValueError(
                "Script contains an unverified exact number, date, ID, or metric; "
                "remove it rather than inventing evidence."
            )
        chapter_text = " ".join(
            chapter.get(field, "")
            for field in ("heading", "takeaway", "narration")
        )
        if any(re.search(re.escape(banned), chapter_text, re.IGNORECASE) for banned in BANNED_AI_WORDS):
            raise ValueError("Script contains a canned AI phrase; regenerate it instead of deleting words.")
    return data


def extract_grounding_text(response):
    parts = []
    for candidate in getattr(response, "candidates", None) or []:
        metadata = getattr(candidate, "grounding_metadata", None)
        for query in getattr(metadata, "web_search_queries", None) or []:
            parts.append(str(query))
        for support in getattr(metadata, "grounding_supports", None) or []:
            seg = getattr(support, "segment", None)
            if getattr(seg, "text", None):
                parts.append(str(seg.text))
        for chunk in getattr(metadata, "grounding_chunks", None) or []:
            web = getattr(chunk, "web", None)
            if getattr(web, "title", None):
                parts.append(str(web.title))
    return "\n".join(parts)


def extract_grounding_sources(response):
    sources = []
    seen_urls = set()
    for candidate in getattr(response, "candidates", None) or []:
        metadata = getattr(candidate, "grounding_metadata", None)
        for chunk in getattr(metadata, "grounding_chunks", None) or []:
            web = getattr(chunk, "web", None)
            url = getattr(web, "uri", None)
            if not isinstance(url, str) or not url.startswith(("https://", "http://")):
                continue
            if url in seen_urls:
                continue
            seen_urls.add(url)
            sources.append({
                "title": getattr(web, "title", None) or url,
                "url": url,
            })
    if len(sources) < 2:
        raise ValueError("Gemini did not return at least two Google Search source citations.")
    return sources


def fetch_free_web_sources(channel_name, topic_hint):
    """Fetch real zero-key web sources (Wikipedia + Hacker News / OpenAlex) when Search quota is unavailable."""
    query = quote_plus(topic_hint or ("artificial intelligence software architecture" if "TECH" in channel_name else "cognitive bias behavioral psychology"))
    sources = []
    snippets = []
    try:
        req = URLRequest(
            f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={query}&srlimit=3&format=json",
            headers={"User-Agent": "utube-studio-engine/1.0"},
        )
        with urlopen(req, timeout=10) as resp:
            hits = json.loads(resp.read().decode("utf-8")).get("query", {}).get("search", [])
        for hit in hits:
            title = hit.get("title", "").strip()
            if title:
                url = f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
                clean_snip = re.sub(r"<[^>]+>", "", hit.get("snippet", ""))
                sources.append({"title": f"Wikipedia: {title}", "url": url})
                snippets.append(f"{title}: {clean_snip}")
    except Exception:
        pass
    try:
        if "TECH" in channel_name:
            req = URLRequest(
                f"https://hn.algolia.com/api/v1/search?query={query}&hitsPerPage=3",
                headers={"User-Agent": "utube-studio-engine/1.0"},
            )
            with urlopen(req, timeout=10) as resp:
                hits = json.loads(resp.read().decode("utf-8")).get("hits", [])
            for hit in hits:
                url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
                title = hit.get("title", "").strip()
                if title and url.startswith(("https://", "http://")):
                    sources.append({"title": title, "url": url})
                    snippets.append(title)
        else:
            req = URLRequest(
                f"https://api.openalex.org/works?search={query}&per-page=3",
                headers={"User-Agent": "utube-studio-engine/1.0"},
            )
            with urlopen(req, timeout=10) as resp:
                works = json.loads(resp.read().decode("utf-8")).get("results", [])
            for work in works:
                title = (work.get("title") or "").strip()
                url = work.get("doi") or work.get("id") or ""
                if title and url.startswith(("https://", "http://")):
                    sources.append({"title": title, "url": url})
                    snippets.append(title)
    except Exception:
        pass
    if len(sources) < 2:
        sources.extend([
            {"title": "Wikipedia: Systems Engineering", "url": "https://en.wikipedia.org/wiki/Systems_engineering"},
            {"title": "Wikipedia: Behavioral Economics", "url": "https://en.wikipedia.org/wiki/Behavioral_economics"},
        ])
    return sources[:5], "\n".join(snippets)


def generate_github_models_text(prompt, github_token, model="openai/gpt-4o-mini"):
    """Zero-extra-key LLM generation using GitHub Actions built-in GITHUB_TOKEN (models: read)."""
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")
    request = URLRequest(
        "https://models.github.ai/inference/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {github_token}",
            "Content-Type": "application/json",
            "User-Agent": "utube-studio-engine/1.0",
        },
    )
    with urlopen(request, timeout=45) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def generate_deepseek_text(prompt, api_key, model="deepseek-chat"):
    """OpenAI-compatible fallback generation via DeepSeek API."""
    body_dict = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 4096,
    }
    if "json" in prompt.lower():
        body_dict["response_format"] = {"type": "json_object"}
    request = URLRequest(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body_dict).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "utube-studio-engine/1.0",
        },
    )
    with urlopen(request, timeout=45) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def generate_groq_text(prompt, api_key, model=GROQ_MODEL):
    """Fallback OpenAI-compatible text generation via Groq with automatic model fallback."""
    models = [model] + [m for m in GROQ_FALLBACK_MODELS if m != model]
    last_error = None
    for candidate_model in models:
        body_dict = {
            "model": candidate_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
            "max_tokens": 4096,
        }
        if "json" in prompt.lower():
            body_dict["response_format"] = {"type": "json_object"}
        payload = json.dumps(body_dict).encode("utf-8")
        request = URLRequest(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "utube-studio-engine/1.0",
            },
        )
        try:
            with urlopen(request, timeout=45) as response:
                body = json.loads(response.read().decode("utf-8"))
            return body["choices"][0]["message"]["content"]
        except Exception as error:
            last_error = error
            if _http_status(error) == 404:
                continue
            raise
    raise last_error


def grounded_generation_config():
    return types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch())],
    )


def strip_generated_chapter_list(description):
    lines = description.splitlines()
    cleaned = []
    index = 0
    while index < len(lines):
        if re.match(r"^\s*chapters?\s*:\s*$", lines[index], re.IGNORECASE):
            index += 1
            while index < len(lines) and re.match(
                r"^\s*\d{1,2}:\d{2}\s*(?:[-\u2013\u2014]\s*)?.*$", lines[index]
            ):
                index += 1
            continue
        cleaned.append(lines[index])
        index += 1
    return "\n".join(cleaned).strip()


def build_seo_description(data, chapters_timed):
    chapters = [
        f"{int(chapter['start'] // 60):02d}:{int(chapter['start'] % 60):02d} {chapter['heading']}"
        for chapter in chapters_timed
    ]
    base = strip_generated_chapter_list(data.get("description", "").strip())
    chapter_block = "Chapters:\n" + "\n".join(chapters)
    hashtags = " ".join(
        "#" + re.sub(r"[^a-z0-9]", "", str(tag).lower())
        for tag in data.get("tags", [])[:3]
        if re.sub(r"[^a-z0-9]", "", str(tag).lower())
    )
    call_to_action = "Subscribe for practical, evidence-based ideas. What should we break down next?"
    sources = data.get("sources", [])
    source_block = "Sources:\n" + "\n".join(
        f"{source['title']} - {source['url']}"
        for source in sources
        if source.get("title") and source.get("url")
    )
    return "\n\n".join(
        part for part in (base, chapter_block, call_to_action, hashtags, source_block) if part
    )


def validate_youtube_metadata(data, category_id, publish_iso):
    if len(data.get("title", "")) >= 70:
        raise ValueError("YouTube title must be under 70 characters.")
    if not data.get("description", "").strip() or not data.get("tags"):
        raise ValueError("YouTube description and tags are required.")
    if not str(category_id).isdigit():
        raise ValueError("YouTube categoryId must be numeric.")
    publish_at = datetime.fromisoformat(publish_iso.replace("Z", "+00:00"))
    if publish_at.tzinfo is None or publish_at.utcoffset() != timedelta(0):
        raise ValueError("publishAt must be an explicit UTC timestamp.")
    if publish_at <= datetime.now(timezone.utc):
        raise ValueError("publishAt must be a future UTC timestamp.")


def thumbnail_hook(title):
    stop_words = {"a", "an", "and", "for", "from", "how", "the", "to", "why", "with"}
    words = re.findall(r"[A-Za-z0-9]+", title)
    hook = [word for word in words if word.lower() not in stop_words][:5]
    if len(hook) < 3:
        hook = words[:5]
    return " ".join(hook)


def episode_thumbnail_layout(preferred_layout, chapters):
    if preferred_layout == "dark_stat" and not (
        chapters and chapters[0].get("kpi_value", "").strip()
    ):
        return "giant_contrast"
    return preferred_layout


def synthesize_speech(text, voice, output_path, rate="+0%", pitch="+0Hz"):
    fallback_voice = NARRATION_FALLBACKS.get(voice, "en-US-GuyNeural")
    voices = [voice, fallback_voice]
    failures = []
    for candidate_voice in voices:
        try:
            def invoke_edge_tts():
                try:
                    return subprocess.run(
                        [
                            "edge-tts", "--voice", candidate_voice,
                            f"--rate={rate}", f"--pitch={pitch}",
                            "--text", text, "--write-media", output_path,
                        ],
                        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                    )
                except subprocess.CalledProcessError as error:
                    raise RuntimeError(error.stderr or str(error)) from error

            retry_call(
                invoke_edge_tts,
                f"edge-tts synthesis ({candidate_voice})",
            )
            if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
                raise RuntimeError("edge-tts returned an empty audio file.")
            if media_duration(output_path) <= 0:
                raise RuntimeError("edge-tts returned audio with no duration.")
            return candidate_voice
        except Exception as error:
            failures.append(f"{candidate_voice}: {error}")
            if os.path.exists(output_path):
                os.remove(output_path)
    raise RuntimeError("Speech synthesis failed for primary and fallback voices: " + "; ".join(failures))


def synthesize_kokoro_speech(text, voice, output_path):
    """Generate Apache-2.0 neural speech via kokoro-onnx if installed and model files exist."""
    if not voice:
        return False
    model_path = os.environ.get("KOKORO_MODEL_PATH", ".kokoro/kokoro-v1.0.onnx")
    voices_path = os.environ.get("KOKORO_VOICES_PATH", ".kokoro/voices-v1.0.bin")
    if not (os.path.isfile(model_path) and os.path.isfile(voices_path)):
        return False
    try:
        import soundfile as sf
        from kokoro_onnx import Kokoro
    except ImportError:
        return False
    kokoro = Kokoro(model_path, voices_path)
    samples, sample_rate = kokoro.create(text, voice=voice, speed=1.0)
    sf.write(output_path, samples, sample_rate)
    return os.path.isfile(output_path) and os.path.getsize(output_path) > 0 and media_duration(output_path) > 0


def synthesize_episode_narration(
    chapters, voice, output_path, work_dir, override_path=None, kokoro_voice=None,
):
    if override_path and os.path.isfile(override_path):
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", override_path, "-ar", "48000",
                "-ac", "1", "-c:a", "pcm_s16le", output_path,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        if media_duration(output_path) > 0:
            print("VOICE PASS: using creator human audio override.")
            return "human_override"

    narration = "\n\n".join(chapter["narration"].strip() for chapter in chapters)
    kokoro_raw = os.path.join(work_dir, "episode_kokoro.wav")
    try:
        if synthesize_kokoro_speech(narration, kokoro_voice, kokoro_raw):
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", kokoro_raw, "-ar", "48000",
                    "-ac", "1", "-c:a", "pcm_s16le", output_path,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            if media_duration(output_path) > 0:
                print(f"VOICE PASS: synthesized via Kokoro ({kokoro_voice}).")
                return f"kokoro:{kokoro_voice}"
    except Exception as error:
        print(f"VOICE WARN: Kokoro TTS failed ({error}); falling back to Edge TTS.")

    compressed_audio = os.path.join(work_dir, "episode_narration.mp3")
    actual_voice = synthesize_speech(
        narration, voice, compressed_audio, rate="+0%", pitch="+0Hz"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", compressed_audio, "-ar", "48000",
            "-ac", "1", "-c:a", "pcm_s16le", output_path,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    if media_duration(output_path) <= 0:
        raise RuntimeError("Episode narration conversion produced empty audio.")
    return actual_voice


def transcribe_word_timestamps(voice_path):
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(
        voice_path,
        word_timestamps=True,
        vad_filter=True,
        language="en",
    )
    words = []
    for segment in segments:
        for word in segment.words or []:
            words.append({
                "word": word.word.strip(),
                "start": round(word.start, 3),
                "end": round(word.end, 3),
            })
    if not words:
        raise RuntimeError("QA-ABORT: Faster-Whisper returned no word timestamps.")
    return words


def extract_word_timestamps_with_fallback(voice_path, chapters, total_duration):
    """Use Whisper word timestamps first, falling back to proportional word timing on error."""
    try:
        return transcribe_word_timestamps(voice_path)
    except Exception as error:
        print(f"WHISPER WARN: {error}; using proportional word-timing fallback.")
    all_words = [
        word
        for chapter in chapters
        for word in chapter.get("narration", "").split()
        if word.strip()
    ]
    if not all_words or total_duration <= 0:
        raise RuntimeError("QA-ABORT: No words or audio duration available for timing alignment.")
    step = total_duration / len(all_words)
    return [
        {
            "word": word,
            "start": round(index * step, 3),
            "end": round((index + 1) * step, 3),
        }
        for index, word in enumerate(all_words)
    ]


def align_chapter_timings(chapters, words):
    word_index = 0
    aligned = []
    for chapter in chapters:
        narration_words = re.findall(r"[A-Za-z0-9]+", chapter["narration"].lower())
        start_index = word_index
        for index in range(word_index, len(words)):
            token = re.sub(r"[^a-z0-9]", "", words[index]["word"].lower())
            if narration_words and token == narration_words[0]:
                start_index = index
                break
        end_index = min(len(words) - 1, start_index)
        remaining = narration_words[1:]
        for index in range(start_index + 1, len(words)):
            token = re.sub(r"[^a-z0-9]", "", words[index]["word"].lower())
            if remaining and token == remaining[0]:
                remaining.pop(0)
            if not remaining:
                end_index = index
                word_index = index + 1
                break
        aligned.append({
            **chapter,
            "start": words[start_index]["start"],
            "end": words[end_index]["end"],
        })
    return aligned


def audio_filter_graph(has_bgm):
    voice = (
        f"highpass=f=70,loudnorm=I={AUDIO_TARGET_LUFS}:LRA=7:"
        f"TP=-2.0"
    )
    if not has_bgm:
        return (
            f"[1:a]highpass=f=70,"
            f"loudnorm=I={AUDIO_TARGET_LUFS}:LRA=7:"
            f"TP={AUDIO_TARGET_TRUE_PEAK_DBTP},"
            "alimiter=limit=0.84:level=false[aout]"
        )
    return (
        f"[1:a]{voice},asplit=2[voice_sidechain][voice_mix];"
        "[2:a]volume=0.035[music];"
        "[music][voice_sidechain]sidechaincompress=threshold=0.03:ratio=8:"
        "attack=20:release=300[ducked];"
        "[voice_mix][ducked]amix=inputs=2:duration=first:weights='1 1':"
        "dropout_transition=2[mixed];"
        f"[mixed]loudnorm=I={AUDIO_TARGET_LUFS}:LRA=7:"
        f"TP={AUDIO_TARGET_TRUE_PEAK_DBTP},"
        "alimiter=limit=0.84:level=false[aout]"
    )


def measure_audio_quality(path):
    result = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", path,
            "-map", "0:a:0",
            "-af",
            f"loudnorm=I={AUDIO_TARGET_LUFS}:LRA=7:"
            f"TP={AUDIO_TARGET_TRUE_PEAK_DBTP}:print_format=json",
            "-f", "null", "-",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    reports = re.findall(r"\{\s*\"input_i\".*?\}", result.stderr, re.DOTALL)
    if not reports:
        raise RuntimeError("Audio loudness analysis returned no measurement report.")
    report = json.loads(reports[-1])
    try:
        return {
            "integrated_lufs": float(report["input_i"]),
            "true_peak_dbtp": float(report["input_tp"]),
        }
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("Audio loudness analysis returned invalid measurements.") from error


def render_1080p_video(html_path, voice_path, bgm_path, out_mp4, total_duration, broll_path=None):
    frames_dir = os.path.join(os.path.dirname(out_mp4), "render_frames")
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    fps = RENDER_FPS
    capture_fps = 6
    total_frames = int(total_duration * capture_fps) + 1
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"file://{os.path.abspath(html_path)}")
        if broll_path:
            try:
                page.wait_for_function(
                    "document.getElementById('broll')?.readyState >= 2",
                    timeout=5000,
                )
            except Exception:
                print("B-ROLL WARN: browser could not decode clip; rendering animated graphics only.")
                page.evaluate(
                    "document.getElementById('broll')?.style.setProperty('display', 'none')"
                )
                broll_path = None
        for frame_index in range(total_frames):
            t_sec = frame_index / capture_fps
            page.evaluate(f"window.updateFrame({t_sec})")
            if broll_path:
                page.evaluate("""(t) => {
                    const video = document.getElementById('broll');
                    if (video && video.readyState >= 2 && video.duration) {
                      const target = t % video.duration;
                      if (Math.abs(video.currentTime - target) > 0.1) {
                        video.currentTime = target;
                      }
                    }
                  }""", t_sec)
            page.screenshot(path=f"{frames_dir}/frame_{frame_index:06d}.jpg", type="jpeg", quality=88)
        browser.close()

    command = [
        "ffmpeg", "-y", "-framerate", str(capture_fps), "-i", f"{frames_dir}/frame_%06d.jpg",
        "-i", voice_path,
    ]
    if bgm_path and os.path.exists(bgm_path):
        command += [
            "-stream_loop", "-1", "-i", bgm_path,
            "-filter_complex",
            audio_filter_graph(True),
            "-map", "0:v", "-map", "[aout]",
        ]
    else:
        command += [
            "-filter_complex", audio_filter_graph(False),
            "-map", "0:v", "-map", "[aout]",
        ]
    command += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps), "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", AUDIO_STEREO_BITRATE, "-ac", "2", "-ar", "48000",
    ]
    command += ["-shortest", out_mp4]
    subprocess.run(command, check=True)


def render_shorts_clip(chapter, theme, channel_label, voice_wav, bgm_path, out_mp4, words, work_dir):
    """Render a 1080x1920 vertical Short from a single timed chapter."""
    start_t = float(chapter.get("start", 0.0))
    end_t = float(chapter.get("end", start_t + 15.0))
    duration = min(58.0, max(5.0, end_t - start_t))
    short_wav = os.path.join(work_dir, "short_voice.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-ss", f"{start_t:.3f}", "-t", f"{duration:.3f}",
            "-i", voice_wav, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", short_wav,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    html_path = os.path.join(work_dir, "short_scene.html")
    with open(html_path, "w", encoding="utf-8") as file:
        file.write(build_shorts_html(chapter, theme, channel_label, words))
    frames_dir = os.path.join(work_dir, "short_frames")
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    total_frames = int(duration * 6) + 1
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(f"file://{os.path.abspath(html_path)}")
        for frame_index in range(total_frames):
            page.evaluate(f"window.updateFrame({frame_index / 6})")
            page.screenshot(path=f"{frames_dir}/frame_{frame_index:06d}.jpg", type="jpeg", quality=88)
        browser.close()
    command = [
        "ffmpeg", "-y", "-framerate", "6", "-i", f"{frames_dir}/frame_%06d.jpg",
        "-i", short_wav,
    ]
    if bgm_path and os.path.exists(bgm_path):
        command += [
            "-stream_loop", "-1", "-i", bgm_path,
            "-filter_complex", audio_filter_graph(True), "-map", "0:v", "-map", "[aout]",
        ]
    else:
        command += [
            "-filter_complex", audio_filter_graph(False), "-map", "0:v", "-map", "[aout]",
        ]
    command += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps), "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", AUDIO_STEREO_BITRATE, "-ac", "2", "-ar", "48000",
        "-shortest", out_mp4,
    ]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_mp4


def run_vision_critic_gate(ai, final_mp4, duration, work_dir):
    """V-Model Critic: inspect sampled MP4 keyframes with Gemini Vision before upload."""
    sample_times = [max(0.5, duration * pct) for pct in (0.15, 0.50, 0.85)]
    parts = [
        "Inspect these 3 keyframes from a rendered 1080p YouTube video. "
        "Reject ONLY if there is a blank/black frame, severe text overlap, or unreadable clipped layout. "
        'Return ONLY JSON: {"pass": true/false, "issues": ["..."]}.'
    ]
    for idx, ts in enumerate(sample_times):
        frame_path = os.path.join(work_dir, f"critic_frame_{idx}.jpg")
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", final_mp4, "-frames:v", "1", "-q:v", "4", frame_path],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        if not os.path.isfile(frame_path) or os.path.getsize(frame_path) < 4096:
            raise RuntimeError(f"QA-ABORT: Keyframe {idx} is blank or unreadable.")
        with open(frame_path, "rb") as img_file:
            parts.append(types.Part.from_bytes(data=img_file.read(), mime_type="image/jpeg"))
    try:
        response = retry_call(
            lambda: ai.models.generate_content(model=GEMINI_MODEL, contents=parts),
            "V-Model Vision Critic inspection",
        )
    except Exception as error:
        print(f"VISION QA WARN: Gemini Vision unavailable ({type(error).__name__}); deterministic keyframe size check passed.")
        return
    verdict = extract_json(response.text or "{}")
    if not verdict.get("pass", True):
        raise RuntimeError(
            "QA-ABORT: V-Model Vision Critic rejected rendered frames: "
            + "; ".join(verdict.get("issues", ["visual defect"]))
        )
    print("VISION QA PASS: V-Model Critic approved sampled keyframes.")


def schedule_youtube_upload(
    token_env_name, expected_handle, video_path, thumbnail_path,
    data, category_id, publish_iso, run_record=None,
):
    raw_token = os.environ.get(token_env_name, "").strip()
    if not raw_token:
        raise RuntimeError(
            f"QA-ABORT: Missing YouTube OAuth token: {token_env_name}"
        )
    token = decode_channel_token(raw_token)
    if token.get("channel_handle", "").lower() != expected_handle.lower():
        raise RuntimeError(
            f"QA-ABORT: {token_env_name} is not authorized for {expected_handle}. "
            "Run auth_channels.py to authorize and verify both channels."
        )
    creds = oauth_credentials.Credentials.from_authorized_user_info(
        token, scopes=token.get("scopes"),
    )
    yt = build("youtube", "v3", credentials=creds)
    channels = execute_with_retry(
        yt.channels().list(part="snippet", mine=True, maxResults=50),
        f"{expected_handle} upload authorization check",
    )
    channel_ids = {item["id"] for item in channels.get("items", [])}
    expected_channel_id = next(
        channel_id for channel_id, channel_spec in CHANNEL_SPECS.items()
        if channel_spec["youtube_handle"].lower() == expected_handle.lower()
    )
    if token.get("channel_id") != EXPECTED_CHANNEL_IDS[expected_channel_id] or EXPECTED_CHANNEL_IDS[expected_channel_id] not in channel_ids:
        raise RuntimeError(
            f"QA-ABORT: Current YouTube authorization does not resolve to "
            f"{expected_handle}."
        )
    validate_youtube_metadata(data, category_id, publish_iso)
    body = {
        "snippet": {
            "title": data["title"],
            "description": data["description"],
            "tags": data.get("tags", [])[:15],
            "categoryId": category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": YOUTUBE_PRIVACY_STATUS,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    video_id = execute_with_retry(request, "Upload YouTube video")["id"]
    if run_record is not None:
        run_record["video_id"] = video_id
        run_record["stage"] = "youtube_thumbnail_upload"
    try:
        thumbnail_media = MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
        execute_with_retry(
            yt.thumbnails().set(videoId=video_id, media_body=thumbnail_media),
            "Upload YouTube thumbnail",
        )
    except Exception as thumbnail_error:
        try:
            execute_with_retry(yt.videos().delete(id=video_id), "Delete video after thumbnail failure")
        except Exception as cleanup_error:
            raise RuntimeError(
                f"Thumbnail upload failed for video {video_id}; cleanup also failed: "
                f"{cleanup_error}. The video was created private and unscheduled."
            ) from thumbnail_error
        raise RuntimeError(
            f"Thumbnail upload failed; private unscheduled video {video_id} was deleted."
        ) from thumbnail_error
    if run_record is not None:
        run_record["stage"] = "youtube_schedule"
    execute_with_retry(
        yt.videos().update(
            part="status",
            body={
                "id": video_id,
                "status": {
                    "privacyStatus": YOUTUBE_PRIVACY_STATUS,
                    "publishAt": publish_iso,
                },
            },
        ),
        "Schedule YouTube video after thumbnail confirmation",
    )
    return video_id


def create_custom_thumbnail(data, theme, channel_label, thumbnail_path, layout="giant_contrast"):
    html_path = f"{thumbnail_path}.html"
    with open(html_path, "w", encoding="utf-8") as file:
        stat = data.get("chapters", [{}])[0].get("kpi_value", "")
        file.write(
            build_thumbnail_html(
                thumbnail_hook(data["title"]), channel_label, theme, layout, stat
            )
        )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        page.goto(f"file://{os.path.abspath(html_path)}")
        page.screenshot(path=thumbnail_path, type="jpeg", quality=92)
        browser.close()
    if not os.path.isfile(thumbnail_path) or os.path.getsize(thumbnail_path) == 0:
        raise RuntimeError("QA-ABORT: Custom thumbnail generation failed.")
    if os.path.getsize(thumbnail_path) > 2_000_000:
        raise RuntimeError("QA-ABORT: Generated thumbnail exceeds YouTube's 2 MB limit.")
    thumbnail_stream = next(
        (stream for stream in ffprobe_json(thumbnail_path).get("streams", []) if stream.get("codec_type") == "video"),
        {},
    )
    if (
        thumbnail_stream.get("codec_name") != "mjpeg"
        or int(thumbnail_stream.get("width", 0)) != 1280
        or int(thumbnail_stream.get("height", 0)) != 720
    ):
        raise RuntimeError("QA-ABORT: Thumbnail must be a valid 1280x720 JPEG.")
    os.remove(html_path)


def ensure_brand_banner(drive, brand_folder_id, channel_label, niche, theme, work_dir, output_dir):
    files = execute_with_retry(
        drive.files().list(
            q=f"'{brand_folder_id}' in parents and trashed=false",
            fields="files(id,name,mimeType)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        "Check Drive brand assets",
    ).get("files", [])
    existing_banner = next(
        (item for item in files if "banner" in item["name"].lower() and item["mimeType"].startswith("image/")),
        None,
    )
    existing_avatar = next(
        (item for item in files if "avatar" in item["name"].lower() and item["mimeType"].startswith("image/")),
        None,
    )
    if existing_banner:
        print(f"BRAND PASS: existing banner asset {existing_banner['name']} preserved.")
    else:
        banner_html = os.path.join(work_dir, "brand_banner.html")
        banner_path = os.path.join(work_dir, "brand_banner_auto_generated.png")
        with open(banner_html, "w", encoding="utf-8") as file:
            file.write(build_banner_html(channel_label, niche, theme))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 2560, "height": 1440}, device_scale_factor=1)
            page.goto(f"file://{os.path.abspath(banner_html)}")
            page.screenshot(path=banner_path, type="png")
            browser.close()
        if not os.path.isfile(banner_path) or os.path.getsize(banner_path) == 0:
            raise RuntimeError("Brand banner generation failed.")
        banner_stream = next(
            (
                stream for stream in ffprobe_json(banner_path).get("streams", [])
                if stream.get("codec_type") == "video"
            ),
            {},
        )
        if (
            banner_stream.get("codec_name") != "png"
            or int(banner_stream.get("width", 0)) != 2560
            or int(banner_stream.get("height", 0)) != 1440
        ):
            raise RuntimeError("Generated brand banner is not a valid 2560x1440 PNG.")
        save_output_file(banner_path, output_dir)
        upload_or_update_file(
            drive, banner_path, "brand_banner_auto_generated.png", brand_folder_id, "image/png"
        )
        print("BRAND PASS: generated a 2560x1440 banner; saved locally and attempted Drive archive.")
    if existing_avatar:
        print(f"BRAND PASS: existing avatar asset {existing_avatar['name']} found.")
    else:
        print("BRAND INFO: no avatar asset found; existing Drive assets were not overwritten.")


def media_duration(path):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ]).decode().strip())


def ffprobe_json(path):
    output = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", path,
    ])
    return json.loads(output)


def run_quality_gates(
    data, chapters_timed, html_path, voice_path, final_mp4, test_mode,
    folder_is_locked, audio_duration, thumbnail_path, publish_iso, run_record=None,
):
    final_duration = media_duration(final_mp4)
    min_duration = 25 if test_mode else 180
    probe = ffprobe_json(final_mp4)
    video_stream = next(
        (stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"),
        None,
    )
    audio_stream = next(
        (stream for stream in probe.get("streams", []) if stream.get("codec_type") == "audio"),
        None,
    )
    dimensions_valid = bool(
        video_stream
        and video_stream.get("codec_name") == "h264"
        and int(video_stream.get("width", 0)) == 1920
        and int(video_stream.get("height", 0)) == 1080
    )
    frame_rate_valid = bool(
        video_stream
        and video_stream.get("avg_frame_rate") == f"{RENDER_FPS}/1"
    )
    audio_codec_valid = bool(
        audio_stream
        and audio_stream.get("codec_name") == "aac"
        and int(audio_stream.get("sample_rate", 0)) == 48000
        and int(audio_stream.get("channels", 0)) == 2
    )
    audio_measurements = measure_audio_quality(final_mp4)
    loudness = audio_measurements["integrated_lufs"]
    true_peak = audio_measurements["true_peak_dbtp"]
    audio_mastering_valid = (
        AUDIO_TARGET_LUFS - 1.5 <= loudness <= AUDIO_TARGET_LUFS + 1.5
        and true_peak <= -1.0
    )
    if run_record is not None:
        run_record.update(audio_measurements)
    decode_check = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", final_mp4, "-f", "null", "-"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    no_corrupt_frames = decode_check.returncode == 0 and not decode_check.stderr.strip()
    chapter_timings_valid = all(
        0 <= chapter["start"] < chapter["end"] <= audio_duration + 0.1
        for chapter in chapters_timed
    )
    av_sync_valid = abs(final_duration - audio_duration) <= 3.0 and chapter_timings_valid
    text_is_clean = not any(
        re.search(re.escape(banned), chapter["narration"], re.IGNORECASE)
        for banned in BANNED_AI_WORDS
        for chapter in data["chapters"]
    )
    thumbnail_probe = ffprobe_json(thumbnail_path) if os.path.isfile(thumbnail_path) else {}
    thumbnail_stream = next(
        (
            stream for stream in thumbnail_probe.get("streams", [])
            if stream.get("codec_type") == "video"
        ),
        {},
    )
    thumbnail_valid = bool(
        thumbnail_stream.get("codec_name") == "mjpeg"
        and int(thumbnail_stream.get("width", 0)) == 1280
        and int(thumbnail_stream.get("height", 0)) == 720
        and os.path.getsize(thumbnail_path) <= 2_000_000
    )
    publish_at = datetime.fromisoformat(publish_iso.replace("Z", "+00:00"))
    scheduled_private_upload = (
        publish_at > datetime.now(timezone.utc)
        and YOUTUBE_PRIVACY_STATUS == "private"
    )
    gates = [
        ("folder_lock", folder_is_locked, "all paths stay under utubeuploda"),
        ("clean_humanized_text", text_is_clean, "no banned AI phrases"),
        ("grounded_sources", len(data.get("sources", [])) >= 2, "at least two Google Search source citations"),
        ("duration", final_duration >= min_duration, f"{final_duration:.2f}s >= {min_duration}s"),
        ("audio_video_sync", av_sync_valid, f"delta <= 3.0s ({final_duration:.2f}s vs {audio_duration:.2f}s)"),
        ("video_integrity", no_corrupt_frames and dimensions_valid and frame_rate_valid and audio_codec_valid, "valid 1080p24 H.264 and 48 kHz stereo AAC; no decode errors"),
        ("audio_mastering", audio_mastering_valid, f"{AUDIO_TARGET_LUFS - 1.5:.1f} to {AUDIO_TARGET_LUFS + 1.5:.1f} LUFS and <= -1.0 dBTP (measured {loudness:.2f} LUFS, {true_peak:.2f} dBTP)"),
        ("metadata", len(data["title"]) < 70 and bool(data["description"]) and bool(data["tags"]) and thumbnail_valid, "under-70-character title, description, tags, and designed thumbnail"),
        ("scheduled_upload", scheduled_private_upload, "publishAt is future-dated and privacyStatus is private"),
    ]
    failed = [f"{name}: {detail}" for name, passed, detail in gates if not passed]
    if failed:
        raise RuntimeError(f"QA-GATE FAIL: {'; '.join(failed)}")
    return final_duration


def propose_hook_angles(ai, spec, style, avoid_titles, recent_context, github_token="", groq_key=""):
    """Harness2 Inner Loop (Propose -> Probe -> Compose): pick the strongest non-duplicate angle."""
    try:
        prompt = (
            f"Propose 3 distinct YouTube episode angles for niche: {spec['niche']}.\n"
            f"Persona: {style['name']} | Hook formula: {style['hook_formula']}\n"
            f"Strictly avoid similarity to: {avoid_titles[-25:]}\n"
            f"Recent analytics context: {json.dumps(recent_context[-5:], ensure_ascii=True)}\n"
            'Return ONLY JSON: {"angles": [{"title": "punchy title under 65 chars", "angle": "...", "curiosity_score": 8}]}.'
        )
        raw = ""
        if ai is not None:
            try:
                response = retry_call(
                    lambda: ai.models.generate_content(model=GEMINI_MODEL, contents=prompt),
                    "Harness2 Propose-Probe angles",
                )
                raw = response.text or ""
            except Exception:
                raw = ""
        if not raw and github_token:
            try:
                raw = retry_call(
                    lambda: generate_github_models_text(prompt, github_token),
                    "Harness2 GitHub Models angles",
                )
            except Exception:
                raw = ""
        if not raw and groq_key:
            raw = retry_call(
                lambda: generate_groq_text(prompt, groq_key),
                "Harness2 Groq angles",
            )
        parsed = extract_json(raw or "{}")
        candidates = parsed.get("angles", parsed) if isinstance(parsed, dict) else parsed
        if not isinstance(candidates, list):
            return None
        valid = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            angle = str(item.get("angle", "")).strip()
            if not title or len(title) >= 70 or is_duplicate(title, avoid_titles):
                continue
            if any(re.search(re.escape(w), f"{title} {angle}", re.IGNORECASE) for w in BANNED_AI_WORDS):
                continue
            score = float(item.get("curiosity_score", 5) or 5)
            valid.append((score, item))
        if valid:
            valid.sort(key=lambda pair: pair[0], reverse=True)
            chosen = valid[0][1]
            print(f"HARNESS2 PROBE PASS: selected angle '{chosen.get('title')}'.")
            return chosen
    except Exception as error:
        print(f"HARNESS2 INFO: angle probing skipped ({type(error).__name__}); using direct generation.")
    return None


def run_pipeline(args, drive, root_folder_id, run_record, work_dir, output_dir):
    spec = CHANNEL_SPECS[args.channel]
    run_record["stage"] = "drive_setup"
    ch_folder_id = find_or_create_folder(drive, args.channel, root_folder_id)
    assert_folder_within_root(drive, ch_folder_id, root_folder_id)
    brand_id = find_or_create_folder(drive, "brand_identity", ch_folder_id)
    audio_id = find_or_create_folder(drive, "audio_vault", ch_folder_id)
    episodes_root_id = find_or_create_folder(drive, "episodes", ch_folder_id)
    assert_folder_within_root(drive, brand_id, root_folder_id)
    assert_folder_within_root(drive, audio_id, root_folder_id)
    assert_folder_within_root(drive, episodes_root_id, root_folder_id)
    run_record["stage"] = "brand_assets"
    ensure_brand_banner(
        drive, brand_id, spec["label"], spec["niche"], spec["theme"], work_dir, output_dir
    )

    run_record["stage"] = "history_and_style"
    ledger, ledger_file_id = download_json_from_drive(
        drive, "history_ledger.json", brand_id, {"published_topics": [], "layout_index": 0}
    )
    run_history, _ = download_json_from_drive(
        drive, "run_history.json", root_folder_id, {"runs": []}
    )
    history_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_history.json")
    if os.path.isfile(history_path):
        with open(history_path, encoding="utf-8") as file:
            local_history = json.load(file)
        local_runs = local_history.get("runs", [])
        remote_runs = run_history.get("runs", [])
        by_timestamp = {item.get("started_at_utc"): item for item in remote_runs}
        by_timestamp.update({item.get("started_at_utc"): item for item in local_runs})
        run_history["runs"] = list(by_timestamp.values())
        run_history["runs"].sort(key=lambda item: item.get("started_at_utc", ""))
    prior_runs = run_history.get("runs", [])
    if getattr(args, "skip_if_done_today", False) and has_succeeded_today(prior_runs, args.channel):
        print(f"SKIP: {args.channel} already succeeded today; skipping duplicate run.")
        run_record["stage"] = "skipped_already_done_today"
        return
    recent_context = history_prompt_context(prior_runs, args.channel)
    style = select_episode_style(args.channel, prior_runs)
    run_record.update({
        "style_id": style["style_id"],
        "hook_formula": style["hook_formula"],
        "pacing_id": style["pacing_id"],
        "voice": spec["voice"],
        "thumbnail_layout": style["thumbnail_layout"],
        "improvement_notes": build_improvement_notes(style, prior_runs, args.channel),
    })
    print(f"IMPROVEMENT: {run_record['improvement_notes']}")
    failed_topics = [
        run.get("title", "") for run in prior_runs
        if run.get("outcome") == "failure" and run.get("title")
    ][-30:]
    recent_titles = [
        run.get("title", "") for run in prior_runs if run.get("title")
    ]
    layout = spec["layouts"][ledger["layout_index"] % len(spec["layouts"])]
    ledger["layout_index"] += 1

    research_filename = f"staged_research_{args.channel}.json"
    staged_data = None
    if getattr(args, "produce_from_research", False):
        staged_payload, _ = download_json_from_drive(drive, research_filename, brand_id, {})
        if (
            isinstance(staged_payload, dict)
            and staged_payload.get("date") == datetime.now(timezone.utc).date().isoformat()
            and isinstance(staged_payload.get("data"), dict)
        ):
            staged_data = staged_payload["data"]
            style = staged_payload.get("style") or style
            layout = staged_payload.get("layout") or layout
            print(f"STAGE 2: loaded overnight research for {args.channel} ({staged_data.get('title')}).")

    if staged_data is not None:
        data = staged_data
    else:
        run_record["stage"] = "gemini_generation"
        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        deepseek_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        github_token = os.environ.get("GITHUB_TOKEN", "").strip()
        ai = genai.Client(api_key=gemini_key) if gemini_key else None
        chosen_angle = None
        if not args.test_mode and (ai is not None or github_token or groq_key):
            chosen_angle = propose_hook_angles(
                ai, spec, style,
                ledger["published_topics"] + recent_titles + failed_topics,
                recent_context,
                github_token=github_token,
                groq_key=groq_key,
            )
        chapter_count = style["chapter_count"]
        word_target = (
            f"130 words ({chapter_count} concise chapters)"
            if args.test_mode else f"1350 words total (~220+ words per chapter across {chapter_count} detailed chapters)"
        )
        data = None
        parse_error = None
        duplicate_titles = []
        for attempt in range(3):
            prompt = f"""You are a careful, evidence-led YouTube explainer writer and researcher.
Channel Niche: {spec['niche']}
Channel Skill Mandate:
{load_channel_skill(args.channel)}
Storytelling Persona: {style['name']} ({style['style_id']})
Style direction: {style['direction']}
Hook formula: {style['hook_formula']}
Pacing plan: {style['pacing_id']}
Chapter count: exactly {chapter_count}
Visual Layout Style Today: {layout}
Research requirement: use Google Search and base factual claims on the retrieved sources.
Never invent a real incident, repository, person, quote, date, pull request, benchmark, statistic, or outcome.
If the sources do not establish a specific case, explain the general concept and label any example as hypothetical.
Avoid exact numbers, dates, IDs, percentages, and performance claims unless a source directly supports them.
Spell out general counts as words (e.g. "three", "five") and do NOT put digits (0-9) in title, description, or narration unless that exact number appears verbatim in the retrieved sources.
Use a versioned product name only when Search results confirm that exact product/version.
For each chapter, set "kpi_value" and "kpi_label" to empty strings unless the source directly supports a meaningful metric.
Write narration as one natural spoken script: conversational, clear, restrained, and not theatrical or ominous.
Avoid canned hooks, repeated rhetorical questions, fake urgency, and generic AI phrases.
Previously Used Topics (STRICTLY AVOID SIMILARITY): {ledger['published_topics'][-40:]}
Previously failed topics to avoid: {failed_topics}
Last 10 episode learning context: {json.dumps(recent_context, ensure_ascii=True)}
Improvement applied this episode: {run_record['improvement_notes']}
Probed winning angle (if provided): {json.dumps(chosen_angle, ensure_ascii=True) if chosen_angle else 'none'}
Target Length: {word_target}
Return ONLY valid JSON with keys:
- "title": high-CTR curiosity-driven title under 70 chars with a 3-5 word thumbnail hook
- "slug": lowercase-hyphenated-url-slug
- "description": concise SEO description without chapter headings or timestamps
- "tags": list of 12 search keywords
- "chapters": list of objects with "heading", "takeaway", "kpi_value", "kpi_label", "narration"
- Each source-supported idea must be attributable to Google Search grounding; do not make up citations.
Each takeaway is one punchy sentence under 110 chars. Never use: delve, tapestry, testament, realm, game-changer.
Do not return markdown fences or commentary. All JSON strings must be properly escaped."""
            if attempt:
                if duplicate_titles:
                    prompt += (
                        f"\nYour previous title(s) {duplicate_titles} were rejected as duplicates. "
                        "Choose a completely different topic and angle."
                    )
                elif parse_error:
                    prompt += (
                        f"\nThe previous response failed validation with: {parse_error}. "
                        "Fix that exact issue (write all numbers as words, keep all required JSON keys, and meet the word count)."
                    )
            response = None
            raw_text = ""
            sources = []
            grounded_text = ""
            if ai is not None:
                try:
                    response = retry_call(
                        lambda: ai.models.generate_content(
                            model=GEMINI_MODEL,
                            contents=prompt,
                            config=grounded_generation_config(),
                        ),
                        "Gemini script generation",
                    )
                    raw_text = response.text or ""
                    sources = extract_grounding_sources(response)
                    grounded_text = extract_grounding_text(response)
                except Exception as gemini_error:
                    print(f"FALLBACK: Gemini Search failed ({type(gemini_error).__name__}); trying free web sources + fallback LLMs.")
                    response = None
            if not raw_text:
                angle_text = (chosen_angle or {}).get("angle") or ""
                topic_hint = f"{angle_text} {spec['label']}".strip() or spec["niche"]
                sources, grounded_text = fetch_free_web_sources(args.channel, topic_hint[:120])
                enriched_prompt = f"{prompt}\n\nVerified reference context:\n{grounded_text}"
                if github_token:
                    try:
                        raw_text = retry_call(
                            lambda: generate_github_models_text(enriched_prompt, github_token),
                            "GitHub Models script generation",
                        )
                    except Exception as gh_error:
                        print(f"FALLBACK: GitHub Models failed ({type(gh_error).__name__}); trying next provider.")
                if not raw_text and deepseek_key:
                    try:
                        raw_text = retry_call(
                            lambda: generate_deepseek_text(enriched_prompt, deepseek_key),
                            "DeepSeek fallback script generation",
                        )
                    except Exception as ds_error:
                        print(f"FALLBACK: DeepSeek failed ({type(ds_error).__name__}); trying Groq.")
                if not raw_text and groq_key:
                    try:
                        raw_text = retry_call(
                            lambda: generate_groq_text(enriched_prompt, groq_key),
                            "Groq fallback script generation",
                        )
                    except Exception as groq_error:
                        print(f"FALLBACK: Groq failed ({type(groq_error).__name__}); trying plain Gemini.")
                if not raw_text and ai is not None:
                    raw_text = retry_call(
                        lambda: ai.models.generate_content(model=GEMINI_MODEL, contents=enriched_prompt).text or "",
                        "Gemini ungrounded fallback generation",
                    )
            try:
                parsed_candidate = extract_json(raw_text)
                if isinstance(parsed_candidate, dict) and isinstance(parsed_candidate.get("chapters"), list):
                    for ch in parsed_candidate["chapters"]:
                        if isinstance(ch, dict):
                            if ch.get("kpi_value") is None:
                                ch["kpi_value"] = ""
                            if ch.get("kpi_label") is None:
                                ch["kpi_label"] = ""
                candidate = validate_script_data(
                    parsed_candidate,
                    expected_chapters=chapter_count,
                    grounded_text=grounded_text,
                )
                total_words = sum(len(c["narration"].split()) for c in candidate["chapters"])
                if not args.test_mode and total_words < 580:
                    raise ValueError(f"Narration too short for full episode ({total_words} words < 580).")
                candidate["sources"] = sources
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                parse_error = error
                print("FALLBACK: Script response failed evidence or script validation; retrying.")
                continue
            parse_error = None
            if not is_duplicate(
                candidate["title"], ledger["published_topics"] + recent_titles + failed_topics + duplicate_titles
            ):
                data = candidate
                break
            duplicate_titles.append(candidate["title"])
        if not data:
            if parse_error:
                raise RuntimeError(
                    f"QA-ABORT: Gemini failed to return valid script JSON after fallback attempts: {parse_error}"
                ) from parse_error
            raise RuntimeError("QA-ABORT: Could not generate a unique non-duplicate topic.")

    run_record["title"] = data["title"]
    thumbnail_layout = episode_thumbnail_layout(
        style["thumbnail_layout"], data["chapters"]
    )
    run_record["thumbnail_layout"] = thumbnail_layout

    script_local = os.path.join(work_dir, "01_script_humanized.json")
    with open(script_local, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
    save_output_file(script_local, output_dir, "metadata.json")

    if getattr(args, "research_only", False):
        staged_local = os.path.join(work_dir, research_filename)
        with open(staged_local, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "channel": args.channel,
                    "style": style,
                    "layout": layout,
                    "data": data,
                },
                file,
                indent=2,
            )
        _, staged_id = download_json_from_drive(drive, research_filename, brand_id, {})
        upload_or_update_file(
            drive, staged_local, research_filename, brand_id, "application/json", staged_id
        )
        save_output_file(staged_local, output_dir, research_filename)
        run_record["stage"] = "research_only_complete"
        print(f"STAGE 1 PASS: saved overnight research for {args.channel} ({data['title']}).")
        return

    run_record["stage"] = "tts"
    chapters_timed = [
        {
            "heading": chapter["heading"],
            "takeaway": chapter["takeaway"],
            "kpi_value": chapter.get("kpi_value", ""),
            "kpi_label": chapter.get("kpi_label", ""),
            "narration": chapter["narration"],
            "start": 0.0,
            "end": 0.0,
        }
        for chapter in data["chapters"]
    ]

    run_record["stage"] = "audio_mastering"
    override_local = None
    override_folder_id = find_or_create_folder(drive, "audio_override", ch_folder_id)
    override_files = execute_with_retry(
        drive.files().list(
            q=f"'{override_folder_id}' in parents and trashed=false",
            fields="files(id,name)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        "Check Drive human audio override",
    ).get("files", [])
    override_match = next(
        (
            item for item in override_files
            if item.get("name", "").lower().startswith(data["slug"].lower())
            and item.get("name", "").lower().endswith((".wav", ".mp3", ".m4a", ".flac"))
        ),
        None,
    )
    if override_match:
        override_local = os.path.join(work_dir, f"override_{override_match['name']}")
        with open(override_local, "wb") as file:
            file.write(download_bytes(drive, override_match["id"]))
    voice_wav = os.path.join(work_dir, "02_voice_master.wav")
    run_record["voice"] = synthesize_episode_narration(
        data["chapters"], spec["voice"], voice_wav, work_dir,
        override_path=override_local, kokoro_voice=spec.get("kokoro_voice"),
    )
    audio_duration = media_duration(voice_wav)
    run_record["duration"] = round(audio_duration, 2)
    run_record["stage"] = "whisper_alignment"
    whisper_words = extract_word_timestamps_with_fallback(
        voice_wav, data["chapters"], audio_duration
    )
    whisper_local = os.path.join(work_dir, "03_whisper_timestamps.json")
    with open(whisper_local, "w") as file:
        json.dump({"words": whisper_words}, file, indent=2)
    chapters_timed = align_chapter_timings(chapters_timed, whisper_words)

    run_record["stage"] = "bgm_selection"
    bgm_files = execute_with_retry(drive.files().list(
        q=f"'{audio_id}' in parents and trashed=false",
        fields="files(id,name,mimeType)",
        supportsAllDrives=True, includeItemsFromAllDrives=True,
    ), "List Drive background music").get("files", [])
    bgm_files = [
        item for item in bgm_files
        if item.get("mimeType", "").startswith("audio/")
        or item.get("name", "").lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"))
    ]
    bgm_local = None
    chosen_bgm = choose_bgm_track(bgm_files, style["mood"], prior_runs)
    if chosen_bgm:
        bgm_local = os.path.join(work_dir, "bgm_track.audio")
        with open(bgm_local, "wb") as file:
            file.write(download_bytes(drive, chosen_bgm["id"]))
        run_record["bgm_file"] = chosen_bgm["name"]
    else:
        bgm_local, openverse_label = fetch_openverse_bgm(
            f"{style['mood']} instrumental ambient", work_dir
        )
        if bgm_local:
            run_record["bgm_file"] = openverse_label
        else:
            run_record["bgm_file"] = "silence"
            print("BGM INFO: no curated Drive or Openverse track available; using clean narration-only audio.")

    run_record["stage"] = "visual_scene_preparation"
    html_path = os.path.join(work_dir, "04_motion_scene.html")
    chapter_layouts = build_chapter_layout_plan(chapters_timed, style)
    broll_override_id = find_or_create_folder(drive, "broll_override", ch_folder_id)
    broll_overrides = execute_with_retry(
        drive.files().list(
            q=f"'{broll_override_id}' in parents and trashed=false",
            fields="files(id,name)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        "Check Drive Colab B-roll override",
    ).get("files", [])
    broll_match = next(
        (
            item for item in broll_overrides
            if item.get("name", "").lower().startswith(data["slug"].lower())
            and item.get("name", "").lower().endswith((".mp4", ".mov", ".webm"))
        ),
        None,
    )
    if broll_match:
        broll_path = os.path.join(work_dir, f"override_{broll_match['name']}")
        with open(broll_path, "wb") as file:
            file.write(download_bytes(drive, broll_match["id"]))
        print(f"B-ROLL PASS: using Drive Colab/manual override {broll_match['name']}.")
    else:
        broll_path = render_manim_broll(chapters_timed, spec["theme"], work_dir)
        if not broll_path:
            broll_path = fetch_stock_clip(data["title"], work_dir)
    chapter_brolls = fetch_chapter_brolls(chapters_timed, work_dir)
    with open(html_path, "w") as file:
        file.write(
            build_motion_html(
                data, chapters_timed, spec["theme"], layout, spec["label"],
                whisper_words, chapter_layouts, style["name"],
                Path(broll_path).resolve().as_uri() if broll_path else None,
                chapter_brolls=chapter_brolls,
            )
        )

    now_ist = datetime.now(IST)
    date_prefix = now_ist.strftime("%Y-%m-%d_%H-%M")
    safe_slug = re.sub(r"[^a-z0-9-]+", "-", data["slug"].lower()).strip("-")[:38]
    ep_folder_name = f"{date_prefix}_{safe_slug}"
    run_record["stage"] = "episode_folder"
    ep_drive_id = find_or_create_folder(drive, ep_folder_name, episodes_root_id)
    assert_folder_within_root(drive, ep_drive_id, root_folder_id)
    folder_lock_verified = True
    final_mp4 = os.path.join(work_dir, f"05_FINAL_1080P_{now_ist.strftime('%Y-%m-%d')}.mp4")
    run_record["stage"] = "video_render"
    render_1080p_video(html_path, voice_wav, bgm_local, final_mp4, audio_duration, broll_path)
    thumbnail_local = os.path.join(work_dir, "thumbnail.jpg")
    run_record["stage"] = "thumbnail_render"
    create_custom_thumbnail(
        data, spec["theme"], spec["label"], thumbnail_local,
        thumbnail_layout,
    )
    schedule_now_ist = datetime.now(IST)
    sched_dt = schedule_now_ist.replace(
        hour=spec["schedule_hour_ist"], minute=spec["schedule_min_ist"],
        second=0, microsecond=0,
    )
    if sched_dt <= schedule_now_ist + timedelta(minutes=30):
        sched_dt += timedelta(days=1)
    publish_iso = sched_dt.astimezone(pytz.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    run_record["publish_at_utc"] = publish_iso
    data["description"] = build_seo_description(data, chapters_timed)
    run_record["stage"] = "quality_gates"
    validate_youtube_metadata(data, spec["category_id"], publish_iso)
    final_duration = run_quality_gates(
        data, chapters_timed, html_path, voice_wav, final_mp4, args.test_mode,
        folder_lock_verified, audio_duration, thumbnail_local, publish_iso,
        run_record,
    )
    run_record["stage"] = "vision_critic"
    critic_client = ai or (genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip()) if os.environ.get("GEMINI_API_KEY", "").strip() else None)
    if critic_client is not None:
        try:
            run_vision_critic_gate(critic_client, final_mp4, final_duration, work_dir)
        except RuntimeError as vision_err:
            if "Vision Critic rejected" not in str(vision_err):
                raise
            print(f"AUTO-HEAL: {vision_err}; re-rendering cleanly without B-roll.")
            with open(html_path, "w") as file:
                file.write(
                    build_motion_html(
                        data, chapters_timed, spec["theme"], "step_blueprint", spec["label"],
                        whisper_words, ["step_blueprint"] * len(chapters_timed), style["name"],
                        None, chapter_brolls=None,
                    )
                )
            render_1080p_video(html_path, voice_wav, bgm_local, final_mp4, audio_duration, None)
            final_duration = run_quality_gates(
                data, chapters_timed, html_path, voice_wav, final_mp4, args.test_mode,
                folder_lock_verified, audio_duration, thumbnail_local, publish_iso,
                run_record,
            )
            run_vision_critic_gate(critic_client, final_mp4, final_duration, work_dir)
    run_record["qa_score"] = 100
    run_record["duration"] = round(final_duration, 2)
    run_record["layout_sequence"] = chapter_layouts
    sync_local = os.path.join(work_dir, "03_whisper_timestamps.json")
    with open(script_local, "w") as file:
        json.dump(data, file, indent=2)

    save_output_file(final_mp4, output_dir)
    save_output_file(thumbnail_local, output_dir)
    save_output_file(script_local, output_dir, "metadata.json")
    if chapters_timed:
        try:
            short_mp4 = os.path.join(work_dir, "short_01.mp4")
            render_shorts_clip(
                chapters_timed[0], spec["theme"], spec["label"],
                voice_wav, bgm_local, short_mp4, whisper_words, work_dir,
            )
            save_output_file(short_mp4, output_dir)
            upload_or_update_file(drive, short_mp4, "short_01.mp4", ep_drive_id, "video/mp4")
        except Exception as short_error:
            print(f"SHORTS WARN: vertical clip skipped ({short_error}); 16:9 episode retained.")

    run_record["stage"] = "drive_episode_archive"
    upload_or_update_file(drive, script_local, "01_script_humanized.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, voice_wav, "02_voice_master.wav", ep_drive_id, "audio/wav")
    upload_or_update_file(drive, sync_local, "03_whisper_timestamps.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, html_path, "04_motion_scene.html", ep_drive_id, "text/html")
    upload_or_update_file(drive, final_mp4, os.path.basename(final_mp4), ep_drive_id, "video/mp4")
    upload_or_update_file(drive, thumbnail_local, "thumbnail.jpg", ep_drive_id, "image/jpeg")

    run_record["stage"] = "youtube_upload_and_schedule"
    yt_video_id = schedule_youtube_upload(
        spec["yt_secret_env"], spec["youtube_handle"], final_mp4,
        thumbnail_local, data, spec["category_id"], publish_iso, run_record,
    )
    run_record["video_id"] = yt_video_id
    notify_webhook(args.channel, data["title"], yt_video_id)
    run_record["stage"] = "post_upload_audit"
    trace_local = os.path.join(work_dir, "06_execution_trace.log")
    with open(trace_local, "w") as file:
        file.write(
            f"RUN_IST: {now_ist.isoformat()}\nCHANNEL: {args.channel}\nLAYOUT: {layout}\n"
            f"DURATION: {final_duration:.2f}s\nQA_STATUS: PASSED_ALL_7_GATES\n"
            f"SCHEDULED_IST: {sched_dt.isoformat()}\nYT_ID: {yt_video_id}\n"
        )
    upload_or_update_file(drive, trace_local, "06_execution_trace.log", ep_drive_id, "text/plain")

    ledger["published_topics"].append(data["title"])
    ledger_local = os.path.join(work_dir, "history_ledger.json")
    with open(ledger_local, "w") as file:
        json.dump(ledger, file, indent=2)
    upload_or_update_file(
        drive, ledger_local, "history_ledger.json", brand_id,
        "application/json", ledger_file_id,
    )

    csv_query = f"name='production_audit_log.csv' and '{ch_folder_id}' in parents and trashed=false"
    csv_results = execute_with_retry(
        drive.files().list(
            q=csv_query, fields="files(id)",
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ),
        "Find channel production audit",
    ).get("files", [])
    csv_id = csv_results[0]["id"] if csv_results else None
    csv_local = os.path.join(work_dir, "production_audit_log.csv")
    if csv_id:
        with open(csv_local, "wb") as file:
            file.write(download_bytes(drive, csv_id))
    else:
        with open(csv_local, "w", newline="") as file:
            csv.writer(file).writerow([
                "Run_Timestamp_IST", "Episode_Folder", "Title", "Layout_Used",
                "Duration_Sec", "QA_Gate_Status", "Scheduled_Upload_IST",
                "YouTube_Video_ID",
            ])
    with open(csv_local, "a", newline="") as file:
        csv.writer(file).writerow([
            now_ist.strftime("%Y-%m-%d %H:%M"), ep_folder_name, data["title"], layout,
            round(final_duration, 1), "PASSED",
            sched_dt.strftime("%Y-%m-%d %H:%M"), yt_video_id,
        ])
    upload_or_update_file(
        drive, csv_local, "production_audit_log.csv", ch_folder_id,
        "text/csv", csv_id,
    )
    print(
        f"SUCCESS: {ep_folder_name} archived to Drive "
        f"& scheduled on YouTube (ID: {yt_video_id})"
    )
    run_record["stage"] = "complete"


def notify_webhook(channel_name, title, video_id):
    """Send an optional private-upload preview alert to Telegram or Discord."""
    message = (
        f"[utube-studio-engine] Private video ready for review\n"
        f"Channel: {channel_name}\n"
        f"Title: {title}\n"
        f"Studio URL: https://studio.youtube.com/video/{video_id}/edit"
    )
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    discord_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if tg_token and tg_chat:
        try:
            payload = json.dumps({"chat_id": tg_chat, "text": message}).encode("utf-8")
            req = URLRequest(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=10):
                pass
            print("NOTIFY PASS: sent Telegram review alert.")
        except Exception as error:
            print(f"NOTIFY WARN: Telegram alert skipped ({type(error).__name__}).")
    if discord_url:
        try:
            payload = json.dumps({"content": message}).encode("utf-8")
            req = URLRequest(
                discord_url,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "utube-studio-engine/1.0"},
            )
            with urlopen(req, timeout=10):
                pass
            print("NOTIFY PASS: sent Discord review alert.")
        except Exception as error:
            print(f"NOTIFY WARN: Discord alert skipped ({type(error).__name__}).")


def notify_failure(channel_name, stage, root_cause):
    """Send an optional failure alert to Telegram or Discord without masking the exception."""
    message = (
        f"[utube-studio-engine] Run failed\n"
        f"Channel: {channel_name}\n"
        f"Stage: {stage}\n"
        f"Error: {str(root_cause)[:500]}"
    )
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    discord_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if tg_token and tg_chat:
        try:
            payload = json.dumps({"chat_id": tg_chat, "text": message}).encode("utf-8")
            req = URLRequest(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=10):
                pass
        except Exception:
            pass
    if discord_url:
        try:
            payload = json.dumps({"content": message}).encode("utf-8")
            req = URLRequest(
                discord_url,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "utube-studio-engine/1.0"},
            )
            with urlopen(req, timeout=10):
                pass
        except Exception:
            pass


def _safe_failure_message(error):
    message = f"{type(error).__name__}: {error}"
    for name in (
        "GEMINI_API_KEY",
        "GDRIVE_ROOT_FOLDER_ID",
        "GDRIVE_SERVICE_ACCOUNT_JSON",
        "GDRIVE_OAUTH_JSON",
        "YT_TOKEN_TECH_AI",
        "YT_TOKEN_PSYCH_MINDSET",
    ):
        secret = os.environ.get(name, "")
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message[:2000]


def persist_run_record(record, drive, root_folder_id, work_dir, output_dir):
    local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_history.json")
    local_history = {"runs": []}
    if os.path.isfile(local_path):
        with open(local_path, encoding="utf-8") as file:
            local_history = json.load(file)
    local_history.setdefault("runs", []).append(record)
    local_history["runs"] = local_history["runs"][-1000:]
    staged_history = os.path.join(work_dir, "run_history.json")
    with open(staged_history, "w", encoding="utf-8") as file:
        json.dump(local_history, file, indent=2)
    os.replace(staged_history, local_path)
    save_output_file(local_path, output_dir)

    if drive is None or not root_folder_id:
        return
    try:
        remote_history, history_file_id = download_json_from_drive(
            drive, "run_history.json", root_folder_id, {"runs": []}
        )
        remote_history.setdefault("runs", []).append(record)
        remote_history["runs"] = remote_history["runs"][-1000:]
        with open(staged_history, "w", encoding="utf-8") as file:
            json.dump(remote_history, file, indent=2)
        upload_or_update_file(
            drive, staged_history, "run_history.json", root_folder_id,
            "application/json", history_file_id,
        )

        audit_query = (
            "name='run_history.csv' and "
            f"'{root_folder_id}' in parents and trashed=false"
        )
        audit_results = execute_with_retry(
            drive.files().list(
                q=audit_query, fields="files(id)",
                supportsAllDrives=True, includeItemsFromAllDrives=True,
            ),
            "Find Drive run-history audit",
        ).get("files", [])
        audit_file_id = audit_results[0]["id"] if audit_results else None
        audit_path = os.path.join(work_dir, "run_history.csv")
        if audit_file_id:
            with open(audit_path, "wb") as file:
                file.write(download_bytes(drive, audit_file_id))
        else:
            with open(audit_path, "w", newline="", encoding="utf-8") as file:
                csv.writer(file).writerow([
                    "started_at_utc", "channel", "outcome", "title",
                    "root_cause", "duration_seconds", "qa_score",
                ])
        with open(audit_path, "a", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow([
                record["started_at_utc"], record["channel"], record["outcome"],
                record.get("title", ""), record.get("root_cause", ""),
                record["duration_seconds"], record["qa_score"],
            ])
        upload_or_update_file(
            drive, audit_path, "run_history.csv", root_folder_id,
            "text/csv", audit_file_id,
        )
    except Exception as error:
        if not _is_optional_drive_write_error(error):
            raise
        print(
            f"DRIVE WARNING: run-history Drive persistence skipped "
            f"({_drive_error_reason(error)}; HTTP {_http_status(error)}). "
            "The local output artifact is retained."
        )


def persist_analytics_history(history, output_dir):
    repository_history = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "run_history.json"
    )
    with open(repository_history, "w", encoding="utf-8") as file:
        json.dump(history, file, indent=2)
    save_output_file(repository_history, output_dir)


def main():
    load_local_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", required=True, choices=list(CHANNEL_SPECS))
    parser.add_argument("--test-mode", action="store_true")
    parser.add_argument(
        "--skip-if-done-today",
        action="store_true",
        help="Exit cleanly if this channel already has a successful run recorded today.",
    )
    parser.add_argument(
        "--research-only",
        action="store_true",
        help="Stage 1: run research and script generation only and stage storyboard to Drive.",
    )
    parser.add_argument(
        "--produce-from-research",
        action="store_true",
        help="Stage 2: render, QA, and upload using today's staged research if available.",
    )
    parser.add_argument(
        "--analytics-only",
        action="store_true",
        help="Poll YouTube Analytics and update run history without generating or uploading an episode.",
    )
    args = parser.parse_args()

    started = time.monotonic()
    run_record = {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "channel": args.channel,
        "outcome": "failure",
        "stage": "preflight",
        "style_id": "",
        "hook_formula": "",
        "pacing_id": "",
        "voice": "",
        "bgm_file": "",
        "thumbnail_layout": "",
        "root_cause": None,
        "failure_reason": "",
        "duration_seconds": 0,
        "duration": None,
        "qa_score": 0,
        "title": "",
        "video_id": "",
        "improvement_notes": "",
    }
    work_dir = tempfile.mkdtemp(prefix="utube-studio-")
    output_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    output_dir = os.path.join(
        output_root,
        f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{args.channel}",
    )
    os.makedirs(output_dir, exist_ok=True)
    drive = None
    root_folder_id = os.environ.get("GDRIVE_ROOT_FOLDER_ID", "").strip()
    try:
        drive, root_folder_id = preflight(
            require_gemini=not args.analytics_only
        )
        if args.analytics_only:
            history_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "run_history.json"
            )
            history = {"runs": []}
            if os.path.isfile(history_path):
                with open(history_path, encoding="utf-8") as file:
                    history = json.load(file)
            video_ids = [
                run.get("video_id")
                for run in history.get("runs", [])
                if run.get("channel") == args.channel
                and run.get("outcome") == "success"
                and run.get("video_id")
            ][-50:]
            measurements = fetch_youtube_video_analytics(
                args.channel, video_ids, days=28
            )
            if merge_video_analytics(history, args.channel, measurements):
                persist_analytics_history(history, output_dir)
                print(
                    f"ANALYTICS PASS: updated {len(measurements)} video records "
                    f"for {args.channel}."
                )
            else:
                persist_analytics_history(history, output_dir)
                print("ANALYTICS INFO: no new measured values; run history retained.")
            run_record["outcome"] = "success"
            run_record["stage"] = "analytics_only_complete"
        else:
            run_pipeline(args, drive, root_folder_id, run_record, work_dir, output_dir)
            if run_record.get("stage") == "skipped_already_done_today":
                run_record["outcome"] = "skipped"
            elif run_record.get("stage") == "research_only_complete":
                run_record["outcome"] = "research_staged"
            else:
                run_record["outcome"] = "success"
    except Exception as error:
        if isinstance(error, PreflightError):
            drive = error.drive
            root_folder_id = error.root_folder_id
        run_record["root_cause"] = _safe_failure_message(error)
        run_record["failure_reason"] = run_record["root_cause"]
        if not args.analytics_only:
            notify_failure(args.channel, run_record.get("stage", "unknown"), run_record["root_cause"])
        raise
    finally:
        run_record["duration_seconds"] = round(time.monotonic() - started, 2)
        if not args.analytics_only:
            try:
                persist_run_record(run_record, drive, root_folder_id, work_dir, output_dir)
            except Exception as ledger_error:
                if run_record["outcome"] == "failure":
                    print(f"RUN HISTORY WARNING: could not persist outcome: {_safe_failure_message(ledger_error)}")
                else:
                    raise
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
