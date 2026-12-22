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

The `YouTube Learning Agent` workflow polls YouTube Analytics every six hours.
It merges per-video views, minutes watched, average view duration, audience
percentage, likes, comments, and subscriber changes into run history. That
history is restored by the next production run and is used to adjust prompts
and topic/style selection.

See [STUDIO_ARCHITECTURE.md](STUDIO_ARCHITECTURE.md) for the specialist-role
model and the 30/60/90-day upgrade plan.
