# Whisper Song Translation Workflow

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/downloads/)
[![CI](https://github.com/kletobias/whisper-song-translation-workflow/actions/workflows/python-app.yml/badge.svg)](https://github.com/kletobias/whisper-song-translation-workflow/actions)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

A macOS-friendly audio transcription pipeline for processing songs using OpenAI's Whisper model with faster-whisper implementation.

## Disclaimer

⚠️ **Important**: This tool is intended exclusively for processing songs and audio content that you have the legal right to process. Always ensure you have proper permissions before transcribing copyrighted material.

## Purpose

This project provides a standalone Python script that captures audio from CoreAudio/AVFoundation devices or processes existing audio files, converting them to optimal format for speech recognition and generating multiple transcript formats with metadata tracking.

## Features

- **Audio Capture**: Record directly from macOS CoreAudio (AVFoundation) devices
- **File Processing**: Convert any ffmpeg-readable audio format to optimized WAV
- **Loudness Analysis**: Measure and report integrated loudness (LUFS) without applying gain
- **Transcription**: Fast transcription using faster-whisper with CTranslate2 backend
- **Multiple Outputs**: Generate SRT, CSV, and plain text transcripts
- **Metadata Tracking**: Create JSON sidecar files for reproducibility

## Prerequisites

### System Requirements

- macOS (for AVFoundation recording features)
- Python 3.11 or higher
- ffmpeg (must be installed separately)

### Installing ffmpeg

```bash
# macOS with Homebrew
brew install ffmpeg

# Verify installation
ffmpeg -version
```

## Installation

1. Clone the repository:
```bash
git clone https://github.com/kletobias/whisper-song-translation-workflow.git
cd whisper-song-translation-workflow
```

2. Create a virtual environment:
```bash
python3.11 -m venv venv
source venv/bin/activate  # On macOS/Linux
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Commands

#### Process an existing audio file:
```bash
python bin/whisper_lyrics_transcribe.py input.mp3 --src-lang es
```

#### Record from a virtual audio device:
```bash
python bin/whisper_lyrics_transcribe.py \
  --record-from-avfoundation \
  --device-name "Processed Broadcaster Pro Input" \
  --src-lang pt
```

#### List available AVFoundation devices:
```bash
python bin/whisper_lyrics_transcribe.py \
  --record-from-avfoundation \
  --device-index 0
```
(This will fail but show available devices in the error message)

### Command-line Options

#### Input Options
- `input` - Path to existing audio file (optional if recording)
- `--record-from-avfoundation` - Record from macOS audio device
- `--device-index` - AVFoundation device index
- `--device-name` - Substring match for device name
- `--record-sec` - Recording duration (omit for manual stop with Ctrl+C)

#### Output Options
- `--out-dir` - Output directory (default: `outputs`)
- `--basename` - Base filename for outputs (default: timestamp)
- `--keep-wav` / `--no-keep-wav` - Keep converted WAV file

#### Model Options
- `--model-size` - Whisper model size: tiny, base, small, medium, large-v3 (default: small)
- `--model-path` - Path to local CTranslate2 model (overrides model-size)
- `--src-lang` - Source language code (e.g., es, pt, en; None for auto-detect)
- `--beam-size` - Beam size for decoding (default: 5)
- `--cpu-threads` - CPU threads for inference

#### Audio Processing
- `--wav-sr` - Sample rate: 16000, 32000, or 48000 (default: 16000)
- `--wav-ch` - Channels: 1 or 2 (default: 1)
- `--target-lufs` - Target LUFS for reporting (default: -16.0)

#### Other Options
- `--log-level` - Logging verbosity: DEBUG, INFO, WARNING, ERROR
- `--no-metadata` - Skip metadata JSON generation

## Output Files

The script generates the following files in the output directory:

- `[basename].wav` - Converted audio (if --keep-wav)
- `[basename].srt` - Subtitles in SRT format
- `[basename].csv` - Transcript with timestamps
- `[basename].txt` - Plain text transcript
- `[basename].meta.json` - Metadata for reproducibility

## Examples

### Transcribe Spanish song from file:
```bash
python bin/whisper_lyrics_transcribe.py \
  ~/Music/song.mp3 \
  --src-lang es \
  --model-size medium \
  --out-dir transcripts/spanish
```

### Record Portuguese audio from virtual device:
```bash
python bin/whisper_lyrics_transcribe.py \
  --record-from-avfoundation \
  --device-name "BlackHole 2ch" \
  --src-lang pt \
  --record-sec 180 \
  --model-size large-v3
```

### Process with custom settings:
```bash
python bin/whisper_lyrics_transcribe.py \
  input.wav \
  --wav-sr 48000 \
  --wav-ch 2 \
  --beam-size 10 \
  --cpu-threads 8 \
  --log-level DEBUG
```

## Troubleshooting

### ffmpeg not found
Ensure ffmpeg is installed and available in your PATH:
```bash
which ffmpeg
ffmpeg -version
```

### AVFoundation device not found
List all available devices:
```bash
ffmpeg -f avfoundation -list_devices true -i ""
```

### Memory issues with large files
- Use smaller model sizes (tiny, base, small)
- Reduce beam size
- Process shorter segments

## Technical Details

- **Audio Format**: Converts to PCM s16le WAV for optimal compatibility
- **Loudness**: Reports LUFS without applying gain to prevent clipping
- **Transcription**: Uses VAD filtering for improved accuracy
- **Metadata**: Tracks all parameters for reproducible results

## Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- [OpenAI Whisper](https://github.com/openai/whisper) for the original model
- [faster-whisper](https://github.com/guillaumekln/faster-whisper) for the optimized implementation
- [CTranslate2](https://github.com/OpenNMT/CTranslate2) for efficient inference
- [FFmpeg](https://ffmpeg.org/) for audio processing capabilities

## Support

If you encounter any issues or have questions, please [open an issue](https://github.com/kletobias/whisper-song-translation-workflow/issues).

---

Made with ♥ for the audio transcription community