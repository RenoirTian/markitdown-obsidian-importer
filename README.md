# MarkItDown Importer for Obsidian

Current release version: `1.1.1`

## Overview

This is a cross-platform, desktop-only Obsidian plugin that imports files, folders, archives, images, audio, web pages, YouTube links, and Bilibili links into the current vault and converts them into Markdown notes.

## Usage

1. Enable `MarkItDown Importer` in the Obsidian community plugins.
2. Open the plugin settings and use the `Environment tools` section to check or install the local Python environment.
3. Click the upload ribbon icon or run `Open MarkItDown Importer` from the command palette.
4. Choose or type the destination folder.
5. Drag files or folders into the upload area, click to choose files/folders, or paste URLs into the URL box.

You can also drag a supported file, folder, or URL directly into a Markdown editor. The plugin converts it automatically and inserts a wiki link at the current cursor position.

## Supported Sources

- PDF
- Word: `.doc`, `.docx`
- PowerPoint: `.ppt`, `.pptx`
- Excel: `.xls`, `.xlsx`, `.xlsm`
- Images with OCR: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.gif`, `.webp`
- Audio transcription: `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`, `.aac`
- Web and text formats: `.html`, `.htm`, `.txt`, `.md`, `.csv`, `.json`, `.xml`, `.rtf`
- ZIP archives with recursive conversion of supported files inside
- Web pages, YouTube URLs, and Bilibili URLs; YouTube imports prefer public/manual or automatic captions plus video metadata; Bilibili imports extract title, uploader, description, pages, and public/AI subtitles
- Whole folders, recursively by default

## Notes

- The plugin runs `converter_bridge.py` using the Python environment in the current vault.
- The settings page can create a `.venv` in the current vault and install `markitdown[all]`.
- The current MarkItDown package requires Python 3.10 or newer.
- macOS image OCR uses Apple Vision through `macos_ocr.swift` when available.
- Windows and Linux image OCR can use optional Tesseract OCR if it is installed. Without Tesseract, image handling falls back to MarkItDown defaults.
- Audio conversion uses `imageio-ffmpeg` installed in the vault Python environment, so Homebrew is not required.
- YouTube imports use `yt-dlp` and `youtube-transcript-api`. If a video has no public captions, is region unavailable, or the current network cannot access YouTube transcript endpoints, the note records a clear failure reason.
- Bilibili imports use public metadata and subtitle endpoints. They do not import danmaku and do not download audio. If no public or AI subtitle is available, the note records the reason and stops.

## Platform Setup

- macOS: install Python 3.10+ if the system Python is too old. The plugin creates `.venv/bin/python`.
- Windows: install Python 3.10+ from Python.org and enable `Add python.exe to PATH`, or use the Python launcher `py`. The plugin creates `.venv\Scripts\python.exe`.
- Linux: install Python 3.10+ with your distribution package manager. The plugin creates `.venv/bin/python`.

## Settings

- `Language`: selects the plugin interface language. The included languages are Arabic, Bengali, Chinese (Simplified), English, French, German, Hindi, Indonesian, Japanese, Korean, Marathi, Punjabi, Portuguese, Russian, Spanish, Tamil, Telugu, Turkish, Urdu, and Vietnamese. English is the fallback when a locale file is missing or invalid.
- `Environment tools`: checks Python, MarkItDown, bridge scripts, YouTube caption tools, OCR, and ffmpeg; creates/updates `.venv`; optionally installs ffmpeg into the vault Python environment.
- `Python path`: the Python used to run the bridge script.
- `Default destination folder`: the target folder relative to the current vault.
- `Recursively convert folders`: when dragging in or selecting a folder, process all supported files inside it recursively.
- `Insert links when dragging into editor`: after conversion, insert a wiki link at the current cursor position when a source is dropped into a Markdown editor.
- `Open the first note after import`: opens the first imported note after conversion.
- `Overwrite notes with the same name`: overwrites existing notes with the same name; when disabled, numbered copies are created automatically.

## Testing

Run the dependency-free regression suite from the project root:

```bash
python -m unittest discover -s tests -v
```

It validates bridge helper functions, safe CLI error handling, ZIP and folder behavior, locale assets, JavaScript syntax, and synchronization of the embedded Python bridge.
