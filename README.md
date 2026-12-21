# utube-studio-engine

Dual-channel YouTube production pipeline for:

- `01_TECH_AI_CHANNEL`
- `02_PSYCH_MINDSET_CHANNEL`

## YouTube authorization

The OAuth helper authorizes both channels in the browser, verifies the returned
channel handles, saves refresh tokens to a mode-`0600` local `.env`, and (when
the GitHub CLI is authenticated in this repository) syncs the tokens directly
to its Actions secrets. No tokens need to be copied or pasted.
The helper requests the YouTube upload and safe-cleanup scopes. Reauthorize
both channels after a scope change. Each channel must also have custom
thumbnails enabled in YouTube's account feature eligibility before API
thumbnail uploads can succeed. Videos remain private and unscheduled until the
custom thumbnail is confirmed; only then does the pipeline set `publishAt`.

1. Enable the YouTube Data API v3 in the Google Cloud project for your OAuth
   credentials and create/download an OAuth **Desktop app** client JSON.
2. Put that file at `client_secret.json` in the repository root. It is ignored
   by Git; do not commit or share it.
3. From the repository root, run:

   ```bash
   python auth_channels.py
   ```

4. Sign in to `@lonelead` for `01_TECH_AI_CHANNEL`, then
   `@factland420-c1v` for `02_PSYCH_MINDSET_CHANNEL`, and approve access.
   The helper checks each channel handle before saving anything.

To authorize from another client JSON path, use
`python auth_channels.py --client-secrets /path/to/client_secret.json`.
To skip GitHub secret synchronization, use `--no-github-sync`. The local
pipeline loads the saved `.env` automatically. GitHub Actions requires
`gh auth login` and a checked-out repository so the helper can set
`YT_TOKEN_TECH_AI` and `YT_TOKEN_PSYCH_MINDSET` as Actions secrets.

## GitHub Actions setup

Add these repository secrets (the two YouTube tokens are added by the helper):

- `GEMINI_API_KEY`
- `GDRIVE_ROOT_FOLDER_ID`
- `GDRIVE_SERVICE_ACCOUNT_JSON`
- `YT_TOKEN_TECH_AI`
- `YT_TOKEN_PSYCH_MINDSET`

The service account must have Editor access to the Google Drive root folder.
The workflow runs at 08:00 IST and 10:00 IST and can also be started manually.
The pipeline uploads video metadata and a generated custom thumbnail, then
schedules the video as private for its configured publish time.

Before any script generation or rendering, the pipeline verifies all five
required environment variables, reads and writes a temporary verification file
inside the configured Drive root, and refreshes both YouTube OAuth tokens to
confirm their expected channel IDs. A failed preflight stops the run with a
labeled failure. Completed and failed runs are recorded locally in the ignored
`run_history.json` and, when Drive is reachable, in `run_history.json` and
`run_history.csv` at the Drive root. Failed topics are excluded from later
topic generation.

Rendered MP4s, designed thumbnails, generated banners, metadata, and run
history are also saved under the ignored `output/` directory. GitHub Actions
uploads that directory as a workflow artifact even if rendering or upload
fails. Drive storage-quota and permission write failures are logged and do not
block YouTube upload; Drive read failures remain fatal where required.

Each channel rotates among five documented storytelling personas with distinct
hooks, pacing, voice/rate/pitch, thumbnail design, and mood. The edit mixes
chapter-specific visual layouts with roughly 4.5-second motion cuts; optional
Pexels/Pixabay keys enable stock-footage backgrounds. Run history is restored
from the previous Actions artifact and informs topic, style, quality, and music
selection on the next run. Failed attempts are included in style rotation and
record their failing stage; generated script metadata is preserved before TTS
so early failures remain diagnosable.

Manual runs default to a short test render. **Test mode is not a dry run**: it
still uploads the rendered video and sets its configured future publish time.
Only start a test when you intend to create that scheduled YouTube upload.

The current improvement loop learns from run history and quality-gate outcomes;
it does not yet collect YouTube audience analytics. Comparing styles using
views, watch time, or retention requires YouTube Analytics API authorization
for both channels.

## Google Drive sandbox

- Root: [utubeuploda](https://google.com)
- Tech channel: [01_TECH_AI_CHANNEL](https://drive.google.com/drive/folders/17P4Cm6MTljMnfBybFup9gzJWHBhUEtgR)
- Psychology channel: [02_PSYCH_MINDSET_CHANNEL](https://drive.google.com/drive/folders/1eLd1J_rBgap7tRfO4KflMggWcd7_DKIC)

All pipeline Drive operations must remain inside `utubeuploda`. The service account
must have Editor access only to that sandbox.