"""Join the rendered scene clips into the silent film, in timeline order.

    python3 assemble.py        # build/scenes/<id>.mp4 (web: node web/render.mjs; S09: eq_manim.py) -> build/video.mp4

Every clip must exist and hold exactly its scene's frame count, so the picture stays on the narration's
clock (A6). All clips share one encoding (H.264, yuv420p, 30 fps, GOP 60), so they join without re-encoding.
"""
import os
import subprocess
import sys

from timeline import SC, FPS

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')


def frames(path):
    return int(subprocess.check_output(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0',
                                        '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', path]).strip())


def main():
    bad = []
    lst = os.path.join(BUILD, 'scenes', 'list.txt')
    with open(lst, 'w') as f:
        for sc in SC:
            p = os.path.join(BUILD, 'scenes', f"{sc['id']}.mp4")
            want = round(sc['duration'] * FPS)
            if not os.path.exists(p):
                bad.append(f"{sc['id']}: missing")
                continue
            got = frames(p)
            if got != want:
                bad.append(f"{sc['id']}: {got} frames, expected {want}")
            f.write(f"file '{os.path.abspath(p)}'\n")
    if bad:
        raise SystemExit('cannot assemble:\n  ' + '\n  '.join(bad))
    out = os.path.join(BUILD, 'video.mp4')
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out])
    total = frames(out)
    print(f'wrote {out}: {total} frames = {total / FPS:.2f} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
