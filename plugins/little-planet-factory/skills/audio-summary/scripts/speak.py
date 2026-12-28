#!/usr/bin/env -S uv run --script
# /// script
# requires-python = "==3.12.*"
# dependencies = [
#   "kokoro==0.9.4",
#   "misaki[en]==0.9.4",
#   # Newer torch breaks curated_transformers ("module 'torch.jit' has no attribute 'script'").
#   "torch==2.8.0",
#   "transformers==5.27.1",
#   "huggingface-hub==2.8.0",
#   "spacy==3.8.21",
#   "numpy==2.5.5",
#   "soundfile==0.14.0",
#   # Listed directly because misaki otherwise fetches it at runtime with pip, which uv environments lack.
#   "en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
# ]
#
# [tool.uv]
# # Holds the unpinned transitive dependencies to the set this was tested with.
# # To upgrade a pin to something released later, move this date too.
# exclude-newer = "2026-12-28T19:00:00Z"
# ///
"""Render a plain-text script to spoken audio, locally, with the Kokoro neural voice."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

# Pronunciation guides: JSON objects mapping a word as written to what Kokoro should read instead,
# either a plain respelling or misaki phonemes, "[Word](/phonemes/)". Matched as whole words,
# case-sensitive. The global guide applies everywhere; a project's guide is layered on top of it,
# so its entries win.
GUIDE_NAME = Path("audio-summary", "pronunciations.json")
GLOBAL_GUIDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude", GUIDE_NAME)


def project_guide(root: Path) -> Path:
    return root / ".claude" / GUIDE_NAME

REPO_ID = "hexgrad/Kokoro-82M"
SAMPLE_RATE = 24_000
PARAGRAPH_GAP_SECONDS = 0.45


def fail(message: str) -> None:
    sys.exit(f"speak.py: error: {message}")


def find_project_root() -> Path | None:
    """The git repository containing the working directory, if there is one."""
    git = shutil.which("git")
    if git is None:
        return None
    result = subprocess.run([git, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None


def read_guide(path: Path) -> dict[str, str]:
    try:
        guide = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        fail(f"could not read pronunciation guide {path}: {error}")
    if not isinstance(guide, dict):
        fail(f"pronunciation guide must hold a JSON object of word to replacement: {path}")
    for word, replacement in guide.items():
        if not isinstance(replacement, str) or not replacement.strip():
            fail(f"pronunciation for {word!r} must be a non-empty string: {path}")
        # Whole-word matching needs a word character at each end.
        if not re.fullmatch(r"\w(?:.*\w)?", word):
            fail(f"pronunciation key {word!r} must start and end with a letter or digit: {path}")
    return guide


def load_pronunciations(guides: list[Path]) -> tuple[dict[str, str], list[Path]]:
    """Merge the guides that exist, later ones winning. Returns the table and the guides used."""
    table: dict[str, str] = {}
    used = []
    for path in guides:
        if path.is_file():
            table.update(read_guide(path))
            used.append(path)
        elif path.exists():
            fail(f"pronunciation guide is not a file: {path}")
    return table, used


def apply_pronunciations(text: str, table: dict[str, str]) -> str:
    if not table:
        return text
    # Longest first, so "Acme Cloud" wins over "Acme".
    words = "|".join(re.escape(word) for word in sorted(table, key=len, reverse=True))
    return re.sub(rf"\b(?:{words})\b", lambda match: table[match.group()], text)


def split_paragraphs(text: str) -> list[str]:
    # Kokoro treats a newline as a break, so unwrap hard-wrapped lines within a paragraph.
    return [" ".join(block.split()) for block in re.split(r"\n\s*\n", text) if block.strip()]


def synthesize(paragraphs: list[str], voice: str, speed: float):
    # Imported here so bad arguments fail before the slow model imports.
    warnings.filterwarnings("ignore", module=r"torch\.nn")  # deprecation noise from inside kokoro
    import numpy as np
    from kokoro import KPipeline

    # Kokoro voice names start with the language: "a" American, "b" British.
    pipeline = KPipeline(lang_code="b" if voice.startswith("b") else "a", repo_id=REPO_ID)
    try:
        pipeline.load_voice(voice)
    except Exception as error:
        fail(f"could not load voice '{voice}' (unknown name, or not cached while offline): {error}")

    gap = np.zeros(int(SAMPLE_RATE * PARAGRAPH_GAP_SECONDS), dtype=np.float32)
    parts = []
    for paragraph in paragraphs:
        chunks = [
            np.asarray(result.audio, dtype=np.float32)
            for result in pipeline(paragraph, voice=voice, speed=speed)
            if result.audio is not None
        ]
        if not chunks:
            fail(f"no audio generated for paragraph: {paragraph[:80]!r}")
        if parts:
            parts.append(gap)
        parts.extend(chunks)
    return np.concatenate(parts)


def encode(ffmpeg: str, wav: Path, m4a: Path) -> None:
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(wav),
         "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "128k", str(m4a)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        fail(f"ffmpeg failed (exit {result.returncode}): {result.stderr.strip()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="text file, paragraphs separated by blank lines")
    parser.add_argument("-o", "--output", type=Path, required=True, help="audio file to write (.m4a)")
    parser.add_argument("--voice", default="af_heart", help="Kokoro voice (default: %(default)s)")
    parser.add_argument("--speed", type=float, default=1.0, help="speaking speed (default: %(default)s)")
    project = parser.add_mutually_exclusive_group()
    project.add_argument(
        "--project", type=Path,
        help="project root whose .claude/audio-summary/pronunciations.json to apply "
             "(default: the git repository containing the working directory)",
    )
    project.add_argument("--no-project", action="store_true", help="apply only the global pronunciation guide")
    args = parser.parse_args()

    if not args.input.is_file():
        fail(f"input file not found: {args.input}")
    text = args.input.read_text(encoding="utf-8")
    paragraphs = split_paragraphs(text)
    if not paragraphs:
        fail(f"input file is empty: {args.input}")
    if args.speed <= 0:
        fail("--speed must be greater than 0")
    if args.output.suffix != ".m4a":
        fail(f"output must end in .m4a: {args.output}")
    if not args.output.parent.is_dir():
        fail(f"output directory does not exist: {args.output.parent}")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        fail("ffmpeg not found on PATH (macOS: brew install ffmpeg)")
    if args.project is not None and not args.project.is_dir():
        fail(f"project directory does not exist: {args.project}")
    root = None if args.no_project else (args.project or find_project_root())
    guides = [GLOBAL_GUIDE] + ([project_guide(root)] if root is not None else [])
    table, used = load_pronunciations(guides)

    audio = synthesize([apply_pronunciations(p, table) for p in paragraphs], args.voice, args.speed)

    import soundfile as sf

    # Work beside the output so the final rename is atomic and a failure never leaves a partial file.
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".speak-") as work:
        wav, m4a = Path(work, "speech.wav"), Path(work, "speech.m4a")
        sf.write(wav, audio, SAMPLE_RATE)
        encode(ffmpeg, wav, m4a)
        m4a.replace(args.output)

    seconds = round(len(audio) / SAMPLE_RATE)
    print(f"output:   {args.output.resolve()}")
    print(f"duration: {seconds // 60}:{seconds % 60:02d} ({seconds} s)")
    print(f"words:    {len(text.split())}")
    print(f"guides:   {', '.join(str(path.resolve()) for path in used) or 'none'}")


if __name__ == "__main__":
    main()
