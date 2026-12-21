import argparse
import base64
import csv
import difflib
import io
import json
import os
import random
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pytz
from faster_whisper import WhisperModel
from google import genai
from google.oauth2 import credentials as oauth_credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from playwright.sync_api import sync_playwright

from templates import build_motion_html

IST = pytz.timezone("Asia/Kolkata")
YOUTUBE_PRIVACY_STATUS = "private"
BANNED_AI_WORDS = [
    "delve", "tapestry", "testament", "game-changer", "game changer",
    "realm", "unlock the power", "in conclusion", "fast-paced world", "ever-evolving",
]
CHANNEL_SPECS = {
    "01_TECH_AI_CHANNEL": {
        "label": "TECH & AI WORKFLOWS",
        "niche": "English Tech, AI Workflows, Open-Source GitHub Tools & Software Architecture Breakdowns",
        "voice": "en-US-AndrewNeural",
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
        "theme": {"bg": "#141210", "accent": "#F59E0B", "text": "#FEF3C7"},
        "layouts": ["architecture_flowchart", "split_comparison", "case_study_timeline", "data_curve_graph", "step_blueprint"],
        "schedule_hour_ist": 21,
        "schedule_min_ist": 30,
        "yt_secret_env": "YT_TOKEN_PSYCH_MINDSET",
        "youtube_handle": "@factland420-c1v",
        "category_id": "27",
    },
}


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


def json_env(name):
    value = required_env(name)
    if value.startswith("base64:"):
        encoded = value.removeprefix("base64:")
        encoded += "=" * (-len(encoded) % 4)
        value = base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8")
    return json.loads(value)


def get_drive_service():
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
            metadata = drive.files().get(
                fileId=current_id, fields="id,name,parents", supportsAllDrives=True
            ).execute()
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
    results = drive.files().list(q=query, fields="files(id, name)").execute().get("files", [])
    if results:
        return results[0]["id"]
    metadata = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]}
    return drive.files().create(body=metadata, fields="id").execute()["id"]


def download_json_from_drive(drive, filename, parent_id, default_obj):
    query = f"name='{filename}' and '{parent_id}' in parents and trashed=false"
    results = drive.files().list(q=query, fields="files(id)").execute().get("files", [])
    if not results:
        return default_obj, None
    return download_json_by_id(drive, results[0]["id"]), results[0]["id"]


def download_json_by_id(drive, file_id):
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, drive.files().get_media(fileId=file_id))
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return json.loads(buf.getvalue().decode("utf-8"))


def download_bytes(drive, file_id):
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, drive.files().get_media(fileId=file_id))
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buf.getvalue()


def upload_or_update_file(drive, local_path, drive_name, parent_id, mime_type="application/octet-stream", existing_id=None):
    media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
    if existing_id:
        return drive.files().update(fileId=existing_id, media_body=media).execute()["id"]
    metadata = {"name": drive_name, "parents": [parent_id]}
    return drive.files().create(body=metadata, media_body=media, fields="id").execute()["id"]


def is_duplicate(title, history_titles, threshold=0.55):
    return any(
        difflib.SequenceMatcher(None, title.lower(), old.lower()).ratio() >= threshold
        for old in history_titles
    )


def clean_ai_cliches(text):
    cleaned = text
    for bad in BANNED_AI_WORDS:
        cleaned = re.sub(re.escape(bad), "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def extract_json(raw):
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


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


def render_1080p_video(html_path, voice_path, bgm_path, out_mp4, total_duration):
    frames_dir = "/tmp/render_frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    fps = 4
    total_frames = int(total_duration * fps) + 1
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"file://{os.path.abspath(html_path)}")
        for frame_index in range(total_frames):
            t_sec = frame_index / fps
            page.evaluate(f"window.updateFrame({t_sec})")
            page.screenshot(path=f"{frames_dir}/frame_{frame_index:06d}.png")
        browser.close()

    command = [
        "ffmpeg", "-y", "-framerate", str(fps), "-i", f"{frames_dir}/frame_%06d.png",
        "-i", voice_path,
    ]
    if bgm_path and os.path.exists(bgm_path):
        command += [
            "-stream_loop", "-1", "-i", bgm_path,
            "-filter_complex",
            "[2:a]volume=0.11[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]",
        ]
    else:
        command += ["-map", "0:v", "-map", "1:a"]
    command += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
    ]
    subprocess.run(command, check=True)


def schedule_youtube_upload(
    token_env_name, expected_handle, video_path, thumbnail_path,
    data, category_id, publish_iso,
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
    channels = yt.channels().list(part="snippet", mine=True, maxResults=50).execute()
    channel_ids = {item["id"] for item in channels.get("items", [])}
    if token.get("channel_id") not in channel_ids:
        raise RuntimeError(
            f"QA-ABORT: Current YouTube authorization does not resolve to "
            f"{expected_handle}."
        )
    body = {
        "snippet": {
            "title": data["title"][:98],
            "description": data["description"],
            "tags": data.get("tags", [])[:15],
            "categoryId": category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": YOUTUBE_PRIVACY_STATUS,
            "publishAt": publish_iso,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    video_id = request.execute()["id"]
    try:
        thumbnail_media = MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
        yt.thumbnails().set(videoId=video_id, media_body=thumbnail_media).execute()
    except Exception as thumbnail_error:
        try:
            yt.videos().delete(id=video_id).execute()
        except Exception as cleanup_error:
            raise RuntimeError(
                f"Thumbnail upload failed for video {video_id}; cleanup also failed: "
                f"{cleanup_error}"
            ) from thumbnail_error
        raise RuntimeError(
            f"Thumbnail upload failed; newly uploaded scheduled video {video_id} was deleted."
        ) from thumbnail_error
    return video_id


def create_custom_thumbnail(video_path, thumbnail_path):
    subprocess.run([
        "ffmpeg", "-y", "-ss", "2", "-i", video_path,
        "-frames:v", "1",
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,"
        "pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-q:v", "2", thumbnail_path,
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if not os.path.isfile(thumbnail_path) or os.path.getsize(thumbnail_path) == 0:
        raise RuntimeError("QA-ABORT: Custom thumbnail generation failed.")
    if os.path.getsize(thumbnail_path) > 2_000_000:
        raise RuntimeError("QA-ABORT: Generated thumbnail exceeds YouTube's 2 MB limit.")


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
    folder_is_locked, audio_duration, thumbnail_path, publish_iso,
):
    final_duration = media_duration(final_mp4)
    min_duration = 25 if test_mode else 450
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
        and int(video_stream.get("width", 0)) == 1920
        and int(video_stream.get("height", 0)) == 1080
    )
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
        ("duration", final_duration >= min_duration, f"{final_duration:.2f}s >= {min_duration}s"),
        ("audio_video_sync", av_sync_valid, f"delta <= 3.0s ({final_duration:.2f}s vs {audio_duration:.2f}s)"),
        ("video_integrity", no_corrupt_frames and dimensions_valid and bool(audio_stream), "valid 1080p audio/video; no decode errors"),
        ("metadata", len(data["title"]) <= 98 and bool(data["description"]) and bool(data["tags"]) and thumbnail_valid, "valid YouTube metadata and custom thumbnail"),
        ("scheduled_upload", scheduled_private_upload, "publishAt is future-dated and privacyStatus is private"),
    ]
    failed = [f"{name}: {detail}" for name, passed, detail in gates if not passed]
    if failed:
        raise RuntimeError(f"QA-GATE FAIL: {'; '.join(failed)}")
    return final_duration


def main():
    load_local_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", required=True, choices=list(CHANNEL_SPECS))
    parser.add_argument("--test-mode", action="store_true")
    args = parser.parse_args()

    spec = CHANNEL_SPECS[args.channel]
    root_folder_id = required_env("GDRIVE_ROOT_FOLDER_ID")
    drive = get_drive_service()
    ch_folder_id = find_or_create_folder(drive, args.channel, root_folder_id)
    assert_folder_within_root(drive, ch_folder_id, root_folder_id)
    brand_id = find_or_create_folder(drive, "brand_identity", ch_folder_id)
    audio_id = find_or_create_folder(drive, "audio_vault", ch_folder_id)
    episodes_root_id = find_or_create_folder(drive, "episodes", ch_folder_id)
    assert_folder_within_root(drive, brand_id, root_folder_id)
    assert_folder_within_root(drive, audio_id, root_folder_id)
    assert_folder_within_root(drive, episodes_root_id, root_folder_id)

    ledger, ledger_file_id = download_json_from_drive(
        drive, "history_ledger.json", brand_id, {"published_topics": [], "layout_index": 0}
    )
    layout = spec["layouts"][ledger["layout_index"] % len(spec["layouts"])]
    ledger["layout_index"] += 1

    ai = genai.Client(api_key=required_env("GEMINI_API_KEY"))
    word_target = "130 words (3 quick chapters)" if args.test_mode else "1350 words (6 detailed chapters)"
    data = None
    for _ in range(4):
        prompt = f"""You are an elite YouTube documentary scriptwriter.
Channel Niche: {spec['niche']}
Visual Layout Style Today: {layout}
Previously Used Topics (STRICTLY AVOID SIMILARITY): {ledger['published_topics'][-40:]}
Target Length: {word_target}
Return ONLY valid JSON with keys:
- "title": high-CTR curiosity-driven title under 75 chars
- "slug": lowercase-hyphenated-url-slug
- "description": SEO-rich YouTube description with chapters
- "tags": list of 12 search keywords
- "chapters": list of objects with "heading", "takeaway", "kpi_value", "kpi_label", "narration"
Each takeaway is one punchy sentence under 110 chars. Never use: delve, tapestry, testament, realm, game-changer."""
        response = ai.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        candidate = extract_json(response.text)
        if not is_duplicate(candidate["title"], ledger["published_topics"]):
            data = candidate
            break
    if not data:
        raise RuntimeError("QA-ABORT: Could not generate a unique non-duplicate topic.")

    for chapter in data["chapters"]:
        chapter["narration"] = clean_ai_cliches(chapter["narration"])

    os.makedirs("/tmp/work", exist_ok=True)
    chapters_timed = []
    part_files = []
    cursor = 0.0
    for index, chapter in enumerate(data["chapters"]):
        part_mp3 = f"/tmp/work/part_{index}.mp3"
        subprocess.run([
            "edge-tts", "--voice", spec["voice"], "--text", chapter["narration"], "--write-media", part_mp3
        ], check=True)
        duration = media_duration(part_mp3)
        chapters_timed.append({
            "heading": chapter["heading"],
            "takeaway": chapter["takeaway"],
            "kpi_value": chapter["kpi_value"],
            "kpi_label": chapter["kpi_label"],
            "narration": chapter["narration"],
            "start": round(cursor, 2),
            "end": round(cursor + duration, 2),
        })
        cursor += duration
        part_files.append(part_mp3)

    concat_list = "/tmp/work/concat.txt"
    with open(concat_list, "w") as file:
        for part in part_files:
            file.write(f"file '{part}'\n")
    voice_wav = "/tmp/work/02_voice_master.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "pcm_s16le", voice_wav
    ], check=True)
    audio_duration = media_duration(voice_wav)
    whisper_words = transcribe_word_timestamps(voice_wav)
    whisper_local = "/tmp/work/03_whisper_timestamps.json"
    with open(whisper_local, "w") as file:
        json.dump({"words": whisper_words}, file, indent=2)
    chapters_timed = align_chapter_timings(chapters_timed, whisper_words)

    bgm_files = drive.files().list(
        q=f"'{audio_id}' in parents and trashed=false", fields="files(id, name)"
    ).execute().get("files", [])
    bgm_local = None
    if bgm_files:
        chosen_bgm = random.choice(bgm_files)
        bgm_local = "/tmp/work/bgm_track.audio"
        with open(bgm_local, "wb") as file:
            file.write(download_bytes(drive, chosen_bgm["id"]))

    html_path = "/tmp/work/04_motion_scene.html"
    with open(html_path, "w") as file:
        file.write(build_motion_html(data, chapters_timed, spec["theme"], layout, spec["label"]))

    now_ist = datetime.now(IST)
    date_prefix = now_ist.strftime("%Y-%m-%d_%H-%M")
    safe_slug = re.sub(r"[^a-z0-9-]+", "-", data["slug"].lower()).strip("-")[:38]
    ep_folder_name = f"{date_prefix}_{safe_slug}"
    ep_drive_id = find_or_create_folder(drive, ep_folder_name, episodes_root_id)
    assert_folder_within_root(drive, ep_drive_id, root_folder_id)
    folder_lock_verified = True
    final_mp4 = f"/tmp/work/05_FINAL_1080P_{now_ist.strftime('%Y-%m-%d')}.mp4"
    render_1080p_video(html_path, voice_wav, bgm_local, final_mp4, cursor)
    thumbnail_local = "/tmp/work/thumbnail.jpg"
    create_custom_thumbnail(final_mp4, thumbnail_local)
    schedule_now_ist = datetime.now(IST)
    sched_dt = schedule_now_ist.replace(
        hour=spec["schedule_hour_ist"], minute=spec["schedule_min_ist"],
        second=0, microsecond=0,
    )
    if sched_dt <= schedule_now_ist + timedelta(minutes=30):
        sched_dt += timedelta(days=1)
    publish_iso = sched_dt.astimezone(pytz.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    final_duration = run_quality_gates(
        data, chapters_timed, html_path, voice_wav, final_mp4, args.test_mode,
        folder_lock_verified, audio_duration, thumbnail_local, publish_iso,
    )

    yt_video_id = schedule_youtube_upload(
        spec["yt_secret_env"], spec["youtube_handle"], final_mp4,
        thumbnail_local, data, spec["category_id"], publish_iso,
    )

    script_local = "/tmp/work/01_script_humanized.json"
    sync_local = "/tmp/work/03_whisper_timestamps.json"
    trace_local = "/tmp/work/06_execution_trace.log"
    with open(script_local, "w") as file:
        json.dump(data, file, indent=2)
    with open(trace_local, "w") as file:
        file.write(
            f"RUN_IST: {now_ist.isoformat()}\nCHANNEL: {args.channel}\nLAYOUT: {layout}\n"
            f"DURATION: {final_duration:.2f}s\nQA_STATUS: PASSED_ALL_7_GATES\n"
            f"SCHEDULED_IST: {sched_dt.isoformat()}\nYT_ID: {yt_video_id}\n"
        )

    upload_or_update_file(drive, script_local, "01_script_humanized.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, voice_wav, "02_voice_master.wav", ep_drive_id, "audio/wav")
    upload_or_update_file(drive, sync_local, "03_whisper_timestamps.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, html_path, "04_motion_scene.html", ep_drive_id, "text/html")
    upload_or_update_file(drive, final_mp4, os.path.basename(final_mp4), ep_drive_id, "video/mp4")
    upload_or_update_file(drive, thumbnail_local, "thumbnail.jpg", ep_drive_id, "image/jpeg")
    upload_or_update_file(drive, trace_local, "06_execution_trace.log", ep_drive_id, "text/plain")

    ledger["published_topics"].append(data["title"])
    ledger_local = "/tmp/work/history_ledger.json"
    with open(ledger_local, "w") as file:
        json.dump(ledger, file, indent=2)
    upload_or_update_file(
        drive, ledger_local, "history_ledger.json", brand_id,
        "application/json", ledger_file_id,
    )

    csv_query = f"name='production_audit_log.csv' and '{ch_folder_id}' in parents and trashed=false"
    csv_results = drive.files().list(q=csv_query, fields="files(id)").execute().get("files", [])
    csv_id = csv_results[0]["id"] if csv_results else None
    csv_local = "/tmp/work/production_audit_log.csv"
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


if __name__ == "__main__":
    main()
