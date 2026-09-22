"""Regression tests for the standalone MarkItDown bridge and plugin assets.

These tests use only the Python standard library. Network access, MarkItDown, OCR,
and media dependencies are intentionally mocked or avoided.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = PROJECT_ROOT / "converter_bridge.py"
MAIN_PATH = PROJECT_ROOT / "main.js"
LOCALES_DIR = PROJECT_ROOT / "locales"


def load_bridge():
    spec = importlib.util.spec_from_file_location("converter_bridge_under_test", BRIDGE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load converter_bridge.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bridge = load_bridge()


class ConverterBridgeUnitTests(unittest.TestCase):
    def test_safe_note_name_removes_invalid_characters_and_preserves_unicode(self):
        self.assertEqual(bridge.safe_note_name('报告: Q1/2026?'), "报告- Q1-2026-")
        self.assertEqual(bridge.safe_note_name("   "), "Untitled")
        self.assertEqual(bridge.safe_note_name("a   b"), "a b")

    def test_note_stem_for_local_path_and_url(self):
        self.assertEqual(bridge.note_stem_for_source("C:/source/My File.pdf"), "My File")
        self.assertEqual(bridge.note_stem_for_source("https://example.test/a%20file.html?q=1"), "a%20file.html")
        self.assertEqual(bridge.note_stem_for_source("https://example.test/"), "example.test")

    def test_unique_output_path_creates_numbered_names(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            (directory / "Report.md").write_text("one", encoding="utf-8")
            (directory / "Report-2.md").write_text("two", encoding="utf-8")
            self.assertEqual(bridge.unique_output_path(directory, "Report", False).name, "Report-3.md")
            self.assertEqual(bridge.unique_output_path(directory, "Report", True).name, "Report.md")

    def test_assert_inside_vault_rejects_escape(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            vault = Path(temp_dir) / "vault"
            vault.mkdir()
            bridge.assert_inside_vault(vault / "Imports", vault)
            with self.assertRaisesRegex(ValueError, "inside the vault"):
                bridge.assert_inside_vault(Path(temp_dir) / "outside", vault)

    def test_url_detection_accepts_only_http_urls(self):
        self.assertTrue(bridge.is_url("https://example.test/path"))
        self.assertTrue(bridge.is_url("http://example.test"))
        self.assertFalse(bridge.is_url("file:///tmp/document.pdf"))
        self.assertFalse(bridge.is_url("https:///missing-host"))

    def test_youtube_video_id_supports_common_url_forms(self):
        self.assertEqual(bridge.youtube_video_id("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(bridge.youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1"), "dQw4w9WgXcQ")
        self.assertEqual(bridge.youtube_video_id("https://youtube.com/shorts/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertIsNone(bridge.youtube_video_id("https://example.test/watch?v=dQw4w9WgXcQ"))
        self.assertFalse(bridge.is_youtube_url("https://youtube.com/watch?v=bad"))

    def test_bilibili_detection_and_identifiers(self):
        self.assertTrue(bridge.is_bilibili_url("https://www.bilibili.com/video/BV1xx411c7mD"))
        self.assertTrue(bridge.is_bilibili_url("https://b23.tv/abc"))
        self.assertFalse(bridge.is_bilibili_url("https://example.test/video/BV1xx411c7mD"))
        self.assertEqual(
            bridge.bilibili_video_identifiers("https://www.bilibili.com/video/BV1xx411c7mD?aid=123"),
            ("BV1xx411c7mD", "123"),
        )
        self.assertEqual(bridge.bilibili_video_identifiers("https://www.bilibili.com/video/av456"), (None, "456"))

    def test_text_cleaning_and_markup_stripping(self):
        self.assertEqual(bridge.clean_extracted_text(" a \r\n\r\n\r\n b\x00 "), "a\n\n b")
        self.assertEqual(bridge.strip_markup("<b>Hello</b> &amp; &quot;world&quot;"), 'Hello & "world"')

    def test_json3_vtt_and_xml_transcript_parsers(self):
        json3 = json.dumps({"events": [{"tStartMs": 1500, "segs": [{"utf8": "Hello "}, {"utf8": "world"}]}]})
        self.assertEqual(bridge.transcript_from_json3(json3), [{"start": 1.5, "text": "Hello world"}])
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<b>Hello</b>\n\n00:00:04.500 --> 00:00:05.000\nWorld\n"
        self.assertEqual(
            bridge.transcript_from_vtt(vtt),
            [{"start": 1.0, "text": "Hello"}, {"start": 4.5, "text": "World"}],
        )
        xml = '<transcript><text start="2.5">Hello &amp;amp; world</text></transcript>'
        self.assertEqual(bridge.transcript_from_xml(xml), [{"start": 2.5, "text": "Hello & world"}])

    def test_timestamp_and_markdown_formatting(self):
        self.assertEqual(bridge.format_timestamp(65), "01:05")
        self.assertEqual(bridge.format_timestamp(3661), "01:01:01")
        self.assertEqual(
            bridge.markdown_for_youtube_transcript([{"start": 1, "text": "  Hello  "}, {"start": 2, "text": ""}]),
            "- `00:01` Hello",
        )

    def test_subtitle_preference_selection(self):
        track, label = bridge.pick_subtitle_track(
            {
                "subtitles": {"en": [{"url": "https://example.test/en", "ext": "vtt"}]},
                "automatic_captions": {"zh": [{"url": "https://example.test/zh", "ext": "json3"}]},
            }
        )
        self.assertEqual(track["url"], "https://example.test/en")
        self.assertEqual(label, "en (manual, yt-dlp)")
        subtitle, label = bridge.select_bilibili_subtitle([
            {"lan": "zh-Hans", "lan_doc": "简体中文"},
            {"lan": "en", "lan_doc": "English"},
        ])
        self.assertEqual(subtitle["lan"], "zh-Hans")
        self.assertEqual(label, "简体中文")

    def test_write_note_emits_frontmatter_and_does_not_escape_output_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = bridge.write_note("source.txt", "Body", Path(temp_dir), False, "test converter", "Test Note")
            content = output.read_text(encoding="utf-8")
            self.assertEqual(output.name, "Test Note.md")
            self.assertIn("source_file: \"source.txt\"", content)
            self.assertIn("converter: \"test converter\"", content)
            self.assertTrue(content.endswith("# Test Note\n\nBody\n"))

    def test_iter_directory_files_obeys_recursive_flag(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "top.txt").write_text("top", encoding="utf-8")
            (root / "ignore.bin").write_bytes(b"x")
            nested = root / "nested"
            nested.mkdir()
            (nested / "child.md").write_text("child", encoding="utf-8")
            self.assertEqual([item.name for item in bridge.iter_directory_files(root, False)], ["top.txt"])
            self.assertEqual([item.name for item in bridge.iter_directory_files(root, True)], ["child.md", "top.txt"])

    def test_convert_zip_recursively_converts_supported_entries(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "files.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("nested/example.txt", "hello")
                archive.writestr("ignored.bin", "ignore")
            with mock.patch.object(bridge, "convert_content", return_value=("Converted", "test converter")):
                markdown, converter = bridge.convert_zip(archive_path, None, Path(temp_dir) / "missing.swift")
            self.assertEqual(converter, "zip recursive bridge")
            self.assertIn("## nested/example.txt", markdown)
            self.assertIn("Converted", markdown)
            self.assertNotIn("ignored.bin", markdown)

    def test_convert_one_reports_missing_unsupported_and_empty_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            kwargs = {"output_dir": root, "overwrite": False, "recursive": True, "tools_dir": None, "ocr_script": root / "ocr.swift"}
            self.assertEqual(bridge.convert_one(str(root / "missing.pdf"), **kwargs)[0]["error"], "Source does not exist.")
            unsupported = root / "unsupported.bin"
            unsupported.write_bytes(b"x")
            self.assertIn("Unsupported file type", bridge.convert_one(str(unsupported), **kwargs)[0]["error"])
            empty = root / "empty"
            empty.mkdir()
            self.assertEqual(bridge.convert_one(str(empty), **kwargs)[0]["error"], "No supported files found in this folder.")

    def test_convert_one_writes_a_note_for_a_supported_local_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.txt"
            output_dir = root / "Imports"
            source.write_text("source", encoding="utf-8")
            output_dir.mkdir()
            with mock.patch.object(bridge, "convert_content", return_value=("Converted body", "test converter")):
                result = bridge.convert_one(
                    str(source), output_dir, False, True, None, root / "ocr.swift"
                )
            self.assertTrue(result[0]["ok"])
            output = Path(result[0]["output"])
            self.assertEqual(output.name, "source.md")
            self.assertIn("Converted body", output.read_text(encoding="utf-8"))

    def test_convert_content_dispatches_to_image_and_url_converters(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image = Path(temp_dir) / "image.png"
            image.write_bytes(b"not-an-image")
            with mock.patch.object(bridge, "convert_image", return_value=("OCR", "OCR test")) as convert_image:
                self.assertEqual(bridge.convert_content(image, None, Path(temp_dir) / "ocr.swift"), ("OCR", "OCR test"))
                convert_image.assert_called_once()
            with mock.patch.object(bridge, "convert_with_markitdown", return_value="Web content") as convert_web:
                self.assertEqual(bridge.convert_content("https://example.test", None, Path(temp_dir) / "ocr.swift"), ("Web content", "markitdown"))
                convert_web.assert_called_once_with("https://example.test")

    def test_convert_content_uses_legacy_presentation_and_document_fallbacks(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            presentation = root / "slides.ppt"
            document = root / "document.doc"
            presentation.write_bytes(b"ppt")
            document.write_bytes(b"doc")
            with mock.patch.object(bridge, "extract_legacy_ppt", return_value="Slides"):
                self.assertEqual(bridge.convert_content(presentation, None, root / "ocr.swift"), ("Slides", "markitdown + legacy ppt fallback"))
            with mock.patch.object(bridge, "extract_legacy_doc", return_value=("Document", "doc fallback")):
                self.assertEqual(bridge.convert_content(document, None, root / "ocr.swift"), ("Document", "doc fallback"))


class PluginAssetTests(unittest.TestCase):
    def test_manifest_has_required_plugin_metadata(self):
        manifest = json.loads((PROJECT_ROOT / "manifest.json").read_text(encoding="utf-8"))
        for key in ("id", "name", "version", "minAppVersion", "description", "author"):
            self.assertTrue(manifest.get(key), key)
        self.assertTrue(manifest["isDesktopOnly"])

    def test_every_registered_locale_exists_and_is_valid(self):
        main = MAIN_PATH.read_text(encoding="utf-8")
        language_match = re.search(r"const SUPPORTED_LANGUAGES = \[(.*?)\];", main, re.DOTALL)
        self.assertIsNotNone(language_match)
        if language_match is None:
            return
        languages = re.findall(
            r'"([a-z]{2})"',
            language_match.group(1),
        )
        self.assertEqual(len(languages), 20)
        self.assertEqual(len(set(languages)), 20)
        self.assertEqual({path.stem for path in LOCALES_DIR.glob("*.json")}, set(languages))
        for language in languages:
            locale = json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))
            self.assertIsInstance(locale, dict)
            self.assertTrue(locale.get("languageName"))
            self.assertTrue(locale.get("modal.title"))

    def test_english_locale_defines_every_translation_key_used_by_javascript(self):
        main = MAIN_PATH.read_text(encoding="utf-8")
        english = json.loads((LOCALES_DIR / "en.json").read_text(encoding="utf-8"))
        used_keys = set(re.findall(r'\.t\("([^"]+)"', main))
        self.assertTrue(used_keys)
        self.assertFalse(used_keys - set(english))

    def test_embedded_bridge_matches_source_ignoring_line_endings(self):
        main = MAIN_PATH.read_text(encoding="utf-8")
        bridge_match = re.search(r'"converter_bridge\.py": "([^"]+)"', main)
        self.assertIsNotNone(bridge_match)
        if bridge_match is None:
            return
        encoded = bridge_match.group(1)
        embedded = base64.b64decode(encoded).decode("utf-8")
        source = BRIDGE_PATH.read_text(encoding="utf-8")
        normalize = lambda value: value.replace("\r\n", "\n").replace("\r", "\n")
        self.assertEqual(normalize(embedded), normalize(source))

    def test_node_syntax_check_when_node_is_available(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed")
        completed = subprocess.run([node, "--check", str(MAIN_PATH)], capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)


class BridgeCliTests(unittest.TestCase):
    def run_bridge(self, vault: Path, destination: str, source: str, result_file: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(BRIDGE_PATH),
                "--vault", str(vault),
                "--dest", destination,
                "--ocr-script", str(PROJECT_ROOT / "macos_ocr.swift"),
                "--source", source,
                "--result-file", str(result_file),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_reports_missing_source_as_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            vault = Path(temp_dir)
            result_file = vault / "result.json"
            completed = self.run_bridge(vault, "Imports", str(vault / "missing.pdf"), result_file)
            self.assertEqual(completed.returncode, 1)
            self.assertEqual(json.loads(result_file.read_text(encoding="utf-8"))["results"][0]["error"], "Source does not exist.")

    def test_cli_rejects_destination_outside_vault(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            vault = Path(temp_dir)
            result_file = vault / "result.json"
            completed = self.run_bridge(vault, "../outside", str(vault / "missing.pdf"), result_file)
            self.assertEqual(completed.returncode, 1)
            self.assertIn("inside the vault", json.loads(result_file.read_text(encoding="utf-8"))["results"][0]["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
