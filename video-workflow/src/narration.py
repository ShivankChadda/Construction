"""Hindi narration with Sarvam Bulbul v3 (copied from youtube repo film 07), one sentence at a time, plus a manifest.

    python3 narration.py            # all lines
    python3 narration.py hook1 ...  # selected lines

Kokoro (the English films' voice) has only a small set of Hindi voices, phonemised by
espeak; Sarvam's Bulbul is built for Indian languages and reads Hindi-English
code-mixing naturally (research/hindi-policy/REPORT.md §4). The environment's proxy adds the API key.

Each sentence is synthesised separately, trimmed of its own leading and trailing
silence, and joined with a fixed pause, so the manifest knows where every sentence
starts (timeline.wt() uses that). Clips are cached in build/tts_cache/ by a hash of
(text, speaker, pace, model): re-running only pays for lines that changed.
Check every run with tools/asr_check.py (speech-to-text round trip) and the pace
printed at the end.
"""
import base64
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

from script import LINES2 as LINES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'build', 'narration')
CACHE = os.path.join(HERE, '..', 'build', 'tts_cache')
MODEL = 'bulbul:v3'
SPEAKER = os.environ.get('SARVAM_SPEAKER', 'aditya')
PACE = float(os.environ.get('SARVAM_PACE', '1.0'))
TEMP = float(os.environ.get('SARVAM_TEMP', '0.45'))   # 0.4-0.5: controlled delivery (research notes/01)
SR = 24000
PAUSE = 0.30          # between sentences of one line
EDGE = 0.03           # silence kept at each end of a sentence


def sentences(text):
    return [x.strip() for x in re.split(r'(?<=[।?!.])\s+', text) if x.strip()]


TAKES_PATH = os.path.join(OUT, 'takes.json')
TAKES = json.load(open(TAKES_PATH)) if os.path.exists(TAKES_PATH) else {}


def tts(text, take=None):
    """One sentence. `take` > 0 asks Sarvam again for the same text (a new random take, cached under its own key);
    the take a sentence uses is chosen by retake.py from a speech read-back and kept in build/narration/takes.json."""
    take = TAKES.get(text, 0) if take is None else take
    sig = [text, SPEAKER, PACE, TEMP, MODEL, SR] + ([take] if take else [])
    key = hashlib.sha1(json.dumps(sig).encode()).hexdigest()[:16]
    path = os.path.join(CACHE, f'{key}.wav')
    if not os.path.exists(path):
        body = {'text': text, 'target_language_code': 'hi-IN', 'model': MODEL, 'speaker': SPEAKER,
                'pace': PACE, 'temperature': TEMP, 'speech_sample_rate': SR}
        req = urllib.request.Request('https://api.sarvam.ai/text-to-speech', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json'})
        for attempt in range(5):
            try:
                r = json.load(urllib.request.urlopen(req, timeout=120))
                break
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == 4:
                    raise
                print('  retry', attempt + 1, e)
                time.sleep(2 ** (attempt + 1))
        os.makedirs(CACHE, exist_ok=True)
        with open(path, 'wb') as f:
            f.write(base64.b64decode(r['audios'][0]))
    x, sr = sf.read(path)
    assert sr == SR, sr
    return x.astype(np.float32)


def trim(x, thresh=0.012):
    """Cut leading and trailing silence, keeping EDGE seconds."""
    win = int(0.01 * SR)
    env = np.convolve(np.abs(x), np.ones(win) / win, 'same')
    on = np.where(env > thresh)[0]
    if len(on) == 0:
        return x
    a = max(0, on[0] - int(EDGE * SR))
    b = min(len(x), on[-1] + int(EDGE * SR))
    return x[a:b]


def main(ids=None):
    os.makedirs(OUT, exist_ok=True)
    man_path = os.path.join(OUT, 'manifest.json')
    man = json.load(open(man_path)) if os.path.exists(man_path) else {}
    for lid, text in LINES:
        if ids and lid not in ids:
            continue
        parts = sentences(text)
        audio, sents, t = [], [], 0.0
        for i, part in enumerate(parts):
            a = trim(tts(part))
            f = int(0.008 * SR)
            a[:f] *= np.linspace(0, 1, f)
            a[-f:] *= np.linspace(1, 0, f)
            sents.append([round(t, 3), round(t + len(a) / SR, 3), part])
            audio.append(a)
            t += len(a) / SR
            if i + 1 < len(parts):
                audio.append(np.zeros(int(PAUSE * SR), np.float32))
                t += PAUSE
        a = np.concatenate(audio)
        sf.write(os.path.join(OUT, f'{lid}.wav'), a, SR)
        man[lid] = {'text': text, 'dur': len(a) / SR, 'sents': sents,
                    'voice': f'sarvam {MODEL} {SPEAKER} pace {PACE} temperature {TEMP}'}
        print(f'{lid:8s} {len(a) / SR:6.2f}s  {text[:70]}')
    order = [lid for lid, _ in LINES]
    man = {k: man[k] for k in order if k in man}
    json.dump(man, open(man_path, 'w'), indent=1, ensure_ascii=False)
    words = sum(len(v['text'].split()) for v in man.values())
    speech = sum(v['dur'] for v in man.values())
    print(f'total {speech:.1f} s of speech, {words} words, {words / speech * 60:.0f} words a minute')


if __name__ == '__main__':
    main(sys.argv[1:] or None)
