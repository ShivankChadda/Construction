"""The sound: the narration on its lines, a quiet synthesised music bed, and soft UI sounds at the kit's events.

    python3 audio.py        # -> build/mix_raw.wav (48 kHz stereo); then mux.py normalises to -14 LUFS, -2 dBTP

House rules (youtube repo L18-L21): the narrator is always on top. The bed and the effects sit 18 LU or more under
the voice while it speaks; nothing piercing in 2-10 kHz (every sound here is a sine or low-passed noise under
1.5 kHz, apart from a brief soft tick); effects only at story moments (a message lands, a tap, a step on the rail,
"Recorded"). The cues come from the rendered scenes (build/scenes/<id>.json, written by web/render.mjs), so sound
and picture share one clock.
"""
import json
import os

import numpy as np
import soundfile as sf
from scipy import signal

from timeline import A, MAN, SC, TOTAL

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')
SR = 48000
N = int((TOTAL + 0.5) * SR)
BED_UNDER_SPEECH = 27.0     # LU under the voice while it speaks
BED_UNDER_GAPS = 19.0       # in the breaths and the scene tails the bed comes up a little
FX_UNDER = 19.0             # each effect's 0.4 s loudness at least this far under the voice's


def sos(kind, f, order=2):
    if kind == 'bp':
        return signal.butter(order, [f[0] / (SR / 2), f[1] / (SR / 2)], 'bandpass', output='sos')
    return signal.butter(order, f / (SR / 2), kind, output='sos')


def k_power(x):
    """Per-sample loudness power, K-weighted as in ITU-R BS.1770 (48 kHz); x is (n, 2)."""
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285],
                       [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    y = signal.lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], y, axis=0)
    return (y ** 2).sum(axis=1)


def lufs(x):
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    return -0.691 + 10 * np.log10(np.mean(k_power(x)) + 1e-20)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)


# ------------------------------------------------------------------ the voice
def voice_track():
    v = np.zeros(N, np.float32)
    for lid, (a, b) in A.items():
        x, sr = sf.read(os.path.join(BUILD, 'narration', f'{lid}.wav'))
        if sr != SR:
            x = signal.resample_poly(x, SR // 1000, sr // 1000)
        i = int(a * SR)
        v[i:i + len(x)] += x[:N - i].astype(np.float32)
    return v


def speaking(v):
    """1 where the narrator speaks (lines, with pauses under 0.6 s bridged), smoothed for ducking."""
    m = np.zeros(N, np.float32)
    for a, b in A.values():
        m[int(a * SR):int(b * SR)] = 1
    # smooth: attack 0.12 s, release 0.5 s, done on a 100 Hz grid
    g = m[::480]
    out = np.zeros_like(g)
    for i in range(len(g)):
        prev = out[i - 1] if i else 0
        k = 0.12 if g[i] > prev else 0.03
        out[i] = prev + (g[i] - prev) * k
    return np.interp(np.arange(N), np.arange(len(out)) * 480, out).astype(np.float32)


# ------------------------------------------------------------------ the bed: a slow, warm pad with a soft arpeggio
CHORDS = [  # D major family, voiced low (Hz); each chord 6.4 s
    [146.83, 220.00, 277.18, 329.63],   # Dmaj9-ish
    [123.47, 185.00, 246.94, 293.66],   # Bm7
    [98.00, 196.00, 246.94, 293.66],    # Gmaj7
    [110.00, 220.00, 277.18, 329.63],   # A6sus
]


def bed():
    t = np.arange(N) / SR
    L = np.zeros(N, np.float32)
    R = np.zeros(N, np.float32)
    span = 6.4
    for ci in range(int(TOTAL / span) + 2):
        ch = CHORDS[ci % len(CHORDS)]
        t0 = ci * span
        i0, i1 = max(0, int((t0 - 1.2) * SR)), min(N, int((t0 + span + 1.2) * SR))
        if i0 >= i1:
            continue
        tt = t[i0:i1]
        w = np.clip((tt - (t0 - 1.2)) / 2.4, 0, 1) * np.clip(((t0 + span + 1.2) - tt) / 2.4, 0, 1)
        for j, f in enumerate(ch):
            for det, pan in ((0.997, 0.25), (1.003, 0.75)):
                x = np.sin(2 * np.pi * f * det * tt + j) + 0.25 * np.sin(4 * np.pi * f * det * tt)
                L[i0:i1] += (x * w * (1 - pan) * 0.18).astype(np.float32)
                R[i0:i1] += (x * w * pan * 0.18).astype(np.float32)
        # a soft arpeggio: one note every 0.8 s, an octave up, short and round
        for k in range(8):
            ta = t0 + k * 0.8
            ia = int(ta * SR)
            if ia >= N or ia < 0:
                continue
            f = ch[(k % 3) + 1] * 2
            n = min(int(1.6 * SR), N - ia)
            note = np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, 0.01, 0.45) * 0.10
            pan = 0.35 if k % 2 else 0.65
            L[ia:ia + n] += (note * (1 - pan)).astype(np.float32)
            R[ia:ia + n] += (note * pan).astype(np.float32)
    lo = sos('low', 1400.0, 2)
    x = np.stack([signal.sosfilt(lo, L), signal.sosfilt(lo, R)], 1).astype(np.float32)
    # slow breathing in level
    x *= (0.85 + 0.15 * np.sin(2 * np.pi * t / 11.0))[:, None].astype(np.float32)
    return x


# ------------------------------------------------------------------ effects
def fx_sound(name):
    if name == 'msg':        # a soft two-note blip
        n = int(0.16 * SR)
        tt = np.arange(n) / SR
        return (np.sin(2 * np.pi * 740 * tt) * env(n, 0.003, 0.05) + 0.6 * np.sin(2 * np.pi * 988 * tt) * env(n, 0.03, 0.05)) * 0.5
    if name == 'send':       # a short upward glide
        n = int(0.14 * SR)
        f = np.linspace(520, 880, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.004, 0.045) * 0.5
    if name == 'tap':        # a round low click
        n = int(0.06 * SR)
        tt = np.arange(n) / SR
        noise = signal.sosfilt(sos('low', 1800.0, 2), np.random.default_rng(3).standard_normal(n)) * 0.25
        return (np.sin(2 * np.pi * 420 * tt) + noise) * env(n, 0.001, 0.012) * 0.6
    if name == 'rec':        # "Recorded": a gentle two-note chime, low
        n = int(0.9 * SR)
        tt = np.arange(n) / SR
        a = np.sin(2 * np.pi * 523.25 * tt) * env(n, 0.005, 0.35)
        b = np.zeros(n)
        k = int(0.11 * SR)
        b[k:] = np.sin(2 * np.pi * 783.99 * tt[:n - k]) * env(n - k, 0.005, 0.4)
        return (a + 0.8 * b) * 0.32
    if name == 'step':       # a soft rising air for a step on the rail
        n = int(0.6 * SR)
        r = np.random.default_rng(7).standard_normal(n)
        x = signal.sosfilt(sos('bp', (250.0, 1200.0), 2), r)
        w = np.sin(np.pi * np.arange(n) / n) ** 2
        return x * w * 0.35
    if name == 'paper':      # a paper slide
        n = int(0.35 * SR)
        r = np.random.default_rng(11).standard_normal(n)
        return signal.sosfilt(sos('bp', (300.0, 1400.0), 2), r) * np.sin(np.pi * np.arange(n) / n) * 0.3
    return None


def fx_track():
    x = np.zeros((N, 2), np.float32)
    used = []
    for sc in SC:
        meta = os.path.join(BUILD, 'scenes', f"{sc['id']}.json")
        if not os.path.exists(meta):
            continue
        for c in json.load(open(meta)).get('sfx', []):
            s = fx_sound(c['name'])
            if s is None:
                continue
            t = sc['start'] + c['t']
            # never two effects within 0.12 s (a burst of messages is one sound)
            if used and t - used[-1] < 0.12:
                continue
            used.append(t)
            i = int(t * SR)
            if i >= N:
                continue
            s = s[:N - i] * c.get('gain', 1.0)
            pan = c.get('pan', 0.0)
            x[i:i + len(s), 0] += (s * (1 - pan) * 0.7).astype(np.float32)
            x[i:i + len(s), 1] += (s * (1 + pan) * 0.7).astype(np.float32)
    return x, len(used)


def limit(x, thr):
    """A look-ahead peak limiter: the few voice peaks above `thr` are pulled down over 5 ms and let go over 80 ms,
    so loudnorm can lift the film to -14 LUFS in its linear mode without passing -2 dBTP (first cut: -14.8 LUFS)."""
    from scipy.ndimage import minimum_filter1d
    a = np.abs(x).max(axis=1)
    g = np.minimum(1.0, thr / np.maximum(a, 1e-9))
    g = minimum_filter1d(g, int(0.005 * SR) * 2 + 1)            # look ahead and behind 5 ms
    rel = np.exp(-1 / (0.08 * SR))
    out = np.empty_like(g)
    cur = 1.0
    for i in range(len(g)):                                     # instant attack (already looked ahead), slow release
        cur = g[i] if g[i] < cur else g[i] + (cur - g[i]) * rel
        out[i] = cur
    return (x * out[:, None]).astype(np.float32)


def main():
    v = voice_track()
    speak = speaking(v)
    Lv = lufs(v[np.abs(v) > 1e-4])
    b = bed()
    # set the bed's level against the voice: BED_UNDER_SPEECH while speaking, BED_UNDER_GAPS in the gaps
    Lb = lufs(b)
    g_speech = 10 ** ((Lv - BED_UNDER_SPEECH - Lb) / 20)
    g_gap = 10 ** ((Lv - BED_UNDER_GAPS - Lb) / 20)
    gain = (g_gap + (g_speech - g_gap) * speak)[:, None]
    # fade the bed in over the first 2 s and out over the last 3 s
    t = np.arange(N) / SR
    fade = np.clip(t / 2.0, 0, 1) * np.clip((TOTAL - t) / 3.0, 0, 1)
    b = b * gain * fade[:, None]
    fx, nfx = fx_track()
    # each effect's level: its 0.4 s loudness at least FX_UNDER under the voice's integrated loudness
    if nfx:
        p = k_power(fx)
        h = int(0.4 * SR)
        c = np.concatenate([[0], np.cumsum(p)])
        mom = -0.691 + 10 * np.log10((c[h:] - c[:-h]) / h + 1e-20)
        g = 10 ** (min(0.0, (Lv - FX_UNDER) - mom.max()) / 20)
        fx *= g
    mix = np.stack([v, v], 1) + b + fx
    mix = limit(mix, 10 ** (-6.5 / 20))
    peak = np.abs(mix).max()
    if peak > 0.98:
        mix *= 0.98 / peak
    sf.write(os.path.join(BUILD, 'mix_raw.wav'), mix, SR, subtype='PCM_24')
    sf.write(os.path.join(BUILD, 'stem_fx.wav'), b + fx, SR, subtype='PCM_24')
    sf.write(os.path.join(BUILD, 'stem_voice.wav'), v, SR, subtype='PCM_24')
    # the margins, measured (A3): bed + effects under the voice, line by line
    worst = []
    fxb = b + fx
    for lid, (a0, a1) in A.items():
        i0, i1 = int(a0 * SR), int(a1 * SR)
        worst.append((lufs(v[i0:i1]) - lufs(fxb[i0:i1]), lid))
    worst.sort()
    print(f'voice {Lv:.1f} LUFS (speech); {nfx} effects; bed+effects under the voice per line, closest: '
          + ', '.join(f'{d:.1f} LU ({k})' for d, k in worst[:4]))
    if worst[0][0] < 18:
        raise SystemExit('FAIL: something is within 18 LU of the voice')
    print('wrote build/mix_raw.wav')


if __name__ == '__main__':
    main()
