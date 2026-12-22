# Studio Architecture

## Why the current system still sounds synthetic

The most important limitation is not the FFmpeg mix. Edge TTS has reliable
pronunciation and clean timing, but it cannot reproduce a real human editor's
breathing, emotional phrasing, improvisation, and room texture. Processing the
output cannot create those properties. The safe near-term target is a consistent,
credible synthetic narrator with exceptional writing and rhythm; the honest
long-term target is authorized human recording or a separately licensed/local
voice clone of an owner-approved speaker.

The pipeline's weak points are:

1. OAuth and storage credentials stop runs before content generation.
2. Gemini can be factually grounded, but writing quality still depends on source
   coverage and prompt discipline.
3. Voice, BGM, and visual pacing are separate but not yet measured against
   viewer retention.
4. Run history records production QA but not a stable YouTube Analytics model.
5. The system has role names in code, but no independent review and promotion
   gates for learned changes.

## Research findings and decision notes

This is a researched engineering baseline, not a promise of "world's best" or
guaranteed virality. Recommendations below follow official YouTube guidance,
Google API scope documentation, and repository licenses checked on 2026-12-22.

- YouTube says recommendations are audience-personalized and driven by viewer
  response and satisfaction; it says daily/weekly upload frequency is not
  correlated with view growth. The right priority is a strong episode for one
  clearly defined viewer, not a daily quota. [Discovery FAQ](https://support.google.com/youtube/answer/141805?hl=en)
- YouTube says titles and thumbnails should accurately represent the episode;
  misleading clickbait may turn viewers away. Tags are mainly useful for
  spelling variants, so do not spend research effort optimizing a list of tags.
  [Discovery FAQ](https://support.google.com/youtube/answer/141805?hl=en)
- Recommended upload basics match the pipeline's H.264, AAC, stereo, 48 kHz,
  16:9 export. YouTube's published stereo AAC upload recommendation is 384 kb/s;
  the code sets that target, but AAC's observed average bitrate can be lower for
  simple audio. [Encoding guidance](https://support.google.com/youtube/answer/1722171?hl=en)
- YouTube's Audio Library offers its own music and sound effects; its standard
  license and Creative Commons attribution requirements are distinct. A random
  Drive audio file or "royalty free" label is not sufficient proof of clearance.
  [Audio Library guidance](https://support.google.com/youtube/answer/3376882?hl=en)
- YouTube Analytics exposes views, watched minutes, average view duration and
  average view percentage. Use these as outcomes, not as evidence that an
  arbitrary style caused success. The current collector does not retrieve
  impressions click-through rate or timestamped retention curves, and the sample
  size may be too small to compare styles. [Analytics API](https://developers.google.com/youtube/analytics/reference/reports/query)
  [Metrics](https://developers.google.com/youtube/analytics/metrics)
- Google's `drive` OAuth scope is restricted and grants view/manage access to
  all Drive files. The code only operates under the configured root today, but
  that does not make the OAuth grant folder-scoped. The narrower `drive.file`
  scope depends on user-selected or app-created files; implementing its Picker
  flow is a separate security project. [Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
- Service accounts have no personal storage quota. Shared Drives have
  organization-pooled storage and are not available for personal Gmail accounts
  to create. Personal Drive OAuth uses the human account's storage, subject to
  that account's actual remaining quota. [Shared Drive limits](https://developers.google.com/workspace/drive/api/guides/about-shareddrives)

### Cost reality

"Open source" means inspectable/reusable code; it does not mean zero compute,
zero storage, or zero API charges. The current Gemini API may be metered.
YouTube API use is quota-limited. GitHub Actions usage depends on repository
visibility, runner type, and plan. Local inference avoids per-call vendor
charges but requires CPU/GPU, disk, model downloads, and longer CI jobs.

For truly zero incremental API cost, the realistic path is local/self-hosted
inference plus a free local editor. Do not promise free hosted GPU or unlimited
CI. Do not put an unattended always-on agent on a paid VM and call it free.

## Specialist roles

The channel role catalog in `studio_roles.csv` separates four responsibilities:

- **Producer:** topic, evidence, narrative arc, and one-person audience promise.
- **Editor:** visual rhythm, cuts, transitions, captions, B-roll, and pacing.
- **Voice:** pronunciation, emphasis, breathing, pauses, mix position, and
  BGM ducking.
- **Growth:** views, watch time, average view duration, average view percentage,
  satisfaction, and style-level experiments.

The roles should remain advisory until a change passes a deterministic QA gate
and a small A/B-style holdback. They must not overwrite scripts or credentials
autonomously.

## Open-source candidates, ranked

### Use first

- [VoiceStudio](https://github.com/debpalash/VoiceStudio) — AGPL-3.0, fully local
  voice generation, dubbing, transcription, and cloning. Strong candidate for
  a local listening bake-off; self-hosted compute is required. Review model and
  voice licenses separately from the application license. Clone only an
  authorized speaker's voice.
- [Kokoro](https://github.com/hexgrad/kokoro) — Apache-2.0 inference library
  with openly licensed weights according to its project README; lightweight
  enough to benchmark locally. Voice output quality still needs blind listening
  tests against the current Edge TTS.
- [Piper](https://github.com/rhasspy/piper) — MIT, lightweight and local, but
  the original `rhasspy/piper` repository is archived. Treat as a fallback and
  check each voice model's own license.
- [OpenVoice](https://github.com/myshell-ai/OpenVoice) — MIT code for voice
  cloning; do not treat MIT code as proof every model/data asset or generated
  voice is licensed for the intended use.
- [ACE-Step 1.5](https://github.com/ACE-Music/ACE-Step-1.5) — MIT repository
  license and local music generation. Verify model/weights and output terms
  independently; do not automatically publish generated music before legal and
  copyright review.
- [legible-film](https://github.com/JamesDimachkie/legible-film) — Apache-2.0
  transcript-driven editing and delivery checks. Its methods can inform a future
  transcript-cut and quality-check stage.
- [make-the-film](https://github.com/JamesDimachkie/make-the-film) — Apache-2.0
  motion-piece workflows. Its brief-driven editing patterns are more relevant
  than simply copying a visual template.
- [Paperclip](https://github.com/paperclipai/paperclip) — MIT agent operations
  and team management. A future control plane, not a dependency for current
  rendering. Evaluate only after role jobs, permissions, budgets, and approvals
  have stable interfaces.
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) — investigate
  only as a personal assistant candidate; do not give a new agent account
  credentials or permission to schedule/publish without explicit gates.

### Evaluate separately

- [FluidVoice](https://github.com/altic-dev/FluidVoice) — GPL-3.0 dictation/STT,
  useful for human script editing rather than public-video narration.
- [OpenHands](https://github.com/OpenHands/OpenHands) — coding-agent platform,
  useful for supervised repository repairs but too broad to own video production.
- [future-agi/omega](https://github.com/future-agi/omega) — Apache-2.0 multi-agent
  framework, but new and not yet the most reliable control plane for this repo.
- [OpenDCAI/Robodive](https://github.com/OpenDCAI/Robodive) — research-grade agent
  benchmark; not a direct production dependency.

Do not adopt a star count or marketing description as proof. Require a license
review, runnable Linux/CI path, pinned dependency versions, and a real local
render test before integration.

## What “agents” means here today

The four roles in `studio_roles.csv` are prompts/mandates, not separate running
agents. The six-hour GitHub Actions workflow is a scheduled job, not an
always-running observer. As of this research, neither the analytics job nor the
new Drive OAuth path has been confirmed on a successful live run: Actions
dispatch returns HTTP 403 for this workspace token, and the most recent
production run predates the Drive OAuth commit. Do not claim a live system is
fully operational until it passes OAuth, an Analytics query, a render, private
upload, and artifact verification.

## Closed-loop learning model

YouTube Analytics is the first real outcome signal. The system now polls:

- views
- likes and comments
- estimated watched minutes
- average view duration
- average percentage viewed
- subscriber gains/losses

The next prompt-generation step must use these measurements alongside run history:

1. Compare style and hook formula only after enough impressions.
2. Prefer average percentage viewed and watched minutes over raw views.
3. Treat collected snapshots as directional context only; CTR and detailed
   retention curves are not yet in the automated feedback loop.
4. Do not change multiple variables after one weak result.
5. Require at least a small measured baseline before declaring a winner.
6. Keep failed experiments, not just successes, in the ledger.
7. Never optimize a psychology channel toward fear, shame, or manipulation.

## 30-day plan

- Fix OAuth by requesting Analytics and Drive scope and reauthorizing.
- Personal/My Drive storage uses the owner's OAuth refresh token.
- Shared Drive storage uses a service account and the Drive root can also remain
  under My Drive only while OAuth-backed uploads are used.
- Replace the current generic edge-tts voices only after recording an internal
  blind listening panel of at least 10 paragraphs per candidate.
- Add a licensed music and effects manifest with source URL, license, creator,
  usage scope, and attribution.
- Add watch-drop, word-pronunciation, and spoken-pause checks to QA.
- Wire Analytics values into prompt selection without changing more than one
  production variable per experiment.

## 60-day plan

- Add a local VoiceStudio staging environment for one owner-approved synthetic
  or licensed narration voice.
- Move transcript timing, cut detection, SFX, and BGM under an editor-agent
  specification.
- Add per-chapter engagement proxies: hook hold, rewatch hotspots, and scene
  density.
- Add a reviewer agent that rejects unsupported claims, shame framing,
  repetitive layouts, and unlicensed assets.
- Keep GitHub Actions as the deterministic scheduler; use Paperclip or Omega only
  after stable task contracts exist.

## 90-day plan

- Use a small holdout set for style and hook experiments.
- Build channel-specific scorecards: retention, satisfaction, watch time, and
  production failure rate.
- Build a failure triage agent that opens issues only for recurring, actionable
  breakpoints; silence is preferable to noisy issue spam.
- Add human recording handoff for the strongest channel persona if a real voice
  producer agrees to provide it.
- Promote only improvements that clear QA and pass a measured two-run baseline.

## Explicitly not doing now

- Imitating a famous creator's exact persona or editing style.
- Voice cloning an arbitrary person.
- Using an unlicensed track, AI-generated music, or stock clip as "safe" merely
  because it was downloaded.
- Replacing human judgment with a large unattended agent swarm.
- Publishing a test or research run on YouTube until OAuth and thumbnail eligibility
  are explicitly verified.

## Verified operational snapshot (2026-12-22)

### Latest inspected production run

Run [`51020192997`](https://github.com/ojgauswami/utube-studio-engine/actions/runs/51020192997)
used commit `04fb067`, which predates current `main` commit `844d663`.
It failed during **preflight**, before Gemini generation, TTS, rendering, or
YouTube upload. The raised exception was `PreflightError`; both channel tokens
were missing the required
`https://www.googleapis.com/auth/youtube.force-ssl` scope. The service-account
Drive write check separately returned HTTP 403 `storageQuotaExceeded`, which
was handled as a warning and was not the run-stopping cause. The run's
`youtube-production-output-51020192997` and `youtube-production-history`
artifacts both exist and are not expired.

This run does not verify the newer Drive OAuth or Analytics-history changes
because it ran the older commit. At the time this note was updated, the Codespace
workspace had no `.env`, OAuth client JSON, or credential environment variables.
The user has an OAuth client file on a separate Windows desktop path, which this
Codespace cannot access until it is transferred into the workspace. The
available GitHub CLI session can read run metadata and artifacts but does not
have permission to manage Actions secrets. Never place tokens in source, logs,
or this document.

### Actions taken in the current revision

- Both workflows now pass `GDRIVE_OAUTH_JSON`; personal Drive OAuth takes
  priority over a service account in the engine. Configure that Actions secret
  using the owner-authorized Drive refresh token to use personal Drive storage.
- The production and learning workflows receive the Drive OAuth secret, and
  personal Drive OAuth can use the owner's storage; service-account writes to
  My Drive can fail with `storageQuotaExceeded`.
- `--analytics-only` no longer requires `GEMINI_API_KEY` and does not invoke
  Gemini generation.
- Malformed grounded script output now gets one regeneration attempt instead
  of three, limiting avoidable generation spend without relaxing QA checks.
- Commit `844d663` is pushed to `main`; compilation, workflow YAML parsing, and
  all 38 unit tests passed. No live workflow was dispatched, no YouTube upload
  was attempted, and no external model API was called for that change.

### Remaining account-side requirements and safe order

1. The OAuth client secret pasted in chat must be treated as exposed. Replace
   that OAuth client in Google Cloud and download a fresh Desktop-app client
   JSON. Do not reuse the pasted value or send the replacement to anyone.
2. From the user's Windows clone at
   `C:\Users\baps\Desktop\utube-studio-engine`, run `python auth_channels.py`
   after placing the new file there as `client_secret.json`. The Codespace
   cannot access that Windows path directly. Approve access for `@lonelead`,
   then `@factland420-c1v`, then the account that owns `utubeuploda`; confirm
   each displayed channel handle and ID. The channel tokens need
   `youtube.force-ssl`, upload, read, and Analytics scopes. The helper saves
   tokens in a local `.env`; do not commit or share it.
3. Ensure Actions secrets `YT_TOKEN_TECH_AI`, `YT_TOKEN_PSYCH_MINDSET`, and
   `GDRIVE_OAUTH_JSON` contain the newly authorized payloads; also verify
   `GDRIVE_ROOT_FOLDER_ID` and production's `GEMINI_API_KEY`. The service
   account secret `GDRIVE_SERVICE_ACCOUNT_JSON` is optional when using personal
   Drive OAuth. The helper can attempt to sync tokens using the user's locally
   authenticated GitHub CLI; this Codespace's GitHub credential cannot manage
   Actions secrets. If sync fails, update them in repository Settings → Secrets
   and variables → Actions. Never send secret values in chat.
4. Run the Analytics-only workflow first. It checks Drive and channel OAuth,
   makes no Gemini call, and cannot upload a video.
5. Only after that succeeds, run one-channel production test mode. Test mode is
   **not** a dry run: it can upload a private scheduled video and consume
   YouTube quota. Verify its artifact and YouTube status before scheduling
   regular production.

### Owner's product goal and current boundary

The intended product is a dependable, low-cost two-channel studio whose episodes
feel distinct, researched, well-edited, and credible—not repetitive AI slides
with synthetic narration presented as human. Channel identities, scripts, visual
layouts, voices, pacing, and music should be deliberately varied, while licensed
assets, factual grounding, audio/video QA, private-upload safeguards, local
artifact retention, and measurable audience feedback remain mandatory.

The system already has style/layout rotation, designed thumbnails, voice-first
audio mixing, grounded Gemini generation, Drive/local artifact handling, and an
Analytics-to-history feedback path. That is a foundation, not proof of
human-quality output or automatic growth. Edge TTS remains synthetic; analytics
are directional and do not yet collect CTR or detailed retention curves. The
goal is to minimize paid API use without claiming unlimited free generation;
analytics-only runs avoid Gemini, while production may incur Gemini charges.
No autonomous agent has permission to change code or publish a learned strategy
without deterministic QA and explicit gates.

Local data can be shared with this coding session only by opening the relevant
folder in this VS Code workspace or uploading non-secret files into it. Files on
the user's Windows desktop are not automatically visible here. Never upload
`.env`, OAuth client JSON, refresh tokens, API keys, or other credentials.

### Cost and learning boundaries

- Analytics-only uses YouTube API quota but no Gemini generation.
- Production uses grounded Gemini Search and may incur model charges. The
  generation path permits at most two semantic attempts; transient network
  retries remain bounded separately.
- No Groq request was made. A key shared in chat must be considered exposed
  and revoked; do not copy it into this repository or an unattended workflow.
- Learning is currently measured through per-video views, watch time, average
  duration/percentage, likes, comments, and subscriber changes. This is
  directional context, not proven causal optimization. CTR and detailed
  retention curves are absent, and the system does not autonomously promote
  code or publish a learned strategy without QA.

### Free & open-source stack research (2026-12-23)

- **Openverse API (implemented as zero-key CC0 B-roll fallback):**
  `https://api.openverse.org/v1/images/` requires no API key for read-only
  search and filters strictly to `license=cc0,pdm`. When `PEXELS_API_KEY` and
  `PIXABAY_API_KEY` are unset, `engine.py` now fetches a CC0/public-domain
  image and renders an 8-second Ken Burns pan/zoom `1920x1080` clip via FFmpeg.
- **Kokoro ONNX (`kokoro-onnx`, MIT code / Apache-2.0 weights):** ~80 MB INT8 /
  ~300 MB FP32 neural TTS that runs near or faster than real-time on CPU—the
  strongest drop-in open-source upgrade candidate to replace `edge-tts` once
  model caching and a blind listening check are added.
- **Manim Community (`manim`, MIT):** Programmatic Python animation engine
  for technical/AI diagrams and math explainers (best suited for an optional
  local/containerized stage due to Cairo/LaTeX dependencies).
- **Chatterbox TTS (MIT, `resemble-ai/chatterbox`):** Archived by Resemble AI
  and GPU-oriented; not recommended for CPU-only GitHub Actions runners.
