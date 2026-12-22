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
