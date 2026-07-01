# pdf-to-podcast

Turn any PDF into a two-host conversational podcast. Claude reads the PDF and
writes a back-and-forth script; ElevenLabs voices each line and it all gets
stitched into one MP3.

## Setup

```
pip install -r requirements.txt
```

You'll also need [ffmpeg](https://ffmpeg.org) on your PATH (used by `pydub`
for the audio concatenation).

Add your API keys to `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
ELEVENLABS_API_KEY=...
```

## Usage

```
python3 pdf_to_podcast.py path/to/document.pdf -o podcast.mp3
```

- `pdf` - path to the source PDF
- `-o` / `--output` - output MP3 path (default: `podcast.mp3`)
