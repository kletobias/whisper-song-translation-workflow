# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial release of Whisper Song Translation Workflow
- Standalone Python script for audio transcription
- Support for CoreAudio/AVFoundation capture on macOS
- Audio conversion to WAV format using ffmpeg
- LUFS loudness measurement and reporting
- Integration with faster-whisper for transcription
- Multiple output formats: SRT, CSV, TXT
- Metadata tracking in JSON format
- Comprehensive documentation and examples
- GitHub templates for issues and pull requests

## [1.0.0] - 2024-01-27

### Added
- Core transcription pipeline (`bin/whisper_lyrics_transcribe.py`)
- Requirements file with all necessary dependencies
- MIT License
- Contributing guidelines
- GitHub workflow templates

### Features
- **Audio Input**: Support for any ffmpeg-readable audio format
- **Live Capture**: Record from macOS virtual audio devices
- **Loudness Analysis**: LUFS measurement without gain application
- **Transcription**: Whisper model with configurable size and language
- **Output Formats**: SRT subtitles, CSV with timestamps, plain text
- **Metadata**: JSON sidecar files for reproducibility

### Technical Details
- Python 3.11+ compatibility
- faster-whisper 1.2.0 with CTranslate2 backend
- Configurable sample rates: 16kHz, 32kHz, 48kHz
- Mono and stereo audio support
- Beam search decoding with configurable beam size

[Unreleased]: https://github.com/yourusername/whisper_song_translation_workflow/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/yourusername/whisper_song_translation_workflow/releases/tag/v1.0.0