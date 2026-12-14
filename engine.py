"""Video Editor by MEEM ONLINE ACADEMY — FFmpeg processing engine.

Real rendering engine: interval-based automatic transformation, effects
presets, timeline clips (trim/split/speed), text/subtitle burn-in, audio
mixing and multi-format export. Original files are never modified.

Copyright note: use only your own or properly licensed/authorized videos.
Visual effects do not remove copyright ownership or obligations.
"""
import json
import os
import re
import shutil
import subprocess
import sys

APP_NAME = "MEEM Cut"
BRAND = "MEEM ONLINE ACADEMY"
VERSION = "1.0.0"
COPYRIGHT_NOTE = ("Use only your own videos or videos you have permission/license to edit. "
                  "Effects change the visual presentation; they do not remove copyright "
                  "ownership or obligations.")

# ---------------------------------------------------------------- presets
# Each preset: category + list of ffmpeg video filters (intensity 0..1 scaled).
def _eq(b=0, c=1, s=1, g=1):
    return f"eq=brightness={b:.3f}:contrast={c:.3f}:saturation={s:.3f}:gamma={g:.3f}"

PRESETS = {
    # Cinematic
    "Cinematic Teal & Orange": ("Cinematic", lambda i: [_eq(0.01, 1 + .12*i, 1 + .15*i), f"colorbalance=rs={.08*i:.3f}:bs=-{.10*i:.3f}:rm={.05*i:.3f}:bm=-{.06*i:.3f}", "vignette=PI/5"]),
    "Cinematic Warm": ("Cinematic", lambda i: [_eq(.02*i, 1 + .08*i, 1 + .10*i), f"colortemperature=temperature={6500 - int(900*i)}", "vignette=PI/6"]),
    "Cinematic Cool": ("Cinematic", lambda i: [_eq(0, 1 + .10*i, 1 + .05*i), f"colortemperature=temperature={6500 + int(1100*i)}", "vignette=PI/6"]),
    "Film Grain": ("Cinematic", lambda i: [_eq(0, 1 + .06*i, 1 - .08*i), f"noise=alls={int(4 + 14*i)}:allf=t+u", "vignette=PI/5"]),
    "Vintage Film": ("Cinematic", lambda i: [_eq(.03*i, 1 - .05*i, 1 - .35*i, 1 + .05*i), f"noise=alls={int(3 + 8*i)}:allf=t", "vignette=PI/4"]),
    "Noir Black & White": ("Cinematic", lambda i: [f"hue=s={max(0, 1 - i):.2f}", _eq(0, 1 + .18*i, 1), "vignette=PI/4"]),
    # Documentary / Educational
    "Documentary Clean": ("Documentary", lambda i: [_eq(.01*i, 1 + .07*i, 1 + .06*i), f"unsharp=5:5:{.6*i:.2f}:5:5:0"]),
    "Educational Bright": ("Educational", lambda i: [_eq(.04*i, 1 + .05*i, 1 + .08*i, 1 + .03*i), f"unsharp=5:5:{.5*i:.2f}:5:5:0"]),
    "Lecture Soft": ("Educational", lambda i: [_eq(.02*i, 1 + .03*i, 1 + .04*i), f"gblur=sigma={.4*i:.2f}"]),
    # Social
    "Social Punch": ("Social Media", lambda i: [_eq(.02*i, 1 + .14*i, 1 + .28*i), f"unsharp=5:5:{.8*i:.2f}:5:5:0"]),
    "Social Glow": ("Social Media", lambda i: [_eq(.05*i, 1 + .04*i, 1 + .12*i, 1 + .04*i), f"gblur=sigma={.5*i:.2f}"]),
    "Vivid Colors": ("Social Media", lambda i: [_eq(0, 1 + .10*i, 1 + .45*i)]),
    # Corporate / Nature / Minimal
    "Corporate Pro": ("Corporate", lambda i: [_eq(.01*i, 1 + .06*i, 1 - .05*i), f"unsharp=5:5:{.5*i:.2f}:5:5:0"]),
    "Nature Fresh": ("Nature", lambda i: [_eq(.02*i, 1 + .08*i, 1 + .22*i), f"colorbalance=gs={.06*i:.3f}:gm={.04*i:.3f}"]),
    "Golden Hour": ("Nature", lambda i: [_eq(.03*i, 1 + .06*i, 1 + .18*i), f"colortemperature=temperature={6500 - int(1300*i)}", "vignette=PI/6"]),
    "Minimal Natural": ("Minimal", lambda i: [_eq(.01*i, 1 + .03*i, 1 + .03*i)]),
    "Soft Portrait": ("Minimal", lambda i: [_eq(.03*i, 1 - .02*i, 1 + .05*i, 1 + .03*i), f"gblur=sigma={.6*i:.2f}"]),
    # Motion / lens
    "Vignette Focus": ("Lens", lambda i: ["vignette=PI/4", _eq(0, 1 + .05*i, 1 + .05*i)]),
    "Sharpen Detail": ("Lens", lambda i: [f"unsharp=7:7:{1.2*i:.2f}:7:7:0", _eq(0, 1 + .04*i, 1)]),
    "Dream Blur": ("Lens", lambda i: [f"gblur=sigma={1.2*i:.2f}", _eq(.04*i, 1, 1 + .08*i)]),
    "High Contrast": ("Color Grading", lambda i: [_eq(-.02*i, 1 + .30*i, 1 + .10*i)]),
    "Faded Matte": ("Color Grading", lambda i: [_eq(.06*i, 1 - .18*i, 1 - .15*i, 1 + .06*i)]),
    "Warm Skin": ("Color Grading", lambda i: [_eq(.02*i, 1 + .04*i, 1 + .10*i), f"colorbalance=rs={.06*i:.3f}:rm={.04*i:.3f}"]),
    "Cool Mood": ("Color Grading", lambda i: [_eq(-.01*i, 1 + .08*i, 1 - .05*i), f"colortemperature=temperature={6500 + int(900*i)}"]),
    "None (Original Look)": ("Minimal", lambda i: []),
}

STYLES = {
    "Cinematic": ["Cinematic Teal & Orange", "Cinematic Warm", "Film Grain", "Cinematic Cool", "Vignette Focus", "Vintage Film"],
    "Documentary": ["Documentary Clean", "Minimal Natural", "Sharpen Detail", "Corporate Pro"],
    "Professional": ["Corporate Pro", "Documentary Clean", "Minimal Natural", "Soft Portrait"],
    "Creative": ["Social Punch", "Vivid Colors", "Golden Hour", "Dream Blur", "High Contrast", "Film Grain"],
    "Natural": ["Minimal Natural", "Nature Fresh", "Educational Bright", "Soft Portrait"],
    "Dynamic": ["Social Punch", "High Contrast", "Vivid Colors", "Cinematic Teal & Orange", "Sharpen Detail"],
    "Educational": ["Educational Bright", "Lecture Soft", "Documentary Clean", "Minimal Natural"],
}

ASPECTS = {"Original": None, "16:9 Landscape": (16, 9), "9:16 Vertical": (9, 16),
           "1:1 Square": (1, 1), "4:5 Portrait": (4, 5)}
RESOLUTIONS = {"480p": 480, "720p": 720, "1080p": 1080, "1440p": 1440, "2160p (4K)": 2160}
FORMATS = {"MP4 (H.264)": (".mp4", "libx264", "aac"), "MP4 (H.265)": (".mp4", "libx265", "aac"),
           "MOV": (".mov", "libx264", "aac"), "MKV": (".mkv", "libx264", "aac"),
           "WebM": (".webm", "libvpx-vp9", "libopus")}


def find_tool(name):
    """Bundled FFmpeg next to the EXE first, then PATH."""
    here = os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv else ""
    for base in (here, os.path.join(here, "ffmpeg"), os.getcwd()):
        cand = os.path.join(base, name + (".exe" if os.name == "nt" else ""))
        if base and os.path.isfile(cand):
            return cand
    return shutil.which(name) or name


def probe(path):
    out = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_format",
                          "-show_streams", "-of", "json", path],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(f"Could not read video: {out.stderr.strip()[:300]}")
    data = json.loads(out.stdout)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    fps = 30.0
    if v.get("avg_frame_rate") and "/" in v["avg_frame_rate"]:
        n, d = v["avg_frame_rate"].split("/")
        fps = float(n) / float(d) if float(d) else 30.0
    return {"duration": float(data["format"].get("duration", 0)),
            "width": int(v.get("width", 0)), "height": int(v.get("height", 0)),
            "fps": round(fps, 2), "vcodec": v.get("codec_name", ""),
            "has_audio": a is not None, "acodec": a.get("codec_name", "") if a else "",
            "size": int(data["format"].get("size", 0))}


def detect_scenes(path, threshold=0.4, limit=200):
    """Real scene-cut detection via FFmpeg scene score."""
    cmd = [find_tool("ffmpeg"), "-i", path, "-filter:v",
           f"select='gt(scene,{threshold})',metadata=print", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    times = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", out.stderr)]
    return sorted(set(round(t, 2) for t in times))[:limit]


def extract_thumbnail(path, out_png, at=1.0):
    r = subprocess.run([find_tool("ffmpeg"), "-y", "-ss", str(at), "-i", path,
                        "-frames:v", "1", "-vf", "scale=480:-2", out_png],
                       capture_output=True, text=True, timeout=60)
    return r.returncode == 0 and os.path.isfile(out_png)


def target_size(info, aspect, resolution):
    short = RESOLUTIONS.get(resolution, 720)
    if aspect and ASPECTS.get(aspect):
        aw, ah = ASPECTS[aspect]
        if aw >= ah:
            w, h = round(short * aw / ah), short
        else:
            w, h = short, round(short * ah / aw)
    else:
        w0, h0 = info["width"] or 1280, info["height"] or 720
        scale = short / min(w0, h0)
        if scale > 1 and resolution in ("480p", "720p"):
            scale = min(scale, 1.0)  # do not upscale small sources by default
        w, h = round(w0 * scale), round(h0 * scale)
    return max(2, w // 2 * 2), max(2, h // 2 * 2)


def _escape_drawtext(text):
    return (text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            .replace("%", "\\%").replace("\n", " "))


def _fontfile():
    for p in (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.isfile(p):
            return p.replace("\\", "/").replace(":", "\\:")
    return None


def plan_segments(clips, interval, style, intensity, transform=True):
    """Build the transformation plan: each clip split at the interval,
    rotating style presets + camera moves so no two neighbours repeat."""
    presets = STYLES.get(style, STYLES["Cinematic"])
    moves = ["zoom_in", "pan_right", "none", "zoom_out", "pan_left", "none"]
    segments, idx = [], 0
    for clip in clips:
        start, end = float(clip["start"]), float(clip["end"])
        speed = float(clip.get("speed", 1.0)) or 1.0
        t = start
        while t < end - 0.05:
            seg_end = min(end, t + interval) if transform else end
            if transform:
                preset = presets[idx % len(presets)]
                move = moves[idx % len(moves)]
            else:
                preset, move = clip.get("effect", "None (Original Look)"), "none"
            segments.append({"start": t, "end": seg_end, "speed": speed,
                             "preset": preset, "move": move,
                             "intensity": intensity})
            idx += 1
            t = seg_end
            if not transform:
                break
    return segments


def _segment_filters(seg, w, h, fps):
    dur = max(0.1, (seg["end"] - seg["start"]) / seg["speed"])
    chain = [f"trim=start={seg['start']:.3f}:end={seg['end']:.3f}",
             "setpts=(PTS-STARTPTS)/" + f"{seg['speed']:.3f}"]
    # cover-crop to target frame (keeps characters, no distortion)
    chain.append(f"scale={w}:{h}:force_original_aspect_ratio=increase")
    chain.append(f"crop={w}:{h}")
    move = seg.get("move", "none")
    if move != "none":
        z = 1.12
        chain.append(f"scale={int(w*z)//2*2}:{int(h*z)//2*2}")
        if move == "zoom_in":
            chain.append(f"crop={w}:{h}:x='(in_w-out_w)*min(1,t/{dur:.2f})':y='(in_h-out_h)/2'")
        elif move == "zoom_out":
            chain.append(f"crop={w}:{h}:x='(in_w-out_w)*(1-min(1,t/{dur:.2f}))':y='(in_h-out_h)/2'")
        elif move == "pan_right":
            chain.append(f"crop={w}:{h}:x='(in_w-out_w)*min(1,t/{dur:.2f})':y='(in_h-out_h)/2'")
        elif move == "pan_left":
            chain.append(f"crop={w}:{h}:x='(in_w-out_w)*(1-min(1,t/{dur:.2f}))':y='(in_h-out_h)/2'")
    preset = PRESETS.get(seg["preset"])
    if preset:
        chain += preset[1](seg.get("intensity", 0.6))
    chain.append(f"fps={fps}")
    chain.append("setsar=1")
    # gentle segment fades act as soft transitions
    if dur > 0.6:
        chain.append("fade=t=in:st=0:d=0.15")
        chain.append(f"fade=t=out:st={dur-0.15:.2f}:d=0.15")
    return ",".join(chain)


def build_command(src, dst, settings, info):
    """settings keys: clips, transform, interval, style, intensity, aspect,
    resolution, fps, format, bitrate_kbps, volume, music, music_volume,
    text, text_position, subtitle_file, fade_in, fade_out"""
    w, h = target_size(info, settings.get("aspect", "Original"),
                       settings.get("resolution", "720p"))
    fps = int(settings.get("fps", 30))
    segments = plan_segments(settings["clips"], float(settings.get("interval", 3)),
                             settings.get("style", "Cinematic"),
                             float(settings.get("intensity", 0.6)),
                             settings.get("transform", True))
    if not segments:
        raise ValueError("No clips to render.")
    ext, vcodec, acodec = FORMATS.get(settings.get("format", "MP4 (H.264)"),
                                      FORMATS["MP4 (H.264)"])
    if not dst.lower().endswith(ext):
        dst += ext
    inputs = ["-i", src]
    music = settings.get("music")
    if music and os.path.isfile(music):
        inputs += ["-stream_loop", "-1", "-i", music]
    else:
        music = None

    fc, vlabels, alabels = [], [], []
    n = len(segments)
    fc.append(f"[0:v]split={n}" + "".join(f"[vs{i}]" for i in range(n)))
    if info["has_audio"]:
        fc.append(f"[0:a]asplit={n}" + "".join(f"[as{i}]" for i in range(n)))
    total_dur = 0.0
    for i, seg in enumerate(segments):
        fc.append(f"[vs{i}]{_segment_filters(seg, w, h, fps)}[v{i}]")
        vlabels.append(f"[v{i}]")
        dur = (seg["end"] - seg["start"]) / seg["speed"]
        total_dur += dur
        if info["has_audio"]:
            tempo = seg["speed"]
            chain = (f"atrim=start={seg['start']:.3f}:end={seg['end']:.3f},"
                     f"asetpts=PTS-STARTPTS,atempo={tempo:.3f},"
                     f"aresample=48000")
            fc.append(f"[as{i}]{chain}[a{i}]")
            alabels.append(f"[a{i}]")
    fc.append("".join(vlabels) + f"concat=n={n}:v=1:a=0[vcat]")
    last_v = "[vcat]"
    # text overlay
    text = (settings.get("text") or "").strip()
    if text:
        font = _fontfile()
        pos = settings.get("text_position", "Bottom")
        y = {"Top": "40", "Center": "(h-text_h)/2"}.get(pos, "h-text_h-50")
        dt = (f"drawtext=text='{_escape_drawtext(text)}':fontsize={max(24, h//18)}:"
              f"fontcolor=white:borderw=2:bordercolor=black@0.7:"
              f"box=1:boxcolor=black@0.35:boxborderw=12:x=(w-text_w)/2:y={y}")
        if font:
            dt += f":fontfile='{font}'"
        fc.append(f"{last_v}{dt}[vtext]")
        last_v = "[vtext]"
    # subtitle burn-in (SRT/VTT)
    sub = settings.get("subtitle_file")
    if sub and os.path.isfile(sub):
        sub_esc = os.path.abspath(sub).replace("\\", "/").replace(":", "\\:")
        fc.append(f"{last_v}subtitles='{sub_esc}'[vsub]")
        last_v = "[vsub]"
    fc.append(f"{last_v}format=yuv420p[vout]")

    # audio chain
    if info["has_audio"]:
        fc.append("".join(alabels) + f"concat=n={n}:v=0:a=1[acat]")
        achain = f"volume={float(settings.get('volume', 1.0)):.2f}"
        if settings.get("normalize"):
            achain += ",loudnorm=I=-16:TP=-1.5:LRA=11"
        if settings.get("noise_reduce"):
            achain += ",afftdn=nf=-25"
        fi, fo = float(settings.get("fade_in", 0)), float(settings.get("fade_out", 0))
        if fi > 0:
            achain += f",afade=t=in:st=0:d={fi}"
        if fo > 0 and total_dur > fo:
            achain += f",afade=t=out:st={total_dur-fo:.2f}:d={fo}"
        fc.append(f"[acat]{achain}[amain]")
        last_a = "[amain]"
    else:
        fc.append(f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                  f"atrim=0:{total_dur:.2f}[amain]")
        last_a = "[amain]"
    if music:
        mv = float(settings.get("music_volume", 0.25))
        fc.append(f"[1:a]atrim=0:{total_dur:.2f},asetpts=PTS-STARTPTS,"
                  f"volume={mv:.2f},aresample=48000[bgm]")
        fc.append(f"{last_a}[bgm]amix=inputs=2:duration=first:dropout_transition=0[aout]")
    else:
        fc.append(f"{last_a}anull[aout]")

    cmd = [find_tool("ffmpeg"), "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
        "-c:v", vcodec, "-r", str(fps)]
    if vcodec in ("libx264", "libx265"):
        cmd += ["-preset", "medium", "-crf", "20"]
        if vcodec == "libx265":
            cmd += ["-tag:v", "hvc1"]
    elif vcodec == "libvpx-vp9":
        cmd += ["-b:v", "0", "-crf", "30"]
    br = int(settings.get("bitrate_kbps", 0))
    if br > 0 and vcodec != "libvpx-vp9":
        cmd += ["-b:v", f"{br}k", "-maxrate", f"{br}k", "-bufsize", f"{br*2}k"]
    cmd += ["-c:a", acodec, "-b:a", "192k", "-movflags", "+faststart",
            "-progress", "pipe:1", "-nostats", dst]
    return cmd, dst, total_dur, segments


def render(src, dst, settings, progress=None, cancel_flag=None):
    """Render with progress callback percent 0..100. Returns output path."""
    info = probe(src)
    cmd, dst, total_dur, segments = build_command(src, dst, settings, info)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    err_lines = []
    import threading
    def drain():
        for line in proc.stderr:
            err_lines.append(line.rstrip())
    t = threading.Thread(target=drain, daemon=True)
    t.start()
    for line in proc.stdout:
        if cancel_flag is not None and cancel_flag():
            proc.terminate()
            raise RuntimeError("Export cancelled.")
        m = re.match(r"out_time_ms=(\d+)", line.strip())
        if m and progress and total_dur > 0:
            pct = min(99, int(int(m.group(1)) / 1e6 / total_dur * 100))
            progress(pct)
    proc.wait()
    t.join(timeout=2)
    if proc.returncode != 0:
        tail = "\n".join(err_lines[-12:])
        raise RuntimeError(f"FFmpeg export failed:\n{tail}")
    if progress:
        progress(100)
    return dst


def extract_audio(src, dst_mp3):
    r = subprocess.run([find_tool("ffmpeg"), "-y", "-i", src, "-vn",
                        "-c:a", "libmp3lame", "-b:a", "192k", dst_mp3],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-400:])
    return dst_mp3
