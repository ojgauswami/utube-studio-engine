import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

CHANNELS = (
    {
        "env_key": "YT_TOKEN_TECH_AI",
        "name": "01_TECH_AI_CHANNEL",
        "handle": "@lonelead",
    },
    {
        "env_key": "YT_TOKEN_PSYCH_MINDSET",
        "name": "02_PSYCH_MINDSET_CHANNEL",
        "handle": "@factland420-c1v",
    },
)
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
REPO_ROOT = Path(__file__).resolve().parent


def normalize_handle(value):
    return value.strip().lower().removeprefix("@").rstrip("/")


def verified_channel(youtube, expected_handle):
    response = youtube.channels().list(part="snippet", mine=True, maxResults=50).execute()
    expected = normalize_handle(expected_handle)
    for channel in response.get("items", []):
        actual = normalize_handle(channel.get("snippet", {}).get("customUrl", ""))
        if actual == expected:
            return channel
    seen = [
        channel.get("snippet", {}).get("customUrl", "(handle unavailable)")
        for channel in response.get("items", [])
    ]
    return None, seen


def authorize_channel(client_secrets, channel):
    while True:
        print(
            f"\nChannel: {channel['name']} ({channel['handle']})\n"
            "A Google authorization page will open. Sign in to the Google account "
            "that manages this YouTube channel and approve access."
        )
        input("Press Enter to open the authorization page...")
        flow = InstalledAppFlow.from_client_secrets_file(
            str(client_secrets), SCOPES
        )
        credentials = flow.run_local_server(
            host="localhost",
            port=8080,
            open_browser=True,
            authorization_prompt_message=(
                "Open this URL in your browser if it did not open automatically:\n{url}"
            ),
            prompt="consent select_account",
            access_type="offline",
            include_granted_scopes="true",
        )
        youtube = build("youtube", "v3", credentials=credentials)
        result = verified_channel(youtube, channel["handle"])
        if isinstance(result, tuple):
            _, seen_handles = result
            print(
                f"That Google account did not return {channel['handle']} as an "
                f"authorized channel. Available channel handles: {', '.join(seen_handles) or 'none'}."
            )
            retry = input("Try signing in again with a different account? [Y/n] ").strip().lower()
            if retry in {"n", "no"}:
                raise RuntimeError(f"Could not verify YouTube channel {channel['handle']}.")
            continue
        if not credentials.refresh_token:
            raise RuntimeError(
                "Google did not issue a refresh token. Revoke this app's existing "
                "Google Account access and run auth_channels.py again."
            )

        payload = json.loads(credentials.to_json())
        payload["channel_id"] = result["id"]
        payload["channel_handle"] = channel["handle"]
        return payload


def authorize_drive(client_secrets):
    print(
        "\nGoogle Drive\n"
        "A Google authorization page will open. Approve Drive access for the "
        "account that owns the utubeuploda folder and its 5 TB storage."
    )
    input("Press Enter to open the Drive authorization page...")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(client_secrets),
        ["https://www.googleapis.com/auth/drive"],
    )
    credentials = flow.run_local_server(
        host="localhost",
        port=8080,
        open_browser=True,
        authorization_prompt_message=(
            "Open this URL in your browser if it did not open automatically:\n{url}"
        ),
        prompt="consent select_account",
        access_type="offline",
    )
    if not credentials.refresh_token:
        raise RuntimeError(
            "Google did not issue a Drive refresh token. Revoke this app's "
            "existing Google Account access and authorize Drive again."
        )
    payload = json.loads(credentials.to_json())
    payload["purpose"] = "google_drive_personal_storage"
    return payload


def encode_secret(payload):
    token = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(token).decode("ascii").rstrip("=")
    return f"base64:{encoded}"


def update_env_file(env_path, secrets):
    env_path = env_path.expanduser().resolve()
    env_path.parent.mkdir(parents=True, exist_ok=True)
    existing = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    pending = dict(secrets)
    output = []

    for line in existing:
        key, separator, _ = line.partition("=")
        if separator and key in pending:
            output.append(f"{key}={pending.pop(key)}")
        else:
            output.append(line)
    output.extend(f"{key}={value}" for key, value in pending.items())

    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=f".{env_path.name}.", dir=env_path.parent
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            file.write("\n".join(output) + "\n")
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, env_path)
        os.chmod(env_path, 0o600)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


def sync_github_secrets(secrets):
    gh = shutil.which("gh")
    if not gh:
        print("GitHub CLI is not installed; tokens are saved in the local .env only.")
        return False
    repo_result = subprocess.run(
        [gh, "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"],
        text=True,
        capture_output=True,
        cwd=REPO_ROOT,
    )
    if repo_result.returncode:
        print("Could not identify an authenticated GitHub repository; local .env is ready.")
        return False
    repository = repo_result.stdout.strip()
    if not repository:
        print("No GitHub repository was detected; local .env is ready.")
        return False

    for name, value in secrets.items():
        result = subprocess.run(
            [gh, "secret", "set", name, "--repo", repository],
            input=value,
            text=True,
            capture_output=True,
            cwd=REPO_ROOT,
        )
        if result.returncode:
            print(
                f"Could not sync {name} to GitHub Actions for {repository}. "
                "Authenticate gh and rerun this helper to retry."
            )
            return False
    print(f"Both channel tokens were securely synced to GitHub Actions secrets in {repository}.")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Authorize both YouTube channels and securely save refresh tokens."
    )
    parser.add_argument(
        "--client-secrets",
        type=Path,
        default=REPO_ROOT / "client_secret.json",
        help="Google OAuth Desktop App credentials JSON (default: ./client_secret.json)",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=REPO_ROOT / ".env",
        help="Destination environment file (default: ./.env)",
    )
    parser.add_argument(
        "--no-github-sync",
        action="store_true",
        help="Save tokens locally without syncing them to this repository's Actions secrets.",
    )
    args = parser.parse_args()
    client_secrets = args.client_secrets.expanduser().resolve()
    if not client_secrets.is_file():
        raise FileNotFoundError(
            f"OAuth client file not found: {client_secrets}\n"
            "Place your Google OAuth Desktop App client_secret.json in the repository root "
            "or pass --client-secrets /path/to/client_secret.json."
        )

    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
    stored = {}
    for channel in CHANNELS:
        payload = authorize_channel(client_secrets, channel)
        stored[channel["env_key"]] = encode_secret(payload)
        update_env_file(args.env_file, {channel["env_key"]: stored[channel["env_key"]]})
        print(f"Verified {channel['handle']} and saved its refresh token to {args.env_file.name}.")
    drive_payload = authorize_drive(client_secrets)
    stored["GDRIVE_OAUTH_JSON"] = encode_secret(drive_payload)
    update_env_file(args.env_file, {"GDRIVE_OAUTH_JSON": stored["GDRIVE_OAUTH_JSON"]})
    print(f"Verified Drive authorization and saved its refresh token to {args.env_file.name}.")

    update_env_file(args.env_file, stored)
    print(f"Tokens saved to {args.env_file.resolve()} with owner-only file permissions.")
    if args.no_github_sync:
        print("Local authorization setup is complete; GitHub Actions tokens were not synced.")
        return
    if sync_github_secrets(stored):
        print("Local and GitHub Actions authorization setup is complete.")
    else:
        print(
            "Local authorization setup is complete, but GitHub Actions token sync "
            "is incomplete; rerun this helper after resolving the reported issue."
        )


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1) from error
