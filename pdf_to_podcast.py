"""
Turns a PDF into a two-host podcast. Claude reads the PDF and writes a
back-and-forth script, then ElevenLabs voices each line and we stitch it
all together into one MP3.

Needs ANTHROPIC_API_KEY + ELEVENLABS_API_KEY (see .env) and ffmpeg on PATH
(pydub shells out to it for the concatenation).
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
import tempfile

import anthropic
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs
from pydub import AudioSegment

load_dotenv()

CLAUDE_MODEL = "claude-opus-4-8"

# ElevenLabs voice IDs - George and Rachel from the default library
VOICE_A = "JBFqnCBsd6RMkjVDRZzb"
VOICE_B = "21m00Tcm4TlvDq8ikWAM"

DIALOGUE_SCHEMA = {
    "type": "object",
    "properties": {
        "turns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "speaker": {"type": "string", "enum": ["host_a", "host_b"]},
                    "text": {"type": "string"},
                },
                "required": ["speaker", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["turns"],
    "additionalProperties": False,
}

DIALOGUE_SYSTEM_PROMPT = """You turn documents into two-host podcast scripts.

Host A is curious - asks questions, pushes for elaboration, occasionally
plays devil's advocate. Host B actually knows the material and explains it.

Keep it conversational: contractions, the odd aside, real back-and-forth
instead of a summary read aloud. No stage directions, no sound effects,
no headers - just what each host says."""


def extract_dialogue(pdf_path: str) -> list[dict]:
    client = anthropic.Anthropic()

    with open(pdf_path, "rb") as f:
        pdf_b64 = base64.standard_b64encode(f.read()).decode("utf-8")

    # Forcing a tool call to get structured JSON back - the installed SDK
    # doesn't have the newer output_config/json_schema param yet.
    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        system=DIALOGUE_SYSTEM_PROMPT,
        tools=[{
            "name": "provide_dialogue",
            "description": "Provide the two-host podcast dialogue script.",
            "input_schema": DIALOGUE_SCHEMA,
        }],
        tool_choice={"type": "tool", "name": "provide_dialogue"},
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": pdf_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": "Turn this document into a two-host podcast script.",
                    },
                ],
            }
        ],
    )

    tool_use = next(block for block in response.content if block.type == "tool_use")
    return tool_use.input["turns"]


def synthesize_podcast(turns: list[dict], output_path: str) -> None:
    client = ElevenLabs(api_key=os.environ["ELEVENLABS_API_KEY"])
    pause = AudioSegment.silent(duration=300)  # 300ms between lines, felt about right
    podcast = AudioSegment.empty()

    with tempfile.TemporaryDirectory() as tmp_dir:
        for i, turn in enumerate(turns):
            voice_id = VOICE_A if turn["speaker"] == "host_a" else VOICE_B
            audio_chunks = client.text_to_speech.convert(
                text=turn["text"],
                voice_id=voice_id,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128",
            )

            line_path = os.path.join(tmp_dir, f"line_{i:04d}.mp3")
            with open(line_path, "wb") as f:
                for chunk in audio_chunks:
                    f.write(chunk)

            podcast += AudioSegment.from_mp3(line_path) + pause

    podcast.export(output_path, format="mp3")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", help="Path to the source PDF")
    parser.add_argument("-o", "--output", default="podcast.mp3", help="Output MP3 path")
    args = parser.parse_args()

    # not bothering with a fancier config system for two env vars
    if "ANTHROPIC_API_KEY" not in os.environ:
        sys.exit("Set ANTHROPIC_API_KEY in your environment.")
    if "ELEVENLABS_API_KEY" not in os.environ:
        sys.exit("Set ELEVENLABS_API_KEY in your environment.")

    print(f"Reading {args.pdf} and generating dialogue script...")
    turns = extract_dialogue(args.pdf)
    print(f"Generated {len(turns)} lines of dialogue, now synthesizing audio...")
    synthesize_podcast(turns, args.output)
    print(f"Done: {args.output}")


if __name__ == "__main__":
    main()
