"""Assemble a long-form 16:9 video for one era from the episode specs.

python3 build_long.py "Bắc thuộc" out/long_bac_thuoc.mp4

Each episode's beats (without hook / next teaser) are rendered as a 16:9 segment.
The camera of each segment starts where the previous episode's last beat ended,
so the segments run on as one continuous map journey. One music bed covers it all.
"""
import json, os, sys, subprocess
import engine

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

def main(era, out):
    plan = json.load(open(os.path.join(ROOT, "plan.json")))["episodes"]
    slugs = [e["slug"] for e in plan if e["era"] == era]
    specs = []
    for s in slugs:
        p = os.path.join(HERE, "specs", s[:3] + ".json")
        if not os.path.exists(p):
            sys.exit(f"missing spec for {s}: this era is not finished yet")
        specs.append(json.load(open(p)))
    work = os.path.splitext(out)[0] + "_segs"
    os.makedirs(work, exist_ok=True)
    parts, cuts, t = [], [], 0.0
    prev_cam = None
    for sp in specs:
        sp = dict(sp)
        if prev_cam: sp["start_cam"] = prev_cam
        seg = os.path.join(work, sp["slug"] + ".mp4")
        d = engine.render(sp, "long", seg)
        parts.append(seg); cuts.append(t); t += d
        prev_cam = sp["beats"][-1]["cam"]
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    silent = os.path.join(work, "silent.mp4")
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    wav = os.path.join(work, "music.wav")
    engine.music(t, wav, seed=7, cuts=cuts[1:])
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out])
    print("long video", out, round(t, 1), "s; chapters:")
    for c, sp in zip(cuts, specs):
        print(f"{int(c // 60)}:{int(c % 60):02d} {sp.get('title_vi', sp['slug'])}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
