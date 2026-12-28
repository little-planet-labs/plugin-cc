---
name: audio-summary
description: "Turn any source (meeting transcript, doc, PR, ticket, thread, research, or this conversation) into a short spoken summary: read it, write a script for the ear, render it locally with the Kokoro neural voice, check the audio by transcribing it, and deliver the file with a written summary. Use when the user asks for an audio summary or something to listen to: \"audio summary\", \"make me something I can listen to\", \"read this to me\", \"turn this into audio\", \"TTS this\", \"podcast version of this doc\". Not for plain written summaries, transcribing audio to text, or music, songs, or video voiceover."
---

# Audio summary

Turn a source into a short spoken summary: read it, write a script for the ear, render it locally, check it, then deliver the audio file with a written summary.

Paths below are relative to this skill's directory.

## Requirements

- `uv` and `ffmpeg` on PATH (macOS: `brew install uv ffmpeg`).
- Optional, for the transcript check: `mlx_whisper` (Apple silicon: `uv tool install mlx-whisper`).

The first render downloads the Python packages (about 740 MB) and the voice model (about 625 MB cached), so allow up to 20 minutes for it. Later renders work offline. If `uv` or `ffmpeg` is missing, tell the user which one and how to install it, and give them the written summary. Don't install anything for them unless they ask.

## 1. Gather

Read the whole source, not an auto-generated summary of it. Auto summaries (Gemini meeting notes, for example) can contain claims the transcript doesn't support. If something appears only in one, attribute it ("the Gemini notes say...") or drop it.

## 2. Write the script

Aim for 3-5 minutes, about 500-800 words, unless the user gives a length. The voice reads about 165 words a minute at the default speed.

They hear it once and can't skim back, so write for listening:

- **Order**: what this is and why it matters, then decisions, disagreements, open questions, and next steps.
- **Short sentences in plain paragraphs**, separated by blank lines. Each blank line becomes a pause.
- **No headings, bullets, tables, links, dividers, or markdown.** They get read aloud or garbled, and a paragraph with no speakable words (a `---` divider, for example) stops the render. Leave out ticket numbers, PR numbers, and file paths unless one is the point.
- **Spell out dates, money, shorthand numbers, and awkward symbols**: "December 22nd", "one and a half million dollars", "about three weeks", "greater than", not "12/22", "$1.5M", "~3 wks", ">". "$1.5M" comes out as "one dollar and five cents em".
- **Say who said what**, and keep unsettled things unsettled. "Scott suggested it, but nobody clearly settled it" is more useful than a tidy decision that wasn't made.
- **Speak to the user as "you"**, and mention where they come up in the source.

If they ask to have something read to them word for word, keep the wording and change only what doesn't work aloud.

## 3. Render

Put the script text and the audio in your session scratchpad (or a temp directory) under a descriptive name, unless the user names a place. Never write them into the project's working tree.

```bash
uv run --script <this skill dir>/scripts/speak.py <dir>/<name>.txt -o <dir>/<name>.m4a
```

It prints the path, duration, word count, and the pronunciation guides it applied, and exits non-zero with a reason if anything fails. A four-minute summary renders in under a minute on Apple silicon. On a first run, use a long timeout or run it in the background.

- `--voice` changes the voice (default `af_heart`). Others: `af_bella`, `am_michael`, `bf_emma`. A voice starting with `b` uses Kokoro's British English pipeline. A new voice needs one small download.
- `--speed` changes the pace (default `1.0`).
- Write names normally in the script. The pronunciation guides below fix the ones the voice gets wrong.

### Pronunciation guides

Nothing ships with the plugin. Two optional guides, both JSON objects in the same format:

| Guide | Path | Applies to |
|---|---|---|
| Global | `~/.claude/audio-summary/pronunciations.json` (under `$CLAUDE_CONFIG_DIR` instead of `~/.claude` when that's set) | every render on this machine |
| Project | `<project root>/.claude/audio-summary/pronunciations.json` | renders for that project, layered over the global guide, so its entries win |

The project is the git repository containing the working directory. If the source belongs to a different project, pass `--project <that project's root>`. Pass `--no-project` to apply only the global guide.

Each key is a word or phrase as written, matched whole-word and case-sensitive. It must start and end with a letter or digit. Each value is a plain respelling or misaki phonemes in the form `[Word](/phonemes/)`:

```json
{
  "Kubernetes": "Koo ber net eez",
  "Acme": "[Acme](/ˈækmi/)"
}
```

When the user says a name sounds wrong, add it to a guide, creating the file if it's missing. Re-render if they want the corrected audio; the `guides:` line confirms the guide was applied.

Pick the guide:

- **Project guide** for names that belong to the project: its product, codenames, customers, or team. The file lives in the repo, so teammates get the fix too. It's a change to the working tree; leave it uncommitted unless the project's version-control policy says otherwise, and tell the user it's there.
- **Global guide** for everything else, such as the user's own name or names from their other work.

If it isn't clear which one, ask. Never edit `speak.py` for a pronunciation.

## 4. Check

Confirm the duration is in range. Then transcribe the audio to check what is actually spoken, because you can't hear it:

```bash
HF_HUB_OFFLINE=1 mlx_whisper <dir>/<name>.m4a --model mlx-community/whisper-large-v3-turbo --language en --condition-on-previous-text False --output-dir <dir>/check --output-format txt
```

Drop `HF_HUB_OFFLINE=1` the first time, when the whisper model isn't cached yet.

Compare the transcript with the script for missing, repeated, or garbled passages. Whisper has its own errors, so rule those out before blaming the audio:

- Keep `--condition-on-previous-text False`. Without it, whisper can loop on a line and look like an audio defect.
- Keep the separate `check` directory. The transcript is named after the audio file, so writing it to `<dir>` overwrites the script.
- It misspells names, especially unusual ones. Ignore spelling.
- It can drop a few words where its 30-second windows meet. If a phrase is missing, cut out that part with `ffmpeg -ss <start> -t 20 -i <audio> <dir>/check/clip.wav` and transcribe the clip before re-rendering.

If `mlx_whisper` isn't installed, skip this check and say so.

Never play the audio through the speakers. The user listens when they choose to.

## 5. Deliver

Send the audio with `SendUserFile` (deferred, so load it with ToolSearch `select:SendUserFile`). If that tool doesn't exist, give the absolute path.

In the same reply, say how long the audio is and include a scannable written summary with the same content, since the user may read instead of listen.

## Stay local

The speech is rendered on this machine, and no text goes to a speech service. You still read the source, so don't claim the text never leaves the machine. Don't send text to a cloud TTS service unless the user asks for that for this piece. Don't fall back to the macOS `say` voices or other system voices. If rendering fails, report the error and still give the written summary.
