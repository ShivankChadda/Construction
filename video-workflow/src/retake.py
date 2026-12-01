"""Choose the clearest Sarvam take of each sentence by reading every take back with speech-to-text.

    python3 retake.py [--max 4] [--warn 0.03]     # then: python3 narration.py && asr_check.py

Sarvam's Bulbul samples (temperature 0.45), so the same sentence comes out a little differently each time; a word
like इंडेंट is clear in one take and heard as इंडियन in the next (29 Nov film, first read-back: four different
mishearings of इंडेंट). For every sentence whose current take reads back above --warn, up to --max more takes are
asked for, each read back with Sarvam saarika (the same listener as youtube-/tools/asr_check.py), and the take with
the lowest character error rate is kept in build/narration/takes.json. A sentence that is only a name the listener
writes in Latin letters (चड्ढा साहब -> "Chaddha साहब") is a spelling, not a fault, and is skipped.
"""
import argparse
import difflib
import json
import os
import re
import sys

sys.path.insert(0, '/home/user/youtube-/tools')
import asr_check as A   # noqa: E402

import narration as N   # noqa: E402
from script import LINES2  # noqa: E402

CACHE = os.path.join(N.OUT, '..', 'asr_cache')
LATIN_NAMES = {'चड्ढा साहब।'}


def cer(text, heard):
    s, t = A.norm(text, 'hi-IN'), A.norm(heard, 'hi-IN')
    return 1 - difflib.SequenceMatcher(None, s, t, autojunk=False).ratio()


def score(text, take):
    x = N.trim(N.tts(text, take))
    heard = A.transcribe(x, N.SR, 'hi-IN', CACHE)
    return cer(text, heard), heard


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max', type=int, default=4)
    ap.add_argument('--warn', type=float, default=0.03)
    a = ap.parse_args()
    takes = dict(N.TAKES)
    for lid, text in LINES2:
        for sent in N.sentences(text):
            if sent in LATIN_NAMES:
                continue
            cur = takes.get(sent, 0)
            best = (score(sent, cur)[0], cur)
            if best[0] <= a.warn:
                continue
            tried = [f'{cur}:{best[0]:.3f}']
            for k in range(1, a.max + 1):
                if k == cur:
                    continue
                c, heard = score(sent, k)
                tried.append(f'{k}:{c:.3f}')
                if c < best[0]:
                    best = (c, k)
                if c == 0:
                    break
            takes[sent] = best[1]
            print(f'{lid:4s} take {best[1]} (CER {best[0]:.3f}; tried {" ".join(tried)})  {sent}')
    json.dump({k: v for k, v in takes.items() if v}, open(N.TAKES_PATH, 'w'), ensure_ascii=False, indent=1)
    print(f'wrote {N.TAKES_PATH}')


if __name__ == '__main__':
    main()
