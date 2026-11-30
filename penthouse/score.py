"""Score the film from timeline.json: a sound on every part that lands, in its own material, then the music.

Each stage has a voice synthesised here (no samples): low stone for the slab, concrete for the columns, brick for the
walls, a tile tick for the floors, wood for the furniture, thin metal for frames and rails, a ping for each pane, a
rustle for the planting. The wave is a rising swell, the lights a soft chime, the roof a deep thud, the dive a whoosh.
The music track (out/music.mp3, optional) is offset so its swell lands on the wave, and the mix is mastered to -14 LUFS.

Run: python score.py [--music out/music.mp3] [--swell 13.5]   (writes out/final.mp4)
"""
import argparse
import json
import os
import subprocess
import wave as wavefile

import numpy as np

OUT = os.environ.get("BLUEPRINT_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
SR = 48000
ap = argparse.ArgumentParser()
ap.add_argument("--music", default=os.path.join(OUT, "music.mp3"))
ap.add_argument("--swell", type=float, default=None, help="where the swell is in the music track, in seconds")
args = ap.parse_args()
T = json.load(open(os.path.join(OUT, "timeline.json")))
DUR = T["frames"] / T["fps"]
rng = np.random.default_rng(7)
mix = np.zeros((int((DUR + 1.5) * SR), 2))


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-t / decay)


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def tone(freqs, dur, decay, attack=0.002, amps=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    amps = amps or [1.0] * len(freqs)
    return sum(a * np.sin(2 * np.pi * f * t) for f, a in zip(freqs, amps)) * env(n, attack, decay)


def noise(dur, decay, cutoff, attack=0.001):
    n = int(dur * SR)
    return lowpass(rng.standard_normal(n), cutoff) * env(n, attack, decay)


def layer(*parts):
    """Sum sounds of different lengths."""
    out = np.zeros(max(len(p) for p in parts))
    for p in parts:
        out[: len(p)] += p
    return out


def voice(stage, k):
    """One landing: the stage's material, detuned a little each time so a run of parts does not machine-gun."""
    d = 1 + 0.12 * rng.standard_normal()
    if stage == "slab":
        return layer(tone([62 * d, 124 * d], 0.5, 0.12) * 0.9, noise(0.2, 0.03, 500) * 0.5)
    if stage == "columns":
        return layer(tone([110 * d, 230 * d], 0.4, 0.08) * 0.7, noise(0.15, 0.02, 900) * 0.5)
    if stage == "walls":
        return layer(tone([180 * d, 410 * d], 0.25, 0.045) * 0.5, noise(0.1, 0.015, 1800) * 0.45)
    if stage == "floors":
        return layer(tone([1500 * d, 2600 * d], 0.08, 0.012, amps=[0.5, 0.3]) * 0.22, noise(0.05, 0.006, 6000) * 0.18)
    if stage == "stairs":
        return layer(tone([140 * d, 300 * d], 0.3, 0.06) * 0.6, noise(0.1, 0.02, 1200) * 0.4)
    if stage in ("frames", "rails"):
        return tone([1250 * d, 2930 * d, 4100 * d], 0.35, 0.07, amps=[0.5, 0.35, 0.2]) * 0.3
    if stage == "glass":
        return tone([2200 * d, 3720 * d, 5400 * d], 0.9, 0.25, amps=[0.5, 0.3, 0.15]) * 0.3
    if stage == "furniture":
        return layer(tone([330 * d, 520 * d], 0.25, 0.05) * 0.55, noise(0.06, 0.01, 2500) * 0.3)
    if stage == "terrace":
        return noise(0.5, 0.14, 5000, attack=0.08) * 0.35
    return layer(tone([70 * d, 140 * d], 0.8, 0.2) * 0.9, noise(0.3, 0.06, 400) * 0.6)  # the roof


def place(sound, t, pan=0.0, gain=1.0):
    i = int(t * SR)
    n = min(len(sound), len(mix) - i)
    left, right = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
    mix[i:i + n, 0] += sound[:n] * gain * left
    mix[i:i + n, 1] += sound[:n] * gain * right


per_frame = {}
for e in T["landings"]:
    per_frame[e["frame"]] = per_frame.get(e["frame"], 0) + 1
for k, e in enumerate(T["landings"]):
    crowd = per_frame[e["frame"]]  # many parts on one frame share the level of two
    place(voice(e["stage"], k), e["t"] + rng.uniform(0, 1 / T["fps"]), pan=rng.uniform(-0.6, 0.6), gain=min(1.0, 2.0 / crowd) ** 0.5)

# the wave: a swell of noise opening up, with a rising shimmer
w0, w1 = T["wave"]["t0"], T["wave"]["t1"]
n = int((w1 - w0 + 1.2) * SR)
t = np.arange(n) / SR
rise = np.clip(t / (w1 - w0), 0, 1)
swell = lowpass(rng.standard_normal(n), 1200) * rise ** 2 * np.exp(-np.clip(t - (w1 - w0), 0, None) / 0.35)
shimmer = sum(np.sin(2 * np.pi * f * (1 + 0.15 * rise) * t) for f in (392, 494, 587, 784)) * rise ** 3 * np.exp(-np.clip(t - (w1 - w0), 0, None) / 0.5)
place(swell * 0.9 + shimmer * 0.06, w0)
place(tone([784, 1175, 1568], 2.0, 0.6, attack=0.01, amps=[0.5, 0.35, 0.2]) * 0.35, T["lights_on"])  # the lights
# the dive: air rushing past, peaking as the camera passes the glass
d0, g = T["dive"], T["through_glass"]
n = int((g - d0 + 1.0) * SR)
t = np.arange(n) / SR
whoosh = lowpass(rng.standard_normal(n), 2500) * np.exp(-((t - (g - d0)) / 0.7) ** 2)
place(whoosh * 0.7, d0)
# room tone once inside
n = int((T["end"] - g + 1.0) * SR)
place(lowpass(rng.standard_normal(n), 300) * np.minimum(1, np.arange(n) / SR / 0.8) * 0.12, g)

mix /= max(1.0, np.abs(mix).max() / 0.9)
fx = os.path.join(OUT, "fx.wav")
with wavefile.open(fx, "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes((mix * 32767).astype("<i2").tobytes())
print("sounds placed:", len(T["landings"]) + 4)

silent, final = os.path.join(OUT, "silent.mp4"), os.path.join(OUT, "final.mp4")
inputs = ["-i", silent, "-i", fx]
chain = "[1:a]"
if os.path.exists(args.music):
    swell_at = args.swell if args.swell is not None else w0
    offset = w0 - swell_at  # positive: the music starts late; negative: its head is trimmed
    inputs += ["-ss", f"{-offset:.3f}", "-i", args.music] if offset < 0 else ["-itsoffset", f"{offset:.3f}", "-i", args.music]
    chain = f"[2:a]volume=0.8,afade=t=out:st={DUR - 1.5:.2f}:d=1.5[m];[1:a][m]amix=inputs=2:normalize=0:duration=longest,"
    print(f"music offset {offset:+.2f} s so its swell lands on the wave at {w0:.2f} s")
else:
    print("no music track found: action sounds only")
chain += f"atrim=0:{DUR:.3f},"
TARGET = "loudnorm=I=-14:TP=-1.5:LRA=11"

# Two passes: one-pass loudnorm only estimates and lands a LUFS or two off on a clip this short.
probe = subprocess.run([FFMPEG, "-hide_banner", "-nostats", *inputs, "-filter_complex", chain + TARGET + ":print_format=json[a]",
                        "-map", "[a]", "-f", "null", "-"], check=True, capture_output=True, text=True).stderr
m = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
measured = (f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run([FFMPEG, "-y", "-loglevel", "error", *inputs, "-filter_complex", chain + TARGET + measured + "[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-shortest", final], check=True)
os.remove(fx)
print("wrote", final)
