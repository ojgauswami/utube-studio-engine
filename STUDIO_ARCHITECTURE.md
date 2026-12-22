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
  voice generation, dubbing, transcription, cloning. Strong fit for authorized
  voice assets, but self-hosted GPU or Mac/Linux hardware is required.
- [ACE-Step 1.5](https://github.com/ACE-Music/ACE-Step-1.5) — MIT local music
  generation. Useful only as an optional custom-BGM source; verify the model
  license, generated-track policy, and avoid voice/music that is not cleared.
- [legible-film](https://github.com/JamesDimachkie/legible-film) — Apache-2.0
  transcript-driven editing and delivery checks. Its methods can inform a future
  transcript-cut and quality-check stage.
- [make-the-film](https://github.com/JamesDimachkie/make-the-film) — Apache-2.0
  motion-piece workflows. Its brief-driven editing patterns are more relevant
  than simply copying a visual template.
- [Paperclip](https://github.com/paperclipai/paperclip) — MIT agent operations
  and team management. A future control plane, not a dependency for current
  rendering. It can manage producer/editor/voice/growth jobs once the workflow
  has stable interfaces.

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
3. Do not change multiple variables after one weak result.
4. Require at least a small measured baseline before declaring a winner.
5. Keep failed experiments, not just successes, in the ledger.
6. Never optimize a psychology channel toward fear, shame, or manipulation.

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
