"""Scenes and their timing, built from the measured narration.

    python3 timeline.py        # print the schedule, check anchors, write build/timing.json

Each scene is a run of narration lines with gaps between them. A scene's beats are its
lines, with local start and end times and the manifest's per-sentence times, so the web
scenes can place things on a word (runtime.js T.w). The film is the scenes played back to
back; audio.py uses the same schedule, so pictures and sound share one clock (L15).
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')
MAN = json.load(open(os.path.join(BUILD, 'narration', 'manifest.json')))
FPS = 30

# (scene id, engine, chapter number, chapter label, [lines and gaps]); a number is a gap in seconds.
G = 0.45   # the usual breath between lines
SCENES = [
    ('S01_group', 'web', None, None, [0.6, 'h1', G, 'h2', 0.5]),
    ('S02_desk', 'web', 0, 'The Purchase Desk', [0.5, 'h3', G, 'h4', 0.5, 'h5', 0.9]),
    ('S03_team', 'web', 0, 'The Purchase Desk', [0.5, 't1', 0.3, 't2', G, 't3', G, 't4', G, 't5', 0.6]),
    ('S04_journey', 'web', 0, 'The Purchase Desk', [0.4, 't6', 1.0]),
    ('S05_req', 'web', 1, 'Step 1: Requirement', [0.5, 'r1', 0.3, 'r2', G, 'r3', G, 'r4', G, 'r5', 0.8]),
    ('S06a_known', 'web', 2, 'Step 2: Market (outside the bot)', [0.5, 'm1', G, 'm2', G, 'm3', 0.5]),
    ('S06b_research', 'web', 2, 'Step 2: Market (outside the bot)', [0.4, 'm4', G, 'm5', G, 'm6', 0.6]),
    ('S06c_outside', 'web', 2, 'Step 2: Market (outside the bot)', [0.4, 'm7', G, 'm8', 0.8]),
    ('S07_shops', 'web', 3, 'Step 3: Shops into the bot', [0.5, 's1', 0.3, 's2', G, 's3', G, 's4', G, 's5', G,
                                                          's6', 0.8]),
    ('S08_approval', 'web', 4, 'Step 4: Approval', [0.5, 'a1', 0.3, 'a2', G, 'a3', G, 'a4', G, 'a5', G, 'a6', 0.9]),
    ('S09_indent', 'web', 5, 'Step 5: Indents', [0.5, 'i1', 0.3, 'i2', G, 'i3', G, 'i4', 0.8]),
    ('S10_bills', 'web', 6, 'Step 6: Purchase and bills', [0.5, 'b1', 0.3, 'b2', G, 'b3', G, 'b4', G, 'b5', 0.8]),
    ('S11_dispatch', 'web', 7, 'Step 7: Dispatch', [0.5, 'd1', 0.3, 'd2', G, 'd3', 0.8]),
    ('S12_received', 'web', 8, 'Step 8: Received at site', [0.5, 'g1', 0.3, 'g2', G, 'g3', 0.6, 'g4', 1.2]),
    ('S13a_cases', 'web', 9, 'When things go differently', [0.6, 'x1', 0.5, 'x2', 0.6, 'x3', 0.8]),
    ('S13b_cases', 'web', 9, 'When things go differently', [0.4, 'x4', 0.6, 'x5', 0.6, 'x6', 0.9]),
    ('S14_roles', 'web', 10, 'Who does what', [0.6, 'w1', 0.4, 'w2', 0.6, 'w3', 0.6, 'w4', 0.6, 'w5', 0.9]),
    ('S15_close', 'web', 11, 'Remember', [0.5, 'c1', 0.6, 'c2', 4.0]),
]


def build():
    scenes, lines = [], {}
    t = 0.0
    for sid, engine, num, label, items in SCENES:
        local, beats = 0.0, []
        for it in items:
            if isinstance(it, (int, float)):
                local += it
                continue
            m = MAN[it]
            beats.append({'id': it, 'start': round(local, 3), 'end': round(local + m['dur'], 3), 'text': m['text'],
                          'sents': m['sents']})
            lines[it] = (t + local, t + local + m['dur'])
            local += m['dur']
        # whole frames, so scenes butt together exactly
        dur = round(local * FPS) / FPS
        scenes.append({'id': sid, 'engine': engine, 'chapter': num, 'label': label, 'start': round(t, 4),
                       'duration': dur, 'beats': beats})
        t += dur
    return scenes, lines, t


SC, A, TOTAL = build()
START = {s['id']: s['start'] for s in SC}


def s(k):
    return A[k][0]


def e(k):
    return A[k][1]


def wt(lid, phrase, after=0.0):
    """Film time at which `phrase` starts inside line `lid` (same rule as runtime.js T.w)."""
    text = MAN[lid]['text']
    idx = text.find(phrase)
    if idx < 0:
        raise KeyError(f'{phrase!r} not in {lid}')
    pos = 0
    for t0, t1, sent in MAN[lid]['sents']:
        j = text.find(sent, pos)
        if j <= idx < j + len(sent) + 1:
            frac = _spoken(sent[:idx - j]) / max(1, _spoken(sent))
            return s(lid) + t0 + (t1 - t0) * frac + after
        pos = j + len(sent)
    raise KeyError(f'{phrase!r} not placed in {lid}')


def _spoken(x):
    return len(re.sub(r"[\s,.।?!:;'\"()\-]", '', x))


def chapters():
    """YouTube chapters: (time, label) at the first scene of each chapter."""
    out, seen = [(0.0, 'Opening')], set()
    for sc in SC:
        if sc['label'] and sc['label'] not in seen:
            seen.add(sc['label'])
            out.append((sc['start'], sc['label']))
    return out


if __name__ == '__main__':
    missing = [lid for sc in SCENES for lid in sc[4] if isinstance(lid, str) and lid not in MAN]
    if missing:
        raise SystemExit(f'lines missing from the manifest: {missing}')
    from script import LINES2 as LINES
    unused = [lid for lid, _ in LINES if lid not in A]
    if unused:
        raise SystemExit(f'lines not placed in any scene: {unused}')
    for sc in SC:
        m, sec = divmod(sc['start'], 60)
        print(f"{int(m)}:{sec:05.2f}  {sc['id']:16s} {sc['duration']:6.2f}s  {len(sc['beats'])} lines  {sc['label'] or ''}")
    print(f'TOTAL {TOTAL:.2f}s = {int(TOTAL // 60)}:{TOTAL % 60:04.1f}')
    for t, lab in chapters():
        print(f'  chapter {int(t // 60)}:{int(t % 60):02d}  {lab}')
    os.makedirs(BUILD, exist_ok=True)
    json.dump({'fps': FPS, 'total': TOTAL, 'scenes': SC}, open(os.path.join(BUILD, 'timing.json'), 'w'),
              ensure_ascii=False, indent=1)
    print('wrote build/timing.json')
