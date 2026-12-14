"""MEEM Cut engine tests — real FFmpeg renders on a generated clip."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine

PASS = 0

def check(name, cond):
    global PASS
    assert cond, f"FAIL: {name}"
    PASS += 1
    print(f"PASS {name}")

def main():
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "src.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=8",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=8",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", src], check=True)
    info = engine.probe(src)
    check("probe duration", 7.5 < info["duration"] < 8.5)
    check("probe size", info["width"] == 640 and info["height"] == 360)
    check("probe audio", info["has_audio"])
    check("presets >= 20", len(engine.PRESETS) >= 20)
    segs = engine.plan_segments([{"start": 0, "end": 8, "speed": 1}], 2, "Cinematic", 0.65, True)
    check("interval 2s -> 4 segments", len(segs) == 4)
    check("effects rotate", len({s["preset"] for s in segs}) > 1)
    segs5 = engine.plan_segments([{"start": 0, "end": 8, "speed": 1}], 5, "Dynamic", 0.65, True)
    check("interval 5s -> 2 segments", len(segs5) == 2)
    check("scene detect runs", isinstance(engine.detect_scenes(src), list))
    thumb = os.path.join(tmp, "t.png")
    check("thumbnail", engine.extract_thumbnail(src, thumb) and os.path.getsize(thumb) > 0)

    base = dict(clips=[{"start": 0, "end": 8, "speed": 1.0}], transform=True,
                interval=3, style="Cinematic", intensity=0.65,
                aspect="9:16 Vertical", resolution="720p", fps=30,
                format="MP4 (H.264)", volume=0.8, text="MEEM Cut")
    out = engine.render(src, os.path.join(tmp, "vertical.mp4"), base)
    oi = engine.probe(out)
    check("transform vertical 720x1280", (oi["width"], oi["height"]) == (720, 1280))
    check("transform duration kept", 7.5 < oi["duration"] < 8.6)
    check("transform audio kept", oi["has_audio"])

    s2 = dict(base, transform=False, aspect="16:9 Landscape",
              clips=[{"start": 1, "end": 4, "speed": 1.5,
                      "effect": "Social Punch"},
                     {"start": 5, "end": 8, "speed": 1.0,
                      "effect": "Film Grain"}], text="")
    out2 = engine.render(src, os.path.join(tmp, "clips.mp4"), s2)
    oi2 = engine.probe(out2)
    check("timeline clips+speed duration ~5s", 4.4 < oi2["duration"] < 5.6)

    srt = os.path.join(tmp, "sub.srt")
    open(srt, "w", encoding="utf-8").write(
        "1\n00:00:00,500 --> 00:00:03,000\nHello MEEM Cut\n")
    s3 = dict(base, transform=False, aspect="Original", resolution="480p",
              subtitle_file=srt, text="")
    out3 = engine.render(src, os.path.join(tmp, "sub.mp4"), s3)
    check("subtitle burn-in renders", os.path.getsize(out3) > 10000)

    mp3 = engine.extract_audio(src, os.path.join(tmp, "a.mp3"))
    check("extract audio", os.path.getsize(mp3) > 1000)
    print(f"\nALL {PASS} TESTS PASS")

if __name__ == "__main__":
    main()
