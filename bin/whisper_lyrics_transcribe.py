# Run with: python3.11 whisper_lyrics_transcribe.py --help
"""
Standalone macOS-friendly ASR pipeline for songs you are allowed to process.

Features
- Capture from a CoreAudio (AVFoundation) device *or* read an existing file.
- Always converts input to WAV (mono, 16 kHz|32 kHz|48 kHz, PCM s16le) via ffmpeg before ASR.
- Computes integrated loudness (LUFS) using ffmpeg loudnorm and reports it (no leveling applied).
- Transcribes with faster-whisper (WhisperModel), with optional language hint.
- Emits SRT, CSV, and TXT transcripts + a sidecar JSON with run metadata for reproducibility.

Notes
- No gain/leveling is applied to avoid clipping. The script reports LUFS and the delta to a target (default −16 LUFS).
- Requires: ffmpeg, faster-whisper (CTranslate2 backend).
- macOS capture uses AVFoundation: provide --record-from-avfoundation plus --device-index or --device-name.

Author: Tobias' workflow helper
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import logging
import math
import os
import platform
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from importlib import metadata as imd
from pathlib import Path
from typing import Any


# ---------------------------
# Data structures
# ---------------------------

@dataclass(slots=True)
class Segment:
    """A single transcript segment."""
    idx: int
    start: float
    end: float
    text: str


# ---------------------------
# Logging
# ---------------------------

def _setup_logging(level: str) -> None:
    """
    Configure root logger.

    Parameters
    - level: logging level name (e.g., 'INFO', 'DEBUG').
    """
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )


# ---------------------------
# FFmpeg utilities
# ---------------------------

def _run(cmd: list[str]) -> tuple[int, str, str]:
    """
    Run a subprocess command, returning (returncode, stdout, stderr).
    """
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = proc.communicate()
    return proc.returncode, out, err


def _tail(text: str, max_lines: int) -> str:
    """
    Return the last max_lines of text.
    """
    lines = text.splitlines()
    if len(lines) <= max_lines:
        return text
    return "\n".join(lines[-max_lines:])


def _check_ffmpeg() -> None:
    """
    Ensure ffmpeg is available; exit on failure.
    """
    rc, out, err = _run(["ffmpeg", "-version"])
    if rc != 0:
        logging.error("ffmpeg is required but not found on PATH.")
        sys.exit(2)
    first = (out or err).splitlines()[0] if (out or err) else "ffmpeg (version unknown)"
    logging.debug("Detected %s", first)


def list_avfoundation_devices() -> str:
    """
    Return ffmpeg AVFoundation device listing (stderr text) on macOS.

    On non-macOS platforms, returns an empty string.
    """
    if platform.system() != "Darwin":
        return ""
    cmd = shlex.split('ffmpeg -hide_banner -f avfoundation -list_devices true -i ""')
    rc, out, err = _run(cmd)
    return err if rc != 0 else out


def find_avfoundation_audio_index(name_substring: str) -> int | None:
    """
    Find AVFoundation audio device index by substring match (case-insensitive).
    Returns None if no match is found.
    """
    listing = list_avfoundation_devices()
    if not listing:
        return None
    candidates: list[tuple[int, str]] = []
    capture = False
    for line in listing.splitlines():
        if "AVFoundation audio devices" in line:
            capture = True
            continue
        if capture and re.search(r"^\s*\[\d+\]\s", line):
            try:
                idx = int(re.search(r"\[(\d+)\]", line).group(1))  # type: ignore[union-attr]
                name = line.split("] ", 1)[1].strip()
                candidates.append((idx, name))
            except Exception:
                continue
    needle = name_substring.lower()
    for idx, nm in candidates:
        if needle in nm.lower():
            return idx
    return None


def record_avfoundation_to_wav(
    device_index: int,
    out_wav: Path,
    sample_rate: int,
    channels: int,
    duration_sec: float | None,
    ffmpeg_tail_lines: int,
) -> int:
    """
    Record from an AVFoundation device index to a WAV file (PCM s16le).

    Returns the ffmpeg process return code (0 success).
    """
    if platform.system() != "Darwin":
        logging.error("--record-from-avfoundation requires macOS.")
        return 2

    out_wav.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-f", "avfoundation",
        "-i", f":{device_index}",
        "-ac", str(channels),
        "-ar", str(sample_rate),
        "-acodec", "pcm_s16le",
    ]
    if duration_sec and duration_sec > 0:
        cmd += ["-t", f"{duration_sec}"]
    cmd += [str(out_wav)]

    logging.info("[capture] avfoundation device_index=%s → %s", device_index, out_wav)
    rc, out, err = _run(cmd)
    if rc != 0:
        logging.error("ffmpeg capture failed (rc=%s). Tail:\n%s", rc, _tail(out + "\n" + err, ffmpeg_tail_lines))
    return rc


def convert_to_wav(
    input_path: Path,
    out_wav: Path,
    sample_rate: int,
    channels: int,
    ffmpeg_tail_lines: int,
) -> int:
    """
    Convert any ffmpeg-readable audio file to WAV (PCM s16le).
    """
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-i", str(input_path),
        "-ac", str(channels),
        "-ar", str(sample_rate),
        "-acodec", "pcm_s16le",
        str(out_wav),
    ]
    rc, out, err = _run(cmd)
    if rc != 0:
        logging.error("ffmpeg conversion failed (rc=%s). Tail:\n%s", rc, _tail(out + "\n" + err, ffmpeg_tail_lines))
    return rc


def measure_lufs_ffmpeg(input_wav: Path) -> dict[str, float] | None:
    """
    Measure integrated loudness using ffmpeg loudnorm (print_format=json).

    Returns a dict with keys:
    - I (integrated LUFS), LRA, TP, thresh — if available.
    """
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i", str(input_wav),
        "-filter:a", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
        "-f", "null",
        "-"
    ]
    rc, out, err = _run(cmd)
    text = out + "\n" + err
    matches = list(re.finditer(r"\{\s*(?:.|\n)*?\}", text))
    if not matches:
        logging.warning("Could not parse loudnorm JSON from ffmpeg output.")
        return None
    blob = matches[-1].group(0)
    try:
        data: dict[str, Any] = json.loads(blob)
    except Exception:
        logging.warning("Failed to decode loudnorm JSON.")
        return None

    def _get_float(d: dict[str, Any], keys: list[str]) -> float | None:
        for k in keys:
            if k in d:
                try:
                    return float(d[k])
                except Exception:
                    try:
                        return float(str(d[k]).strip().replace(" LUFS", ""))
                    except Exception:
                        continue
        return None

    I = _get_float(data, ["measured_I", "input_i", "I"])
    LRA = _get_float(data, ["measured_LRA", "input_lra", "LRA"])
    TP = _get_float(data, ["measured_TP", "input_tp", "TP"])
    TH = _get_float(data, ["measured_thresh", "input_thresh", "thresh"])

    result: dict[str, float] = {}
    if I is not None:
        result["I"] = I
    if LRA is not None:
        result["LRA"] = LRA
    if TP is not None:
        result["TP"] = TP
    if TH is not None:
        result["thresh"] = TH
    return result if result else None


# ---------------------------
# ASR
# ---------------------------

def transcribe_wav(
    wav_path: Path,
    model_ref: str,
    language: str | None,
    beam_size: int,
    cpu_threads: int | None,
) -> list[Segment]:
    """
    Transcribe a WAV file using faster-whisper.

    Parameters
    - wav_path: path to mono WAV (PCM s16le).
    - model_ref: model size (e.g., 'small') or a local model directory.
    - language: ISO 639-1 code or None for auto.
    - beam_size: decoding beam size.
    - cpu_threads: CPU threads for CTranslate2.

    Returns a list of segments with timestamps and text.
    """
    from faster_whisper import WhisperModel  # local import to capture version in metadata

    model = WhisperModel(
        model_size_or_path=model_ref,
        device="cpu",
        compute_type="int8",
        cpu_threads=cpu_threads or (os.cpu_count() or 4),
    )
    segments_iter, _info = model.transcribe(
        str(wav_path),
        language=language,
        beam_size=beam_size,
        vad_filter=True,
    )
    out: list[Segment] = []
    for i, seg in enumerate(segments_iter, start=1):
        txt = (seg.text or "").strip()
        if not txt:
            continue
        out.append(Segment(idx=i, start=seg.start, end=seg.end, text=txt))
    return out


# ---------------------------
# Output writers
# ---------------------------

def _srt_timestamp(t: float) -> str:
    """Format seconds as SRT timestamp."""
    t = max(0.0, float(t))
    hours = int(t // 3600)
    minutes = int((t % 3600) // 60)
    seconds = int(t % 60)
    millis = int(round((t - math.floor(t)) * 1000))
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def write_srt(segments: list[Segment], path: Path) -> None:
    """Write segments to an SRT file."""
    with path.open("w", encoding="utf-8") as f:
        for s in segments:
            f.write(f"{s.idx}\n")
            f.write(f"{_srt_timestamp(s.start)} --> {_srt_timestamp(s.end)}\n")
            f.write(f"{s.text}\n\n")


def write_csv(segments: list[Segment], path: Path) -> None:
    """Write segments to a CSV file."""
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["idx", "start_sec", "end_sec", "text"])
        for s in segments:
            w.writerow([s.idx, f"{s.start:.3f}", f"{s.end:.3f}", s.text])


def write_txt(segments: list[Segment], path: Path) -> None:
    """Write plain-text transcript (joined lines)."""
    with path.open("w", encoding="utf-8") as f:
        for s in segments:
            f.write(s.text + "\n")


def write_metadata(meta_path: Path, meta: dict[str, Any]) -> None:
    """Write run metadata as JSON (UTF-8)."""
    with meta_path.open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


# ---------------------------
# Validators
# ---------------------------

def _val_sr(v: str) -> int:
    sr = int(v)
    allowed = {16000, 32000, 48000}
    if sr not in allowed:
        raise argparse.ArgumentTypeError(f"wav sample rate must be one of {sorted(allowed)}")
    return sr


def _val_ch(v: str) -> int:
    ch = int(v)
    allowed = {1, 2}
    if ch not in allowed:
        raise argparse.ArgumentTypeError(f"wav channels must be one of {sorted(allowed)}")
    return ch


# ---------------------------
# CLI
# ---------------------------

def _timestamp_slug() -> str:
    """Return a filesystem-safe timestamp slug."""
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def _pkg_version(name: str) -> str | None:
    """Return installed package version or None."""
    try:
        return imd.version(name)
    except Exception:
        return None


def _ffmpeg_version_line() -> str | None:
    rc, out, err = _run(["ffmpeg", "-version"])
    if rc != 0:
        return None
    text = out or err
    return text.splitlines()[0] if text else None


def main() -> None:
    """
    CLI entry point.

    Examples
    - From a virtual device (e.g., "Processed Broadcaster Pro Input"):
        python3.11 lyrics_transcribe_ffmpeg.py \
          --record-from-avfoundation \
          --device-name "Processed Broadcaster Pro Input" \
          --src-lang es

    - From an existing file:
        python3.11 lyrics_transcribe_ffmpeg.py input.mp3 --src-lang pt
    """
    ap = argparse.ArgumentParser(description="Capture/convert with ffmpeg, measure LUFS, and transcribe with Whisper.")
    ap.add_argument("input", nargs="?", help="Path to an existing audio file (any format ffmpeg can read).")
    ap.add_argument("--out-dir", default="outputs", help="Directory for outputs.")
    ap.add_argument("--basename", default=None, help="Base filename for outputs (default: timestamp).")
    ap.add_argument("--keep-wav", dest="keep_wav", action="store_true", help="Keep the converted/captured WAV (default).")
    ap.add_argument("--no-keep-wav", dest="keep_wav", action="store_false", help="Delete the WAV after transcription.")
    ap.set_defaults(keep_wav=True)
    ap.add_argument("--model-size", default="small", help="Whisper model size (tiny|base|small|medium|large-v3). Ignored if --model-path is provided.")
    ap.add_argument("--model-path", default=None, help="Local path to a CTranslate2 Whisper model directory (pins model deterministically).")
    ap.add_argument("--src-lang", default=None, help="Source language code (e.g., es, pt). None = auto.")
    ap.add_argument("--beam-size", type=int, default=5, help="Beam size for decoding.")
    ap.add_argument("--cpu-threads", type=int, default=None, help="CPU threads for faster-whisper.")
    ap.add_argument("--log-level", default="INFO", help="Logging level (DEBUG, INFO, WARNING, ERROR).")
    # Recording (macOS)
    ap.add_argument("--record-from-avfoundation", action="store_true", help="Record from AVFoundation (macOS).")
    ap.add_argument("--device-index", type=int, default=None, help="AVFoundation audio device index.")
    ap.add_argument("--device-name", default=None, help="Substring of AVFoundation device name to select.")
    ap.add_argument("--record-sec", type=float, default=None, help="Record duration in seconds (omit to stop with Ctrl+C).")
    # WAV conversion
    ap.add_argument("--wav-sr", type=_val_sr, default=16000, help="Output WAV sample rate (16k, 32k, 48k).")
    ap.add_argument("--wav-ch", type=_val_ch, default=1, help="Output WAV channels (1 or 2).")
    # Loudness
    ap.add_argument("--target-lufs", type=float, default=-16.0, help="Target LUFS for reference-only reporting.")
    # ffmpeg error tail
    ap.add_argument("--ffmpeg-tail-lines", type=int, default=40, help="Max lines of ffmpeg output to show on error.")
    # Metadata
    ap.add_argument("--no-metadata", action="store_true", help="Do not write sidecar metadata JSON.")

    args = ap.parse_args()
    _setup_logging(args.log_level)
    _check_ffmpeg()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = args.basename if args.basename else _timestamp_slug()
    base_path = out_dir / base
    wav_path = base_path.with_suffix(".wav")

    # Step 1: Acquire or convert to WAV
    if args.record_from_avfoundation:
        if platform.system() != "Darwin":
            logging.error("--record-from-avfoundation is only supported on macOS.")
            sys.exit(2)
        dev_index = args.device_index
        if dev_index is None:
            if not args.device_name:
                logging.error("Provide --device-index or --device-name for AVFoundation capture.\n%s", list_avfoundation_devices())
                sys.exit(2)
            found = find_avfoundation_audio_index(args.device_name)
            if found is None:
                logging.error("Could not find device containing: %s\n%s", args.device_name, list_avfoundation_devices())
                sys.exit(2)
            dev_index = found
        rc = record_avfoundation_to_wav(
            device_index=dev_index,
            out_wav=wav_path,
            sample_rate=args.wav_sr,
            channels=args.wav_ch,
            duration_sec=args.record_sec,
            ffmpeg_tail_lines=args.ffmpeg_tail_lines,
        )
        if rc != 0:
            sys.exit(rc)
        src_desc = f"avfoundation:{dev_index}"
    else:
        if not args.input:
            logging.error("Provide an input file or use --record-from-avfoundation.")
            sys.exit(2)
        input_path = Path(args.input)
        if not input_path.exists():
            logging.error("Input file not found: %s", input_path)
            sys.exit(2)
        rc = convert_to_wav(
            input_path=input_path,
            out_wav=wav_path,
            sample_rate=args.wav_sr,
            channels=args.wav_ch,
            ffmpeg_tail_lines=args.ffmpeg_tail_lines,
        )
        if rc != 0:
            sys.exit(rc)
        src_desc = str(input_path.resolve())

    logging.info("[input] %s", src_desc)
    logging.info("[wav] → %s", wav_path)

    # Step 2: Loudness measurement (no gain applied)
    lufs = measure_lufs_ffmpeg(wav_path)
    if lufs and "I" in lufs:
        delta = args.target_lufs - lufs["I"]
        logging.info("[loudness] I=%.2f LUFS (target %.2f, delta %+0.2f)", lufs["I"], args.target_lufs, delta)
        if "LRA" in lufs:
            tp = lufs.get("TP")
            thr = lufs.get("thresh")
            logging.info("[loudness] LRA=%.2f  TP=%s  thresh=%s",
                         lufs["LRA"],
                         f"{tp:.2f} dBFS" if tp is not None else "n/a",
                         f"{thr:.2f} dB" if thr is not None else "n/a")
        logging.info("[notice] No leveling applied to avoid clipping. Adjust at source/DAW if needed.")
    else:
        logging.warning("[loudness] Could not measure LUFS (ffmpeg loudnorm parsing).")

    # Step 3: Transcribe
    model_ref = args.model_path if args.model_path else args.model_size
    segments = transcribe_wav(
        wav_path=wav_path,
        model_ref=model_ref,
        language=args.src_lang,
        beam_size=args.beam_size,
        cpu_threads=args.cpu_threads,
    )
    if not segments:
        logging.warning("[asr] No speech recognized.")
        # still write metadata and exit cleanly
    else:
        logging.info("[asr] segments=%d", len(segments))

    # Step 4: Write outputs
    srt_path = base_path.with_suffix(".srt")
    csv_path = base_path.with_suffix(".csv")
    txt_path = base_path.with_suffix(".txt")
    write_srt(segments, srt_path)
    write_csv(segments, csv_path)
    write_txt(segments, txt_path)
    logging.info("[ok] wrote: %s", srt_path)
    logging.info("[ok] wrote: %s", csv_path)
    logging.info("[ok] wrote: %s", txt_path)

    # Step 5: Metadata for reproducibility
    if not args.no_metadata:
        meta: dict[str, Any] = {
            "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
            "source": src_desc,
            "wav_path": str(wav_path),
            "outputs": {
                "srt": str(srt_path),
                "csv": str(csv_path),
                "txt": str(txt_path),
            },
            "cli_args": {
                "model_size": args.model_size,
                "model_path": args.model_path,
                "src_lang": args.src_lang,
                "beam_size": args.beam_size,
                "cpu_threads": args.cpu_threads,
                "wav_sr": args.wav_sr,
                "wav_ch": args.wav_ch,
                "target_lufs": args.target_lufs,
                "record_from_avfoundation": args.record_from_avfoundation,
                "device_index": args.device_index,
                "device_name": args.device_name,
                "record_sec": args.record_sec,
            },
            "env": {
                "python": sys.version.split()[0],
                "platform": platform.platform(),
                "ffmpeg": _ffmpeg_version_line(),
                "packages": {
                    "faster-whisper": _pkg_version("faster-whisper"),
                    "ctranslate2": _pkg_version("ctranslate2"),
                },
            },
            "loudness": lufs,
            "model_ref": model_ref,
        }
        meta_path = base_path.with_suffix(".meta.json")
        write_metadata(meta_path, meta)
        logging.info("[ok] wrote: %s", meta_path)

    # Optional cleanup
    if not args.keep_wav:
        try:
            wav_path.unlink(missing_ok=True)  # type: ignore[call-arg]
            logging.info("[cleanup] deleted %s", wav_path)
        except Exception as e:
            logging.warning("[cleanup] could not delete %s: %s", wav_path, e)


if __name__ == "__main__":
    main()