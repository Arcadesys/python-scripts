# ytgif

Download short segments from YouTube and convert them into GIFs.

## Prerequisites

- Python 3.10+ recommended
- `ffmpeg` on your PATH

On macOS (Homebrew):

```zsh
brew install ffmpeg
```

## Install

```zsh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

Batch mode (uses the `clips_info` list in `ytgif.py`):

```zsh
python ytgif.py
```

Single clip mode:

```zsh
python ytgif.py --name demo --url "https://www.youtube.com/watch?v=VIDEO_ID" --start 60 --duration 10
```

Outputs `*.gif` (and optionally `*.mp4`) into the current directory, or `--output-dir` if provided.
