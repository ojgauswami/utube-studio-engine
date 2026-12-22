# utube-studio-engine

Dual-channel YouTube production pipeline for:

- `01_TECH_AI_CHANNEL`
- `02_PSYCH_MINDSET_CHANNEL`

## Authorization

`auth_channels.py` authorizes both channels, verifies their handles and channel
IDs, saves refresh tokens to a mode-`0600` local `.env`, and optionally syncs
them to GitHub Actions secrets. The helper requests upload, force-SSL,
read-only, Analytics, and personal Drive scopes.

1. Enable YouTube Data API v3 and YouTube Analytics API access.
2. Place a Google OAuth Desktop client JSON as `client_secret.json`.
3. Run `python auth_channels.py`.
4. Approve access for `@lonelead`, then `@factland420-c1v`.
5. Approve Drive access for the account that owns `utubeuploda`.

Do not commit `client_secret.json`, `.env`, or service-account JSON.

**Drive privacy:** the current personal-Drive OAuth implementation requests
`https://www.googleapis.com/auth/drive`, which Google defines as access to all
Drive files. The engine's folder-ancestry checks restrict its normal operations
to `utubeuploda`, but this is an application guard—not an OAuth-level boundary.
Anyone holding the refresh token could access more if the code were changed.
Google's narrower `drive.file` scope requires a file/folder Picker-based access
flow and is not yet implemented.

## Production safeguards

- Preflight validates Drive and both channel identities before rendering.
- Every run records outcome, stage, duration, QA score, and improvement notes.
- Rendered MP4, thumbnail, metadata, and history are saved to `output/`.
- Drive writes are optional and storage-quota failures never discard local artifacts.
- Edge TTS is synthetic; it is processed for clean volume and timing but is not
  represented as human narration.
- Background music is voice-first, sidechain-ducked, licensed or explicitly
  inventoried only, and rotated through run history.

## Continuous learning

The `YouTube Learning Agent` workflow is configured to poll YouTube Analytics
every six hours (it has not yet been verified against refreshed live tokens).
It merges per-video views, minutes watched, average view duration, audience
percentage, likes, comments, and subscriber changes into run history. That
history is restored by the next production run and is used to adjust prompts
and topic/style selection.
The generation prompt receives these measured per-video snapshots as context,
but automatic style selection does not yet statistically optimize against them.
Impressions click-through rate and timestamped audience-retention curves are
not yet collected.

For personal Google Drive storage, configure the GitHub Actions secret
`GDRIVE_OAUTH_JSON` with the Drive OAuth refresh-token payload produced by
`auth_channels.py`. Both production and learning workflows now pass this
secret to the engine; it takes priority over service-account credentials.
Service accounts have no personal My Drive quota, so keep
`GDRIVE_SERVICE_ACCOUNT_JSON` only for Shared Drive use or as a fallback.

See [STUDIO_ARCHITECTURE.md](STUDIO_ARCHITECTURE.md) for the specialist-role
model and the 30/60/90-day upgrade plan.

The Gemini generation step uses a metered API and may cost money. A no-cost
target requires replacing it with a locally run model and accepting the slower
generation and hardware requirements. GitHub-hosted CI availability and quotas
depend on the account and GitHub's current plan.
Analytics-only runs do not require or call Gemini. Production generation uses
grounded Gemini search; malformed output gets at most one regeneration attempt
to limit avoidable API use while keeping JSON/evidence QA strict.

**Test mode is not a dry run:** it can upload and schedule a real YouTube video.
Do not manually dispatch production until the tokens, thumbnail eligibility,
and a private upload path are verified.
