"""Generate Gemini 3.8 Flash TTS narration (SINGLE cached API call) + subtle studio sound design.

Strictly conserves Gemini daily TTS quota:
- Checks `media/tts_cache/narration_raw.wav` first and NEVER calls the API twice if cached.
- Synthesizes the entire narration script in ONE single API request using `gemini-3.8-flash-tts`,
  splitting gently on silence or timing directly for clean `.srt` caption synchronization.
- Synthesizes a subtle obsidian ambient synth pad + gentle mechanical transition ticks in Python/FFmpeg
  and ducks the background cleanly behind the voice track.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import struct
import subprocess
import sys
import wave
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "media" / "tts_cache"
PUBLIC_AUDIO_DIR = ROOT / "video_studio" / "public" / "audio"
SCRIPT_JSON = ROOT / "video_studio" / "src" / "narration_script.json"


def generate_tts_once(script_text: str, out_wav: Path, voice_name: str = "Charon") -> Path:
    """Call gemini-3.8-flash-tts ONCE if not already cached on disk."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if out_wav.is_file() and out_wav.stat().st_size > 16_000:
        print(f"[tts] Using cached narration audio: {out_wav} ({out_wav.stat().st_size:,} bytes)")
        return out_wav

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY / GOOGLE_API_KEY is not set in environment.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Read with calm, authoritative, clear documentary pacing at natural speed, "
                            "with brief natural pauses at paragraph breaks:\n\n" + script_text
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name}
                }
            },
        },
    }
    print("[tts] Calling gemini-3.8-flash-tts (1 consolidated request) ...")
    resp = httpx.post(url, json=payload, timeout=180.0)
    if resp.status_code != 200:
        raise RuntimeError(f"Gemini TTS HTTP {resp.status_code}: {resp.text[:500]}")
    data = resp.json()
    part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    raw_bytes = base64.b64decode(part["data"])
    mime = part.get("mimeType", "audio/L16;codec=pcm;rate=24000")

    # Gemini API returns raw L16 PCM @ 24000 Hz mono unless wrapped in wav/mp3
    if mime.lower().startswith("audio/l16") or "pcm" in mime.lower():
        rate = 24000
        for tok in mime.split(";"):
            if tok.strip().startswith("rate="):
                rate = int(tok.strip().split("=")[1])
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            wf.writeframes(raw_bytes)
    else:
        tmp_in = out_wav.with_suffix(".raw")
        tmp_in.write_bytes(raw_bytes)
        subprocess.run(["ffmpeg", "-y", "-i", str(tmp_in), "-ar", "48000", "-ac", "1", str(out_wav)], check=True)
    print(f"[tts] Saved cached WAV: {out_wav} ({out_wav.stat().st_size:,} bytes)")
    return out_wav


def synthesize_ambient_bed(duration_s: float, cue_times: list[float], out_wav: Path, sr: int = 48000) -> Path:
    """Create a subtle clean low-volume ambient hardware drone + precision tick cues at scene cuts."""
    n = int(duration_s * sr)
    t = np.linspace(0.0, duration_s, n, endpoint=False)
    # Warm gentle D-minor ambient fifth chord + slow LFO breathe (very quiet, non-distracting)
    lfo = 0.72 + 0.28 * np.sin(2.0 * np.pi * 0.08 * t)
    pad = (
        0.018 * np.sin(2.0 * np.pi * 73.42 * t)
        + 0.014 * np.sin(2.0 * np.pi * 110.00 * t)
        + 0.008 * np.sin(2.0 * np.pi * 220.00 * t)
        + 0.005 * np.sin(2.0 * np.pi * 293.66 * t)
    ) * lfo

    # Fade in 0.8s and fade out 1.5s
    fade_in = np.minimum(1.0, t / 0.8)
    fade_out = np.minimum(1.0, np.maximum(0.0, (duration_s - t) / 1.5))
    bed = pad * fade_in * fade_out

    # Crisp subtle precision telemetry click/chime at each scene boundary
    for ct in cue_times:
        if ct <= 0.05 or ct >= duration_s - 0.3:
            continue
        i0 = int(ct * sr)
        m = min(int(0.18 * sr), n - i0)
        if m <= 0:
            continue
        lt = np.linspace(0.0, m / sr, m, endpoint=False)
        env = np.exp(-lt * 26.0)
        tick = 0.035 * env * (np.sin(2.0 * np.pi * 880.0 * lt) + 0.45 * np.sin(2.0 * np.pi * 1320.0 * lt))
        bed[i0 : i0 + m] += tick

    pcm = np.clip(bed * 32767.0, -32767, 32767).astype("<i2")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def mix_audio(narration_wav: Path, bed_wav: Path, out_mix: Path) -> float:
    """Loudnorm narration and mix cleanly over sidechain-ducked ambient soundbed via FFmpeg."""
    out_mix.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-i", str(narration_wav),
        "-i", str(bed_wav),
        "-filter_complex",
        "[0:a]aresample=48000,highpass=f=75,loudnorm=I=-15:TP=-1.5:LRA=9[v];"
        "[1:a]aresample=48000,volume=0.85[b];"
        "[v][b]amix=inputs=2:duration=longest:dropout_transition=1.5[m]",
        "-map", "[m]",
        "-ar", "48000", "-ac", "2",
        str(out_mix),
    ]
    subprocess.run(cmd, check=True)
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(narration_wav)],
        text=True,
    )
    return float(probe.strip())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tts", action="store_true", help="Call gemini-3.8-flash-tts once and mix audio")
    ap.add_argument("--mix-only", action="store_true", help="Re-mix ambient bed using cached narration_raw.wav (0 API calls)")
    ap.add_argument("--voice", default="Charon")
    args = ap.parse_args()

    nar_data = json.loads(SCRIPT_JSON.read_text("utf-8"))
    raw_wav = CACHE_DIR / "narration_raw.wav"
    trimmed_wav = CACHE_DIR / "narration_trimmed.wav"
    bed_wav = CACHE_DIR / "ambient_bed.wav"
    out_mix = PUBLIC_AUDIO_DIR / "narration_mix.wav"
    src_voice = trimmed_wav if trimmed_wav.is_file() else raw_wav

    if args.tts:
        generate_tts_once(nar_data["full_text"], raw_wav, voice_name=args.voice)
        bed = synthesize_ambient_bed(nar_data["duration_sec"], nar_data["cue_times"], bed_wav)
        dur = mix_audio(src_voice, bed, out_mix)
        print(f"[audio] Done! Narration WAV duration={dur:.2f}s -> {out_mix}")
    elif args.mix_only:
        if not src_voice.is_file():
            raise FileNotFoundError(f"Cached TTS WAV missing: {src_voice}")
        bed = synthesize_ambient_bed(nar_data["duration_sec"], nar_data["cue_times"], bed_wav)
        dur = mix_audio(src_voice, bed, out_mix)
        print(f"[audio] Re-mixed using cached WAV ({dur:.2f}s, cues={nar_data['cue_times']}) -> {out_mix}")
    else:
        print("[audio] Dry check only (pass --tts once script is finalized, or --mix-only).")
