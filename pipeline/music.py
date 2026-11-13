"""Ambient music bed — a restrained synth pad, generated locally.

Am - F - C - G pad, soft detuned voices, slow swell; written as WAV then
converted to brand/assets/music.mp3 (render.py ducks it under the voice).
Deterministic; runs once (skips if the mp3 already exists).
"""
import os
import subprocess
import wave

import numpy as np

SR = 44100
OUT_WAV = os.path.join("brand", "assets", "music_bed.wav")
OUT_MP3 = os.path.join("brand", "assets", "music.mp3")

# Am - F - C - G (roots + chord tones), two seconds per chord
CHORDS = [
    (110.00, 220.00, 261.63, 329.63),   # Am
    (87.31, 174.61, 220.00, 261.63),    # F
    (65.41, 130.81, 164.81, 196.00),    # C
    (98.00, 196.00, 246.94, 293.66),    # G
]
CHORD_SEC = 2.0


def _pad(chord, n, phase):
    t = (np.arange(n) + phase) / SR
    out = np.zeros(n)
    for i, f in enumerate(chord):
        det = 1.0 + (0.0012 if i % 2 else -0.0012)
        out += np.sin(2 * np.pi * f * t) * 1.0
        out += np.sin(2 * np.pi * f * det * t) * 0.7
        out += np.sin(2 * np.pi * f * 2 * t) * 0.12
    return out / len(chord)


def build(total_s=32.0):
    n_total = int(total_s * SR)
    mix = np.zeros(n_total)
    n_chord = int(CHORD_SEC * SR)
    fade = np.linspace(0, 1, n_chord)
    for k in range(int(np.ceil(total_s / CHORD_SEC))):
        start = k * n_chord
        seg = _pad(CHORDS[k % len(CHORDS)], n_chord, k * 13.7)
        # crossfade in/out for seamless chord changes
        env = np.ones(n_chord)
        edge = min(n_chord // 4, 8000)
        env[:edge] = fade[:edge]
        env[-edge:] = fade[-edge:]
        mix[start:start + n_chord] += seg * env
    # slow breathing swell + gentle highpass-ish shaping via tremolo
    t = np.arange(n_total) / SR
    mix *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.1 * t))
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.32
    # simple one-pole lowpass for warmth
    out = np.zeros_like(mix)
    alpha = 0.12
    acc = 0.0
    for i in range(n_total):
        acc += alpha * (mix[i] - acc)
        out[i] = acc
    stereo = np.repeat(out[:, None], 2, axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(OUT_WAV, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    if not os.path.exists(OUT_MP3):
        build()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", OUT_WAV,
                        "-c:a", "libmp3lame", "-b:a", "128k", OUT_MP3],
                       check=True)
        os.remove(OUT_WAV)
    print("music bed:", OUT_MP3)
