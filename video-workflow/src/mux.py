"""Loudness-normalise the mix (two-pass EBU R128) and mux with the video.

    python3 mux.py [video.mp4] [mix_raw.wav] [out.mp4]
Targets YouTube-friendly -14 LUFS integrated, -2 dBTP (headroom for AAC overshoot).
"""
import json
import os
import re
import subprocess
import sys

BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build')


def _ffmpeg():
    return 'ffmpeg'

TARGET = dict(I=-14.0, TP=-2.0, LRA=11.0)


def loudnorm(src, dst):
    ff = _ffmpeg()
    flt = f"loudnorm=I={TARGET['I']}:TP={TARGET['TP']}:LRA={TARGET['LRA']}:print_format=json"
    r = subprocess.run([ff, '-hide_banner', '-i', src, '-af', flt, '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
    st = json.loads(m.group(0))
    flt2 = (f"loudnorm=I={TARGET['I']}:TP={TARGET['TP']}:LRA={TARGET['LRA']}:"
            f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
            f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
            f"offset={st['target_offset']}:linear=true")
    subprocess.check_call([ff, '-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-af', flt2,
                           '-ar', '48000', dst])
    print('loudness in:', st['input_i'], 'LUFS  tp', st['input_tp'])
    return st


def mux(video, audio, out):
    # write to a private temporary name and rename only when complete (L40): two runs at once, or a run that
    # dies half-way, can never leave a broken file under the final name
    ff = _ffmpeg()
    tmp = f'{out}.{os.getpid()}.part.mp4'
    subprocess.check_call([ff, '-hide_banner', '-loglevel', 'error', '-y', '-i', video, '-i', audio,
                           '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
                           '-b:a', '192k', '-shortest', '-movflags', '+faststart', tmp])
    os.replace(tmp, out)
    print('wrote', out)


if __name__ == '__main__':
    video = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BUILD, 'video.mp4')
    raw = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BUILD, 'mix_raw.wav')
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BUILD, '..', 'output', 'purchase_desk_workflow_hindi.mp4')
    norm = os.path.join(BUILD, 'mix.wav')
    loudnorm(raw, norm)
    mux(video, norm, out)
