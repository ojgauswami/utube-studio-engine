import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

import engine
from templates import build_motion_html, build_shorts_html, build_thumbnail_html


class MockDriveHttpError(Exception):
    def __init__(self, status, content):
        super().__init__(content.decode("utf-8"))
        self.resp = SimpleNamespace(status=status)
        self.content = content


class EnginePreflightTests(unittest.TestCase):
    def test_channel_role_catalog_has_four_specialist_roles(self):
        for channel in ("01_TECH_AI_CHANNEL", "02_PSYCH_MINDSET_CHANNEL"):
            roles = engine.STUDIO_ROLES[channel]
            self.assertEqual(
                set(roles),
                {"producer", "editor", "voice", "growth"},
            )

    def test_video_analytics_merge_updates_only_matching_channel(self):
        history = {
            "runs": [
                {
                    "channel": "01_TECH_AI_CHANNEL",
                    "video_id": "tech-video",
                },
                {
                    "channel": "02_PSYCH_MINDSET_CHANNEL",
                    "video_id": "psych-video",
                },
            ]
        }
        measurements = {
            "tech-video": {
                "status": "measured",
                "views": 125,
                "averageViewPercentage": 44.2,
            }
        }

        self.assertTrue(
            engine.merge_video_analytics(
                history, "01_TECH_AI_CHANNEL", measurements
            )
        )
        self.assertEqual(
            history["runs"][0]["youtube_analytics"]["views"],
            125,
        )
        self.assertNotIn("youtube_analytics", history["runs"][1])

    def test_prompt_history_includes_measured_youtube_analytics(self):
        context = engine.history_prompt_context(
            [
                {
                    "channel": "01_TECH_AI_CHANNEL",
                    "title": "A useful systems video",
                    "youtube_analytics": {
                        "status": "measured",
                        "views": 125,
                        "averageViewPercentage": 44.2,
                    },
                },
                {
                    "channel": "02_PSYCH_MINDSET_CHANNEL",
                    "title": "Other channel video",
                    "youtube_analytics": {"status": "measured", "views": 10},
                },
            ],
            "01_TECH_AI_CHANNEL",
        )

        self.assertEqual(len(context), 1)
        self.assertEqual(
            context[0]["youtube_analytics"]["averageViewPercentage"],
            44.2,
        )

    def test_decodes_raw_and_base64_channel_tokens(self):
        payload = {"refresh_token": "placeholder", "channel_id": "UC_test"}
        raw = json.dumps(payload)
        encoded = "base64:" + base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

        self.assertEqual(engine.decode_channel_token(raw), payload)
        self.assertEqual(engine.decode_channel_token(encoded), payload)

    def test_preflight_validates_drive_and_both_channels(self):
        token = json.dumps({"refresh_token": "placeholder"})
        env = {
            "GDRIVE_ROOT_FOLDER_ID": "drive-folder-id",
            "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps({"type": "service_account"}),
            "GEMINI_API_KEY": "placeholder",
            "YT_TOKEN_TECH_AI": token,
            "YT_TOKEN_PSYCH_MINDSET": "base64:" + base64.urlsafe_b64encode(token.encode()).decode().rstrip("="),
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(engine, "get_drive_service", return_value=object()) as get_drive,
            mock.patch.object(engine, "validate_drive_root") as validate_drive,
            mock.patch.object(engine, "validate_youtube_oauth", return_value=True) as validate_youtube,
        ):
            drive, root = engine.preflight()

        self.assertIs(drive, get_drive.return_value)
        self.assertEqual(root, "drive-folder-id")
        validate_drive.assert_called_once_with(drive, root)
        self.assertEqual(validate_youtube.call_count, 2)

    def test_analytics_preflight_does_not_require_gemini_api_key(self):
        token = json.dumps({"refresh_token": "placeholder"})
        env = {
            "GDRIVE_ROOT_FOLDER_ID": "drive-folder-id",
            "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps({"type": "service_account"}),
            "YT_TOKEN_TECH_AI": token,
            "YT_TOKEN_PSYCH_MINDSET": token,
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(engine, "get_drive_service", return_value=object()) as get_drive,
            mock.patch.object(engine, "validate_drive_root"),
            mock.patch.object(engine, "validate_youtube_oauth", return_value=True),
        ):
            drive, root = engine.preflight(require_gemini=False)

        self.assertIs(drive, get_drive.return_value)
        self.assertEqual(root, "drive-folder-id")

    def test_personal_drive_oauth_credentials_take_priority_over_service_account(self):
        oauth = {
            "client_id": "drive-client",
            "client_secret": "drive-secret",
            "refresh_token": "drive-refresh",
        }
        encoded = "base64:" + base64.urlsafe_b64encode(
            json.dumps(oauth).encode()
        ).decode().rstrip("=")
        credentials = mock.Mock()
        with (
            mock.patch.dict(
                os.environ,
                {
                    "GDRIVE_OAUTH_JSON": encoded,
                    "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps(
                        {"type": "service_account"}
                    ),
                },
                clear=True,
            ),
            mock.patch.object(
                engine.oauth_credentials,
                "Credentials",
                return_value=credentials,
            ),
            mock.patch.object(engine, "build", return_value=object()) as build,
        ):
            drive = engine.get_drive_service()

        build.assert_called_once()
        credentials.refresh.assert_called_once()
        self.assertIsNotNone(drive)

    def test_grounded_gemini_config_requests_google_search(self):
        config = engine.grounded_generation_config()

        self.assertEqual(len(config.tools), 1)
        self.assertIsNotNone(config.tools[0].google_search)

    def test_grounding_requires_two_unique_web_sources(self):
        response = SimpleNamespace(candidates=[SimpleNamespace(
            grounding_metadata=SimpleNamespace(grounding_chunks=[
                SimpleNamespace(web=SimpleNamespace(
                    title="Source one", uri="https://example.com/one"
                )),
                SimpleNamespace(web=SimpleNamespace(
                    title="Duplicate", uri="https://example.com/one"
                )),
                SimpleNamespace(web=SimpleNamespace(
                    title="Source two", uri="https://example.com/two"
                )),
            ])
        )])

        self.assertEqual(
            engine.extract_grounding_sources(response),
            [
                {"title": "Source one", "url": "https://example.com/one"},
                {"title": "Source two", "url": "https://example.com/two"},
            ],
        )
        with self.assertRaisesRegex(ValueError, "at least two"):
            engine.extract_grounding_sources(SimpleNamespace(candidates=[]))

    def test_preflight_rejects_drive_alias_before_network_calls(self):
        token = json.dumps({"refresh_token": "placeholder"})
        env = {
            "GDRIVE_ROOT_FOLDER_ID": ".",
            "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps({"type": "service_account"}),
            "GEMINI_API_KEY": "placeholder",
            "YT_TOKEN_TECH_AI": token,
            "YT_TOKEN_PSYCH_MINDSET": token,
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(engine, "get_drive_service") as get_drive,
        ):
            with self.assertRaisesRegex(RuntimeError, "Drive alias"):
                engine.preflight()
        get_drive.assert_not_called()

    def test_oauth_preflight_refreshes_and_matches_expected_channel_id(self):
        channel = "01_TECH_AI_CHANNEL"
        channel_id = engine.EXPECTED_CHANNEL_IDS[channel]
        token = {
            "refresh_token": "placeholder",
            "channel_handle": "@lonelead",
            "channel_id": channel_id,
            "scopes": sorted(engine.REQUIRED_YOUTUBE_SCOPES),
        }
        credentials = mock.Mock()
        request = mock.Mock()
        request.execute.return_value = {"items": [{"id": channel_id}]}
        youtube = mock.Mock()
        youtube.channels.return_value.list.return_value = request

        with (
            mock.patch.dict(os.environ, {"YT_TOKEN_TECH_AI": json.dumps(token)}, clear=True),
            mock.patch.object(engine.oauth_credentials.Credentials, "from_authorized_user_info", return_value=credentials),
            mock.patch.object(engine, "build", return_value=youtube),
        ):
            self.assertTrue(engine.validate_youtube_oauth(channel))

        credentials.refresh.assert_called_once()

    def test_oauth_preflight_requires_scope_for_safe_video_cleanup(self):
        token = {
            "refresh_token": "placeholder",
            "channel_handle": "@lonelead",
            "channel_id": engine.EXPECTED_CHANNEL_IDS["01_TECH_AI_CHANNEL"],
            "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
        }
        with (
            mock.patch.dict(os.environ, {"YT_TOKEN_TECH_AI": json.dumps(token)}, clear=True),
            mock.patch.object(engine, "build") as build,
        ):
            with self.assertRaisesRegex(RuntimeError, "youtube.force-ssl"):
                engine.validate_youtube_oauth("01_TECH_AI_CHANNEL")
        build.assert_not_called()

    def test_retry_uses_backoff_for_transient_failures(self):
        response = mock.Mock()
        response.status = 503
        error = RuntimeError("temporary server failure")
        error.resp = response
        operation = mock.Mock(side_effect=[error, error, "ok"])

        with mock.patch.object(engine.time, "sleep") as sleep:
            self.assertEqual(engine.retry_call(operation, "mock API"), "ok")

        self.assertEqual(operation.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2])

    def test_speech_synthesis_passes_negative_rate_and_pitch_as_single_cli_args(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = os.path.join(directory, "voice.mp3")

            def create_audio(command, **_kwargs):
                with open(output_path, "wb") as audio:
                    audio.write(b"audio")
                return SimpleNamespace(returncode=0)

            with (
                mock.patch.object(engine.subprocess, "run", side_effect=create_audio) as run,
                mock.patch.object(engine, "media_duration", return_value=2.0),
            ):
                engine.synthesize_speech(
                    "Test narration", "en-US-AndrewNeural", output_path,
                    rate="-4%", pitch="-2Hz",
                )

        command = run.call_args.args[0]
        self.assertIn("--rate=-4%", command)
        self.assertIn("--pitch=-2Hz", command)

    def test_drive_preflight_warns_and_continues_on_storage_quota_error(self):
        quota_error = MockDriveHttpError(
            403,
            b'{"error":{"errors":[{"reason":"storageQuotaExceeded","message":"Service Accounts do not have storage quota"}]}}',
        )
        drive = mock.Mock()
        drive.files.return_value.get.return_value.execute.return_value = {
            "id": "root-id",
            "name": "utubeuploda",
            "mimeType": "application/vnd.google-apps.folder",
        }
        drive.files.return_value.create.return_value.execute.side_effect = quota_error
        token = json.dumps({"refresh_token": "placeholder"})
        env = {
            "GDRIVE_ROOT_FOLDER_ID": "root-id",
            "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps({"type": "service_account"}),
            "GEMINI_API_KEY": "placeholder",
            "YT_TOKEN_TECH_AI": token,
            "YT_TOKEN_PSYCH_MINDSET": token,
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(engine, "get_drive_service", return_value=drive),
            mock.patch.object(engine, "MediaFileUpload"),
            mock.patch.object(engine, "validate_youtube_oauth", return_value=True),
            mock.patch("builtins.print") as print_mock,
        ):
            result = engine.preflight()

        warnings = [call.args[0] for call in print_mock.call_args_list]
        self.assertTrue(any("PREFLIGHT WARN" in line for line in warnings))
        self.assertTrue(any("storageQuotaExceeded" in line for line in warnings))
        self.assertIs(result[0], drive)

    def test_drive_file_upload_returns_none_on_quota_or_permission_403(self):
        errors = (
            b'{"error":{"errors":[{"reason":"storageQuotaExceeded","message":"quota exceeded"}]}}',
            b'{"error":{"errors":[{"reason":"insufficientFilePermissions","message":"permission denied"}]}}',
        )
        for error_content in errors:
            with self.subTest(error=error_content):
                drive = mock.Mock()
                drive.files.return_value.create.return_value.execute.side_effect = MockDriveHttpError(
                    403, error_content
                )
                with (
                    mock.patch.object(engine, "MediaFileUpload"),
                    mock.patch("builtins.print") as print_mock,
                ):
                    result = engine.upload_or_update_file(
                        drive, "asset.mp4", "asset.mp4", "folder-id", "video/mp4"
                    )

                self.assertIsNone(result)
                self.assertTrue(any(
                    "DRIVE WARNING" in call.args[0]
                    for call in print_mock.call_args_list
                ))
                kwargs = drive.files.return_value.create.call_args.kwargs
                self.assertTrue(kwargs["supportsAllDrives"])

    def test_local_output_asset_is_copied(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "render.mp4")
            output = os.path.join(directory, "output")
            with open(source, "wb") as file:
                file.write(b"video")

            target = engine.save_output_file(source, output, "final.mp4")

            with open(target, "rb") as file:
                self.assertEqual(file.read(), b"video")

    def test_style_rotation_changes_persona_hook_and_pacing(self):
        previous = {
            "channel": "01_TECH_AI_CHANNEL",
            "outcome": "success",
            "style_id": "deep_dive_breakdown",
            "hook_formula": "hidden-system-reveal",
            "pacing_id": "layered-investigation",
        }
        style = engine.select_episode_style("01_TECH_AI_CHANNEL", [previous])

        self.assertNotEqual(style["style_id"], previous["style_id"])
        self.assertNotEqual(style["hook_formula"], previous["hook_formula"])
        self.assertNotEqual(style["pacing_id"], previous["pacing_id"])
        self.assertIn(style, engine.styles_catalog["01_TECH_AI_CHANNEL"])

    def test_style_rotation_avoids_the_last_failed_attempt_and_notes_its_stage(self):
        previous = {
            "channel": "01_TECH_AI_CHANNEL",
            "outcome": "failure",
            "stage": "tts",
            "style_id": "deep_dive_breakdown",
            "hook_formula": "hidden-system-reveal",
            "pacing_id": "layered-investigation",
            "failure_reason": "speech synthesis failed",
            "title": "The last attempted topic",
        }

        style = engine.select_episode_style("01_TECH_AI_CHANNEL", [previous])
        notes = engine.build_improvement_notes(style, [previous], "01_TECH_AI_CHANNEL")

        self.assertNotEqual(style["style_id"], previous["style_id"])
        self.assertNotEqual(style["hook_formula"], previous["hook_formula"])
        self.assertNotEqual(style["pacing_id"], previous["pacing_id"])
        self.assertIn("failed at tts", notes)
        self.assertIn("title is excluded", notes)
        self.assertNotIn("Tightened narration", notes)

    def test_script_validation_enforces_style_chapter_count(self):
        data = {
            "title": "Small Models Surprise Experts",
            "slug": "small-models-surprise",
            "description": "A concise explanation.",
            "tags": ["AI"],
            "chapters": [
                {
                    "heading": "The setup",
                    "takeaway": "Look closely.",
                    "kpi_value": "1",
                    "kpi_label": "signal",
                    "narration": "A clear explanation.",
                },
            ],
        }

        with self.assertRaisesRegex(ValueError, "exactly 2 chapters"):
            engine.validate_script_data(data, expected_chapters=2)

    def test_script_validation_rejects_unverified_specific_numbers(self):
        data = {
            "title": "How a Pull Request Broke the System",
            "slug": "pull-request-broke-system",
            "description": "A grounded explanation.",
            "tags": ["software"],
            "chapters": [{
                "heading": "The failure",
                "takeaway": "A missing await caused a leak.",
                "kpi_value": "1.8 GB",
                "kpi_label": "Heap usage",
                "narration": "The change used PR 142.",
            }],
        }

        with self.assertRaisesRegex(ValueError, "unverified exact number"):
            engine.validate_script_data(data)

    def test_script_validation_allows_groundable_versioned_product_names(self):
        data = {
            "title": "Why GPT-4 Changes Systems",
            "slug": "why-gpt4-changes-systems",
            "description": "A sourced explanation of GPT-4.",
            "tags": ["AI"],
            "chapters": [{
                "heading": "Model versions",
                "takeaway": "Version names need precise context.",
                "kpi_value": "",
                "kpi_label": "",
                "narration": "The sources describe GPT-4 in context.",
            }],
        }

        self.assertIs(engine.validate_script_data(data), data)

    def test_script_validation_rejects_cliches_instead_of_deleting_words(self):
        data = {
            "title": "The Hidden Pattern Behind Better Systems",
            "slug": "hidden-pattern-better-systems",
            "description": "A grounded explanation.",
            "tags": ["software"],
            "chapters": [{
                "heading": "Look closer",
                "takeaway": "The detail changes the result.",
                "kpi_value": "",
                "kpi_label": "",
                "narration": "Let's delve into the reason.",
            }],
        }

        with self.assertRaisesRegex(ValueError, "canned AI phrase"):
            engine.validate_script_data(data)

    def test_description_replaces_model_chapters_with_one_timed_chapter_list(self):
        data = {
            "description": (
                "A researched overview.\n\nChapters:\n"
                "00:00 - The invented time\n00:15 - Another invented time\n\n"
                "Subscribe for more."
            ),
            "tags": ["software"],
            "sources": [{"title": "Official reference", "url": "https://example.com/docs"}],
        }
        description = engine.build_seo_description(data, [{
            "start": 0.0, "heading": "Verified opening",
        }])

        self.assertEqual(description.count("Chapters:"), 1)
        self.assertIn("00:00 Verified opening", description)
        self.assertNotIn("The invented time", description)
        self.assertIn("https://example.com/docs", description)

    def test_bgm_rotation_skips_tracks_used_in_recent_runs(self):
        tracks = [{"name": "tech_drive.mp3"}, {"name": "soft_lofi.mp3"}]
        history = [
            {"bgm_file": "tech_drive.mp3"},
            {"bgm_file": "soft_lofi.mp3"},
        ]

        self.assertIsNone(engine.choose_bgm_track(tracks, "tech", history))
        chosen = engine.choose_bgm_track(
            tracks, "tech", [{"bgm_file": "soft_lofi.mp3"}]
        )
        self.assertEqual(chosen["name"], "tech_drive.mp3")

    def test_audio_mix_is_voice_first_and_uses_restrained_ducked_music(self):
        music_graph = engine.audio_filter_graph(True)
        voice_only_graph = engine.audio_filter_graph(False)

        self.assertIn("[music][voice_sidechain]sidechaincompress", music_graph)
        self.assertIn("[2:a]volume=0.035[music]", music_graph)
        self.assertIn("loudnorm=I=-16.0:LRA=7:TP=-1.5", music_graph)
        self.assertIn("alimiter=limit=0.84:level=false", music_graph)
        self.assertIn("highpass=f=70", voice_only_graph)
        self.assertNotIn("sidechaincompress", voice_only_graph)

    def test_audio_quality_measurement_reads_ffmpeg_loudnorm_report(self):
        result = SimpleNamespace(
            stderr=(
                'video decode log\n{\n  "input_i" : "-16.20",\n'
                '  "input_tp" : "-1.60"\n}\n'
            )
        )
        with mock.patch.object(engine.subprocess, "run", return_value=result) as run:
            measured = engine.measure_audio_quality("episode.mp4")

        self.assertEqual(measured, {"integrated_lufs": -16.2, "true_peak_dbtp": -1.6})
        self.assertIn("loudnorm=I=-16.0:LRA=7:TP=-1.5:print_format=json", run.call_args.args[0])

    def test_visual_layout_plan_mixes_scenes(self):
        chapters = [{} for _ in range(5)]
        style = engine.styles_catalog["01_TECH_AI_CHANNEL"][0]

        plan = engine.build_chapter_layout_plan(chapters, style)

        self.assertEqual(len(plan), len(chapters))
        self.assertGreaterEqual(len(set(plan)), 5)
        self.assertEqual(plan[0], "kinetic_hook")
        self.assertEqual(plan[-1], "closing_punchline")

    def test_scene_html_contains_micro_cuts_and_word_sync(self):
        chapter = {
            "heading": "A useful shift",
            "takeaway": "Notice the evidence.",
            "kpi_value": "42%",
            "kpi_label": "Measured",
            "narration": "Notice the evidence now.",
            "start": 0.0,
            "end": 10.0,
        }
        html = build_motion_html(
            {"title": "The Hidden Pattern"},
            [chapter],
            {"bg": "#101010", "accent": "#00ffcc", "text": "#ffffff"},
            "architecture_flowchart",
            "TEST",
            [{"word": "Notice", "start": 0.0, "end": 0.4}],
            ["kinetic_hook"],
            "Test Persona",
        )

        self.assertIn('Math.floor((t-active.start)/4.5)', html)
        self.assertIn("const WORDS", html)
        self.assertIn("layout-kinetic_hook", html)
        self.assertIn("${heading}", html)
        self.assertIn("${takeaway}", html)
        self.assertNotIn("THE REAL", html)
        self.assertNotIn("REMEMBER", html)

    def test_episode_narration_is_one_neutral_continuous_tts_call(self):
        chapters = [
            {"narration": "First part."},
            {"narration": "Second part."},
        ]
        with (
            tempfile.TemporaryDirectory() as directory,
            mock.patch.object(
                engine, "synthesize_speech", return_value="en-US-AndrewNeural"
            ) as synthesize,
            mock.patch.object(engine.subprocess, "run") as run,
            mock.patch.object(engine, "media_duration", return_value=2.0),
        ):
            output_path = os.path.join(directory, "voice.wav")
            actual_voice = engine.synthesize_episode_narration(
                chapters, "en-US-AndrewNeural", output_path, directory
            )

        synthesize.assert_called_once_with(
            "First part.\n\nSecond part.",
            "en-US-AndrewNeural",
            os.path.join(directory, "episode_narration.mp3"),
            rate="+0%",
            pitch="+0Hz",
        )
        self.assertIn("-ar", run.call_args.args[0])
        self.assertIn("48000", run.call_args.args[0])
        self.assertEqual(actual_voice, "en-US-AndrewNeural")

    def test_thumbnail_layouts_have_distinct_design_markers(self):
        theme = {"bg": "#101010", "accent": "#00ffcc", "text": "#ffffff"}
        variants = {
            layout: build_thumbnail_html("One Clear Big Hook", "TEST", theme, layout, "42%")
            for layout in ("giant_contrast", "split_before_after", "versus", "dark_stat")
        }

        self.assertEqual(len(set(variants.values())), 4)
        self.assertIn("BEFORE", variants["split_before_after"])
        self.assertIn("VS", variants["versus"])
        self.assertIn("42%", variants["dark_stat"])

    def test_dark_stat_thumbnail_falls_back_when_no_verified_metric_exists(self):
        chapters = [{"kpi_value": "", "heading": "A useful shift"}]

        self.assertEqual(
            engine.episode_thumbnail_layout("dark_stat", chapters),
            "giant_contrast",
        )
        self.assertEqual(
            engine.episode_thumbnail_layout("dark_stat", [{"kpi_value": "42%"}]),
            "dark_stat",
        )


class EngineOutputTests(unittest.TestCase):
    def test_dedicated_thumbnail_is_validated_as_1280_by_720_jpeg(self):
        class FakePage:
            def goto(self, _url):
                pass

            def screenshot(self, path, **_kwargs):
                with open(path, "wb") as file:
                    file.write(b"mocked-jpeg-data")

        class FakeBrowser:
            def new_page(self, **_kwargs):
                return FakePage()

            def close(self):
                pass

        class FakeChromium:
            def launch(self):
                return FakeBrowser()

        class FakePlaywright:
            chromium = FakeChromium()

        class FakePlaywrightContext:
            def __enter__(self):
                return FakePlaywright()

            def __exit__(self, *_args):
                return False

        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "thumbnail.jpg")
            probe = {
                "streams": [{
                    "codec_type": "video", "codec_name": "mjpeg",
                    "width": 1280, "height": 720,
                }]
            }
            with (
                mock.patch.object(engine, "sync_playwright", return_value=FakePlaywrightContext()),
                mock.patch.object(engine, "ffprobe_json", return_value=probe),
            ):
                engine.create_custom_thumbnail(
                    {"title": "Why Small Models Surprise Experts"},
                    {"bg": "#101010", "accent": "#00ffcc", "text": "#ffffff"},
                    "TECH AND AI",
                    output,
                )
            self.assertTrue(os.path.getsize(output) > 0)
            self.assertLessEqual(os.path.getsize(output), 2_000_000)

    def test_metadata_requires_future_utc_schedule_and_complete_details(self):
        data = {"title": "Why This System Works", "description": "Chapters and CTA", "tags": ["systems"]}
        future = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        engine.validate_youtube_metadata(data, "28", future)

        with self.assertRaisesRegex(ValueError, "future UTC"):
            engine.validate_youtube_metadata(
                data, "28",
                (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
        with self.assertRaisesRegex(ValueError, "under 70"):
            engine.validate_youtube_metadata({**data, "title": "x" * 70}, "28", future)

    def test_failed_thumbnail_upload_deletes_new_youtube_video(self):
        token = {
            "channel_handle": "@lonelead",
            "channel_id": engine.EXPECTED_CHANNEL_IDS["01_TECH_AI_CHANNEL"],
            "scopes": sorted(engine.REQUIRED_YOUTUBE_SCOPES),
        }
        channel_request = mock.Mock()
        channel_request.execute.return_value = {"items": [{"id": token["channel_id"]}]}
        insert_request = mock.Mock()
        insert_request.execute.return_value = {"id": "new-video-id"}
        thumbnail_request = mock.Mock()
        thumbnail_request.execute.side_effect = RuntimeError("thumbnail rejected")
        delete_request = mock.Mock()
        youtube = mock.Mock()
        youtube.channels.return_value.list.return_value = channel_request
        youtube.videos.return_value.insert.return_value = insert_request
        youtube.thumbnails.return_value.set.return_value = thumbnail_request
        youtube.videos.return_value.delete.return_value = delete_request
        future = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = {"title": "Why This System Works", "description": "Description", "tags": ["systems"]}
        run_record = {}

        with (
            mock.patch.dict(os.environ, {"YT_TOKEN_TECH_AI": json.dumps(token)}, clear=True),
            mock.patch.object(engine.oauth_credentials.Credentials, "from_authorized_user_info", return_value=object()),
            mock.patch.object(engine, "build", return_value=youtube),
            mock.patch.object(engine, "MediaFileUpload", return_value=object()),
        ):
            with self.assertRaisesRegex(RuntimeError, "private unscheduled video.*deleted"):
                engine.schedule_youtube_upload(
                    "YT_TOKEN_TECH_AI", "@lonelead", "video.mp4", "thumbnail.jpg",
                    data, "28", future, run_record,
                )

        youtube.videos.return_value.delete.assert_called_once_with(id="new-video-id")
        delete_request.execute.assert_called_once()
        self.assertEqual(run_record["video_id"], "new-video-id")
        self.assertEqual(run_record["stage"], "youtube_thumbnail_upload")
        body = youtube.videos.return_value.insert.call_args.kwargs["body"]
        self.assertEqual(body["snippet"]["categoryId"], "28")
        self.assertEqual(body["snippet"]["defaultLanguage"], "en")
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertNotIn("publishAt", body["status"])
        youtube.videos.return_value.update.assert_not_called()

    def test_quality_gate_requires_grounded_sources_and_48khz_stereo_aac(self):
        future = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for sample_rate, frame_rate, expected_failure in (
            ("48000", "24/1", False),
            ("96000", "24/1", True),
            ("48000", "12/1", True),
        ):
            with self.subTest(sample_rate=sample_rate, frame_rate=frame_rate), tempfile.TemporaryDirectory() as directory:
                thumbnail = os.path.join(directory, "thumbnail.jpg")
                with open(thumbnail, "wb") as file:
                    file.write(b"thumbnail")
                video_probe = {
                    "streams": [
                        {
                            "codec_type": "video", "codec_name": "h264",
                            "width": 1920, "height": 1080,
                            "avg_frame_rate": frame_rate,
                        },
                        {
                            "codec_type": "audio", "codec_name": "aac",
                            "sample_rate": sample_rate, "channels": 2,
                            "bit_rate": "384000",
                        },
                    ],
                }
                thumbnail_probe = {"streams": [{
                    "codec_type": "video", "codec_name": "mjpeg",
                    "width": 1280, "height": 720,
                }]}
                data = {
                    "title": "A Better Systems Explanation",
                    "description": "A researched description.",
                    "tags": ["systems"],
                    "sources": [
                        {"title": "Source one", "url": "https://example.com/one"},
                        {"title": "Source two", "url": "https://example.com/two"},
                    ],
                    "chapters": [{"narration": "A clear explanation."}],
                }
                with (
                    mock.patch.object(engine, "media_duration", return_value=30.0),
                    mock.patch.object(
                        engine, "ffprobe_json",
                        side_effect=[video_probe, thumbnail_probe],
                    ),
                    mock.patch.object(
                        engine, "measure_audio_quality",
                        return_value={"integrated_lufs": -16.2, "true_peak_dbtp": -1.6},
                    ),
                    mock.patch.object(
                        engine.subprocess, "run",
                        return_value=SimpleNamespace(returncode=0, stderr=""),
                    ),
                ):
                    if expected_failure:
                        with self.assertRaisesRegex(RuntimeError, "video_integrity"):
                            engine.run_quality_gates(
                                data, [{"start": 0.0, "end": 30.0}], "scene.html",
                                "voice.wav", "video.mp4", True, True, 30.0,
                                thumbnail, future,
                            )
                    else:
                        run_record = {}
                        self.assertEqual(
                            engine.run_quality_gates(
                                data, [{"start": 0.0, "end": 30.0}], "scene.html",
                                "voice.wav", "video.mp4", True, True, 30.0,
                                thumbnail, future, run_record,
                            ),
                            30.0,
                        )
                        self.assertEqual(run_record["integrated_lufs"], -16.2)
                        self.assertEqual(run_record["true_peak_dbtp"], -1.6)

    def test_quality_gate_rejects_audio_outside_loudness_or_true_peak_target(self):
        future = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for audio_measurements in (
            {"integrated_lufs": -21.0, "true_peak_dbtp": -1.6},
            {"integrated_lufs": -16.0, "true_peak_dbtp": -0.5},
        ):
            with self.subTest(audio_measurements=audio_measurements), tempfile.TemporaryDirectory() as directory:
                thumbnail = os.path.join(directory, "thumbnail.jpg")
                with open(thumbnail, "wb") as file:
                    file.write(b"thumbnail")
                video_probe = {
                    "streams": [
                        {
                            "codec_type": "video", "codec_name": "h264",
                            "width": 1920, "height": 1080,
                            "avg_frame_rate": "24/1",
                        },
                        {
                            "codec_type": "audio", "codec_name": "aac",
                            "sample_rate": "48000", "channels": 2,
                            "bit_rate": "384000",
                        },
                    ],
                }
                thumbnail_probe = {"streams": [{
                    "codec_type": "video", "codec_name": "mjpeg",
                    "width": 1280, "height": 720,
                }]}
                data = {
                    "title": "A Better Systems Explanation",
                    "description": "A researched description.",
                    "tags": ["systems"],
                    "sources": [
                        {"title": "Source one", "url": "https://example.com/one"},
                        {"title": "Source two", "url": "https://example.com/two"},
                    ],
                    "chapters": [{"narration": "A clear explanation."}],
                }
                with (
                    mock.patch.object(engine, "media_duration", return_value=30.0),
                    mock.patch.object(
                        engine, "ffprobe_json",
                        side_effect=[video_probe, thumbnail_probe],
                    ),
                    mock.patch.object(
                        engine, "measure_audio_quality", return_value=audio_measurements,
                    ),
                    mock.patch.object(
                        engine.subprocess, "run",
                        return_value=SimpleNamespace(returncode=0, stderr=""),
                    ),
                ):
                    with self.assertRaisesRegex(RuntimeError, "audio_mastering"):
                        engine.run_quality_gates(
                            data, [{"start": 0.0, "end": 30.0}], "scene.html",
                            "voice.wav", "video.mp4", True, True, 30.0,
                            thumbnail, future,
                        )

    def test_video_is_scheduled_only_after_custom_thumbnail_succeeds(self):
        token = {
            "channel_handle": "@lonelead",
            "channel_id": engine.EXPECTED_CHANNEL_IDS["01_TECH_AI_CHANNEL"],
            "scopes": sorted(engine.REQUIRED_YOUTUBE_SCOPES),
        }
        channel_request = mock.Mock()
        channel_request.execute.return_value = {"items": [{"id": token["channel_id"]}]}
        insert_request = mock.Mock()
        insert_request.execute.return_value = {"id": "new-video-id"}
        thumbnail_request = mock.Mock()
        update_request = mock.Mock()
        youtube = mock.Mock()
        youtube.channels.return_value.list.return_value = channel_request
        youtube.videos.return_value.insert.return_value = insert_request
        youtube.thumbnails.return_value.set.return_value = thumbnail_request
        youtube.videos.return_value.update.return_value = update_request
        future = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = {"title": "Why This System Works", "description": "Description", "tags": ["systems"]}

        with (
            mock.patch.dict(os.environ, {"YT_TOKEN_TECH_AI": json.dumps(token)}, clear=True),
            mock.patch.object(engine.oauth_credentials.Credentials, "from_authorized_user_info", return_value=object()),
            mock.patch.object(engine, "build", return_value=youtube),
            mock.patch.object(engine, "MediaFileUpload", return_value=object()),
        ):
            result = engine.schedule_youtube_upload(
                "YT_TOKEN_TECH_AI", "@lonelead", "video.mp4", "thumbnail.jpg",
                data, "28", future,
            )

        self.assertEqual(result, "new-video-id")
        update_request.execute.assert_called_once()
        update_body = youtube.videos.return_value.update.call_args.kwargs["body"]
        self.assertEqual(update_body["id"], "new-video-id")
        self.assertEqual(update_body["status"]["publishAt"], future)

    def test_style_selection_prefers_higher_retention_measured_style(self):
        history = [
            {
                "channel": "01_TECH_AI_CHANNEL",
                "style_id": "brutal_myth_bust",
                "hook_formula": "popular-belief-collision",
                "pacing_id": "claim-proof-reversal",
                "youtube_analytics": {
                    "status": "measured",
                    "averageViewPercentage": 62.5,
                    "estimatedMinutesWatched": 180.0,
                },
            },
            {
                "channel": "01_TECH_AI_CHANNEL",
                "style_id": "rapid_fire_tool_battle",
                "hook_formula": "head-to-head-challenge",
                "pacing_id": "rapid-comparison",
                "youtube_analytics": {
                    "status": "measured",
                    "averageViewPercentage": 28.0,
                    "estimatedMinutesWatched": 40.0,
                },
            },
            {
                "channel": "01_TECH_AI_CHANNEL",
                "style_id": "deep_dive_breakdown",
                "hook_formula": "hidden-system-reveal",
                "pacing_id": "layered-investigation",
            },
        ]
        chosen = engine.select_episode_style("01_TECH_AI_CHANNEL", history)
        self.assertEqual(chosen["style_id"], "brutal_myth_bust")

    def test_preflight_validates_drive_oauth_even_when_service_account_is_set(self):
        with mock.patch.dict(
            os.environ,
            {
                "GDRIVE_ROOT_FOLDER_ID": "folder-123",
                "GDRIVE_SERVICE_ACCOUNT_JSON": json.dumps({"type": "service_account"}),
                "GDRIVE_OAUTH_JSON": json.dumps({"client_id": "only-id"}),
                "YT_TOKEN_TECH_AI": "{}",
                "YT_TOKEN_PSYCH_MINDSET": "{}",
            },
            clear=True,
        ):
            with self.assertRaisesRegex(RuntimeError, "GDRIVE_OAUTH_JSON missing required key"):
                engine.check_required_environment(require_gemini=False)

    def test_stock_clip_falls_back_to_openverse_cc0_without_api_keys(self):
        api_payload = json.dumps({
            "results": [{"url": "https://example.org/cc0-diagram.jpg"}]
        }).encode("utf-8")

        class _FakeResponse:
            def __init__(self, body):
                self._body = body

            def read(self, *_args):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.dict(os.environ, {}, clear=True),
                mock.patch.object(
                    engine,
                    "urlopen",
                    side_effect=[_FakeResponse(api_payload), _FakeResponse(b"fake-jpg")],
                ),
                mock.patch.object(engine.subprocess, "run") as run_mock,
            ):
                clip = engine.fetch_stock_clip("neural network", tmp)

        self.assertIsNotNone(clip)
        self.assertTrue(clip.endswith("stock_broll.mp4"))
        run_mock.assert_called_once()

    def test_load_channel_skill_reads_markdown_mandate(self):
        skill = engine.load_channel_skill("01_TECH_AI_CHANNEL")
        self.assertIn("Producer Mandate", skill)
        self.assertIn("Kokoro", skill)

    def test_human_audio_override_takes_priority_over_tts(self):
        with tempfile.TemporaryDirectory() as tmp:
            override = os.path.join(tmp, "human.wav")
            out_wav = os.path.join(tmp, "out.wav")
            with open(override, "wb") as f:
                f.write(b"RIFF")
            with (
                mock.patch.object(engine.subprocess, "run") as run_mock,
                mock.patch.object(engine, "media_duration", return_value=12.5),
            ):
                voice = engine.synthesize_episode_narration(
                    [{"narration": "Hello world."}], "en-US-AndrewNeural", out_wav, tmp,
                    override_path=override,
                )
        self.assertEqual(voice, "human_override")
        run_mock.assert_called_once()

    def test_whisper_fallback_produces_proportional_word_timings(self):
        chapters = [{"narration": "One two three four"}]
        with mock.patch.object(engine, "transcribe_word_timestamps", side_effect=RuntimeError("boom")):
            words = engine.extract_word_timestamps_with_fallback("voice.wav", chapters, 4.0)
        self.assertEqual(len(words), 4)
        self.assertEqual(words[0]["start"], 0.0)
        self.assertEqual(words[-1]["end"], 4.0)

    def test_grounded_numeric_claim_allows_numbers_present_in_grounding_text(self):
        data = {
            "title": "How AI Grew Faster",
            "slug": "how-ai-grew-faster",
            "description": "Grounded breakdown.",
            "tags": ["ai"],
            "chapters": [{
                "heading": "Growth In 2026",
                "takeaway": "Adoption rose 42% across teams.",
                "kpi_value": "42%",
                "kpi_label": "ADOPTION",
                "narration": "In 2026, adoption reached 42% in surveyed teams.",
            }],
        }
        grounded = "Survey in 2026 showed 42% adoption across engineering teams."
        validated = engine.validate_script_data(data, expected_chapters=1, grounded_text=grounded)
        self.assertEqual(validated["chapters"][0]["kpi_value"], "42%")

    def test_shorts_html_contains_vertical_layout_and_word_sync(self):
        html_out = build_shorts_html(
            {"heading": "Hook", "takeaway": "Fast insight", "start": 0.0, "end": 15.0},
            engine.CHANNEL_SPECS["01_TECH_AI_CHANNEL"]["theme"],
            "TECH & AI WORKFLOWS",
            [{"word": "Hook", "start": 0.1, "end": 0.5}],
        )
        self.assertIn("width:1080px; height:1920px;", html_out)
        self.assertIn("window.updateFrame", html_out)

    def test_vision_critic_gate_rejects_defective_frames(self):
        ai = mock.Mock()
        ai.models.generate_content.return_value = mock.Mock(
            text='{"pass": false, "issues": ["black frame at 50%"]}'
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx in range(3):
                with open(os.path.join(tmp, f"critic_frame_{idx}.jpg"), "wb") as f:
                    f.write(b"x" * 5000)
            with mock.patch.object(engine.subprocess, "run"):
                with self.assertRaisesRegex(RuntimeError, "Vision Critic rejected"):
                    engine.run_vision_critic_gate(ai, "final.mp4", 30.0, tmp)

    def test_evolve_summarizes_channel_lessons_by_retention(self):
        import evolve
        history = {
            "runs": [
                {
                    "channel": "01_TECH_AI_CHANNEL",
                    "outcome": "success",
                    "style_id": "deep_dive_breakdown",
                    "youtube_analytics": {"status": "measured", "averageViewPercentage": 55.0, "estimatedMinutesWatched": 120.0},
                },
                {
                    "channel": "01_TECH_AI_CHANNEL",
                    "outcome": "failure",
                    "style_id": "brutal_myth_bust",
                },
            ]
        }
        ranked = evolve.summarize_channel_lessons(history, "01_TECH_AI_CHANNEL")
        self.assertEqual(ranked[0][2], "deep_dive_breakdown")
        self.assertEqual(ranked[1][4], 1)

    def test_notify_webhook_sends_telegram_and_discord_when_configured(self):
        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with (
            mock.patch.dict(
                os.environ,
                {
                    "TELEGRAM_BOT_TOKEN": "tg-tok",
                    "TELEGRAM_CHAT_ID": "12345",
                    "DISCORD_WEBHOOK_URL": "https://discord.example/hook",
                },
                clear=True,
            ),
            mock.patch.object(engine, "urlopen", return_value=_FakeResp()) as urlopen_mock,
        ):
            engine.notify_webhook("01_TECH_AI_CHANNEL", "Test Title", "vid-123")
        self.assertEqual(urlopen_mock.call_count, 2)

    def test_groq_fallback_parses_chat_completion_response(self):
        payload = json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}]}).encode("utf-8")

        class _FakeResp:
            def read(self):
                return payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with mock.patch.object(engine, "urlopen", return_value=_FakeResp()):
            out = engine.generate_groq_text("hello", "gsk-test")
        self.assertEqual(out, '{"ok": true}')

    def test_has_succeeded_today_prevents_duplicate_recovery_runs(self):
        runs = [
            {"channel": "01_TECH_AI_CHANNEL", "date": "2026-12-23", "outcome": "success"},
            {"channel": "02_PSYCH_MINDSET_CHANNEL", "date": "2026-12-23", "outcome": "failure"},
        ]
        self.assertTrue(engine.has_succeeded_today(runs, "01_TECH_AI_CHANNEL", "2026-12-23"))
        self.assertFalse(engine.has_succeeded_today(runs, "02_PSYCH_MINDSET_CHANNEL", "2026-12-23"))
        self.assertFalse(engine.has_succeeded_today(runs, "01_TECH_AI_CHANNEL", "2026-12-24"))

    def test_stage2_allows_research_only_staged_outcome_without_blocking_production(self):
        runs = [
            {"channel": "01_TECH_AI_CHANNEL", "date": "2026-12-23", "outcome": "research_staged"},
        ]
        self.assertFalse(engine.has_succeeded_today(runs, "01_TECH_AI_CHANNEL", "2026-12-23"))

    def test_github_models_generation_parses_openai_compatible_response(self):
        payload = json.dumps({"choices": [{"message": {"content": '{"title": "Test"}'}}]}).encode("utf-8")

        class _FakeResp:
            def read(self):
                return payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with mock.patch.object(engine, "urlopen", return_value=_FakeResp()):
            out = engine.generate_github_models_text("hello", "gh-tok")
        self.assertEqual(out, '{"title": "Test"}')

    def test_vision_critic_gate_falls_back_gracefully_on_api_429(self):
        ai = mock.Mock()
        ai.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
        with tempfile.TemporaryDirectory() as tmp:
            for idx in range(3):
                with open(os.path.join(tmp, f"critic_frame_{idx}.jpg"), "wb") as f:
                    f.write(b"x" * 5000)
            with mock.patch.object(engine.subprocess, "run"):
                engine.run_vision_critic_gate(ai, "final.mp4", 30.0, tmp)

    def test_fetch_chapter_brolls_returns_unique_per_chapter_uris(self):
        api_1 = json.dumps({"results": [{"url": "https://example.org/a.jpg"}]}).encode("utf-8")
        api_2 = json.dumps({"results": [{"url": "https://example.org/a.jpg"}, {"url": "https://example.org/b.jpg"}]}).encode("utf-8")

        class _FakeResp:
            def __init__(self, body):
                self._body = body

            def read(self, *_args):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        chapters = [
            {"heading": "First", "takeaway": "Alpha"},
            {"heading": "Second", "takeaway": "Beta"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(
                engine,
                "urlopen",
                side_effect=[_FakeResp(api_1), _FakeResp(b"imgA"), _FakeResp(api_2), _FakeResp(b"imgB")],
            ):
                uris = engine.fetch_chapter_brolls(chapters, tmp)
        self.assertEqual(len(uris), 2)
        self.assertTrue(all(u and u.startswith("file://") for u in uris))
        self.assertNotEqual(uris[0], uris[1])

    def test_motion_html_includes_gsap_and_active_word_captions(self):
        html_out = build_motion_html(
            {"title": "Test Title"},
            [{"heading": "H1", "takeaway": "T1", "narration": "Hello world", "start": 0.0, "end": 5.0}],
            {"bg": "#0A0E17", "accent": "#00F5D4", "text": "#F8FAFC"},
            "architecture_flowchart",
            "TECH & AI WORKFLOWS",
            [{"word": "Hello", "start": 0.1, "end": 0.5}],
            chapter_brolls=["file:///tmp/ch0.img"],
        )
        self.assertIn("gsap.min.js", html_out)
        self.assertIn("three.min.js", html_out)
        self.assertIn("CHAPTER_BROLLS", html_out)
        self.assertIn('class="word', html_out)

    def test_manim_scene_script_generates_valid_python_syntax(self):
        import manim_scenes
        src = manim_scenes.build_manim_scene_script(
            [{"heading": "Node Flow", "takeaway": "Data moves cleanly"}],
            engine.CHANNEL_SPECS["01_TECH_AI_CHANNEL"]["theme"],
        )
        compile(src, "manim_motion.py", "exec")
        self.assertIn("StudioMotionScene", src)


if __name__ == "__main__":
    unittest.main()
