import argparse
import csv
import difflib
import io
import json
import os
import random
import re
import shutil
import subprocess
from datetime import datetime, timedelta

import pytz
from google import genai
from google.oauth2 import credentials as oauth_credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from playwright.sync_api import sync_playwright

from templates import build_motion_html

IST = pytz.timezone("Asia/Kolkata")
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
        "layouts": ["architecture_flowchart", "paid_vs_free_split", "terminal_walkthrough", "benchmark_chart", "step_blueprint"],
        "schedule_hour_ist": 19,
        "schedule_min_ist": 30,
        "yt_secret_env": "YT_TOKEN_TECH_AI",
        "category_id": "28",
    },
    "02_PSYCH_MINDSET_CHANNEL": {
        "label": "MINDSET & PSYCHOLOGY",
        "niche": "Psychology, Cognitive Biases, Dopamine & Science-Backed Self-Improvement",
        "voice": "en-US-BrianNeural",
        "theme": {"bg": "#141210", "accent": "#F59E0B", "text": "#FEF3C7"},
        "layouts": ["brain_mechanism_diagram", "habit_curve_graph", "case_study_timeline", "myth_vs_science_split", "three_step_framework"],
        "schedule_hour_ist": 21,
        "schedule_min_ist": 30,
        "yt_secret_env": "YT_TOKEN_PSYCH_MINDSET",
        "category_id": "27",
    },
}


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return value


def get_drive_service():
    sa_info = json.loads(required_env("GDRIVE_SERVICE_ACCOUNT_JSON"))
    creds = service_account.Credentials.from_service_account_info(
        sa_info, scopes=["https://www.googleapis.com/auth/drive"]
    )
    return build("drive", "v3", credentials=creds)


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


def schedule_youtube_upload(token_env_name, video_path, data, category_id, publish_iso):
    raw_token = os.environ.get(token_env_name, "").strip()
    if not raw_token:
        return "SKIPPED_NO_YT_TOKEN"
    token = json.loads(raw_token)
    creds = oauth_credentials.Credentials(
        token=None,
        refresh_token=token["refresh_token"],
        token_uri=token.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=token["client_id"],
        client_secret=token["client_secret"],
    )
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": data["title"][:98],
            "description": data["description"],
            "tags": data.get("tags", [])[:15],
            "categoryId": category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_iso,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    return request.execute()["id"]


def media_duration(path):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ]).decode().strip())


def run_quality_gates(data, chapters_timed, html_path, voice_path, final_mp4, test_mode):
    final_duration = media_duration(final_mp4)
    min_duration = 25 if test_mode else 420
    expected_chapters = 3 if test_mode else 6
    gates = [
        ("duration", final_duration >= min_duration, f"{final_duration:.2f}s >= {min_duration}s"),
        ("file_size", os.path.getsize(final_mp4) > 500_000, f"{os.path.getsize(final_mp4)} bytes"),
        ("chapter_count", len(data["chapters"]) == expected_chapters, f"{len(data['chapters'])} chapters"),
        ("unique_chapter_timings", len(chapters_timed) == len({round(ch["start"], 2) for ch in chapters_timed}), "timings are unique"),
        ("narration_content", all(ch["narration"].strip() for ch in data["chapters"]), "narration is present"),
        ("render_html", os.path.isfile(html_path) and os.path.getsize(html_path) > 100, "HTML exists"),
        ("audio_master", os.path.isfile(voice_path) and os.path.getsize(voice_path) > 100, "audio exists"),
    ]
    failed = [name for name, passed, _ in gates if not passed]
    if failed:
        raise RuntimeError(f"QA-GATE FAIL: {', '.join(failed)}")
    return final_duration


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", required=True, choices=list(CHANNEL_SPECS))
    parser.add_argument("--test-mode", action="store_true")
    args = parser.parse_args()

    spec = CHANNEL_SPECS[args.channel]
    root_folder_id = required_env("GDRIVE_ROOT_FOLDER_ID")
    drive = get_drive_service()
    ch_folder_id = find_or_create_folder(drive, args.channel, root_folder_id)
    brand_id = find_or_create_folder(drive, "brand_identity", ch_folder_id)
    audio_id = find_or_create_folder(drive, "audio_vault", ch_folder_id)
    episodes_root_id = find_or_create_folder(drive, "episodes", ch_folder_id)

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
    final_mp4 = f"/tmp/work/05_FINAL_1080P_{now_ist.strftime('%Y-%m-%d')}.mp4"
    render_1080p_video(html_path, voice_wav, bgm_local, final_mp4, cursor)
    final_duration = run_quality_gates(
        data, chapters_timed, html_path, voice_wav, final_mp4, args.test_mode
    )

    sched_dt = now_ist.replace(
        hour=spec["schedule_hour_ist"], minute=spec["schedule_min_ist"],
        second=0, microsecond=0,
    )
    if sched_dt <= now_ist + timedelta(minutes=30):
        sched_dt += timedelta(days=1)
    publish_iso = sched_dt.astimezone(pytz.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    yt_video_id = schedule_youtube_upload(
        spec["yt_secret_env"], final_mp4, data, spec["category_id"], publish_iso
    )

    ep_drive_id = find_or_create_folder(drive, ep_folder_name, episodes_root_id)
    script_local = "/tmp/work/01_script_humanized.json"
    sync_local = "/tmp/work/03_chapter_timestamps.json"
    trace_local = "/tmp/work/06_execution_trace.log"
    with open(script_local, "w") as file:
        json.dump(data, file, indent=2)
    with open(sync_local, "w") as file:
        json.dump(chapters_timed, file, indent=2)
    with open(trace_local, "w") as file:
        file.write(
            f"RUN_IST: {now_ist.isoformat()}\nCHANNEL: {args.channel}\nLAYOUT: {layout}\n"
            f"DURATION: {final_duration:.2f}s\nQA_STATUS: PASSED_ALL_7_GATES\n"
            f"SCHEDULED_IST: {sched_dt.isoformat()}\nYT_ID: {yt_video_id}\n"
        )

    upload_or_update_file(drive, script_local, "01_script_humanized.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, voice_wav, "02_voice_master.wav", ep_drive_id, "audio/wav")
    upload_or_update_file(drive, sync_local, "03_chapter_timestamps.json", ep_drive_id, "application/json")
    upload_or_update_file(drive, html_path, "04_motion_scene.html", ep_drive_id, "text/html")
    upload_or_update_file(drive, final_mp4, os.path.basename(final_mp4), ep_drive_id, "video/mp4")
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
                "Run_IST", "Episode_Folder", "Title", "Layout", "Duration_Sec",
                "QA_Status", "Scheduled_IST", "YouTube_ID",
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
