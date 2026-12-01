"""English subtitles (.srt) from the script's English meaning, timed to the narration.

    python3 captions.py      # -> output/purchase_desk_workflow_hindi.en.srt

Each line's English is split into sentences; the sentences share the line's time in proportion to the Hindi
sentences they follow (the manifest's per-sentence times), one cue per sentence, wrapped to two lines of at most
46 characters. A cue that would need three lines is split in two at a comma.
"""
import os
import re
import textwrap

from script import ENGLISH
from timeline import A, MAN

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'output')
W = 46


def stamp(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def pieces(text):
    out = []
    for sent in re.split(r'(?<=[.?!:])\s+(?=[A-Z"“])', text.strip()):
        lines = textwrap.wrap(sent, W)
        if len(lines) <= 2:
            out.append(sent)
            continue
        # too long for two lines: split at the comma nearest the middle
        commas = [m.end() for m in re.finditer(r',\s', sent)]
        if commas:
            mid = min(commas, key=lambda c: abs(c - len(sent) / 2))
            out += [sent[:mid].strip(), sent[mid:].strip()]
        else:
            words = sent.split()
            out += [' '.join(words[:len(words) // 2]), ' '.join(words[len(words) // 2:])]
    return out


def main():
    cues = []
    for lid, (a, b) in sorted(A.items(), key=lambda kv: kv[1][0]):
        ps = pieces(ENGLISH[lid])
        total = sum(len(p) for p in ps)
        t = a
        for p in ps:
            d = (b - a) * len(p) / total
            cues.append((t, t + d, '\n'.join(textwrap.wrap(p, W))))
            t += d
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'purchase_desk_workflow_hindi.en.srt')
    with open(path, 'w', encoding='utf-8') as f:
        for i, (t0, t1, txt) in enumerate(cues, 1):
            f.write(f'{i}\n{stamp(t0)} --> {stamp(t1 - 0.04)}\n{txt}\n\n')
    print(f'wrote {path}: {len(cues)} cues')


if __name__ == '__main__':
    main()
