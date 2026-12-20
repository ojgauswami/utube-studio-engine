# utube-studio-engine

Dual-channel YouTube production pipeline for:

- `01_TECH_AI_CHANNEL`
- `02_PSYCH_MINDSET_CHANNEL`

## GitHub Actions setup

Add these repository secrets:

- `GEMINI_API_KEY`
- `GDRIVE_ROOT_FOLDER_ID`
- `GDRIVE_SERVICE_ACCOUNT_JSON`
- `YT_TOKEN_TECH_AI`
- `YT_TOKEN_PSYCH_MINDSET`

The service account must have Editor access to the Google Drive root folder.
The workflow runs at 08:00 IST and 10:00 IST and can also be started manually.

Manual runs default to a 45-second test render. Select a channel and run
`Dual-Channel Daily YouTube Autopilot` from the Actions tab.