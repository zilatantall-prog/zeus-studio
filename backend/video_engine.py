import os, shutil, subprocess, uuid
from pathlib import Path
from backend.media_engine import download_media
from backend.voice_engine import generate_voice

STORAGE = Path(__file__).resolve().parent.parent / "storage"
EXPORTS_DIR = STORAGE / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

def _run(cmd, timeout=240):
    env = dict(os.environ); env["OMP_NUM_THREADS"] = "1"
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=timeout)

def _render_scene(scene, idx, tmp):
    audio = scene.get("audio")
    if not audio or not audio.get("filename"):
        narration = (scene.get("narration") or "").strip()
        if not narration:
            raise ValueError(f"Scène {idx}: narration vide")
        audio = generate_voice(narration); scene["audio"] = audio
    audio_path = STORAGE / "audio" / audio["filename"]
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio introuvable: {audio_path}")
    dur = float(audio.get("duration") or 5.0)
    if dur < 1.0: dur = 3.0

    out = tmp / f"scene_{idx:02d}.mp4"
    media = scene.get("media") or {}
    media_path = None
    downloaded = False
    if media.get("local_path"):
        media_path = Path(media["local_path"])
    elif media.get("url"):
        media_path = download_media(media, subfolder=f"tmp_{tmp.name}")
        downloaded = True

    common = ["-c:v","libx264","-preset","ultrafast","-threads","1","-crf","28","-pix_fmt","yuv420p",
              "-c:a","aac","-b:a","96k","-ac","1","-ar","44100","-t",f"{dur:.2f}","-shortest", str(out)]

    if media_path and media_path.exists() and media.get("type") == "video":
        cmd = ["ffmpeg","-y","-hide_banner","-loglevel","error",
               "-stream_loop","-1","-i",str(media_path),"-i",str(audio_path),
               "-filter_threads","1",
               "-vf","scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=25",
               "-map","0:v:0","-map","1:a:0"] + common
    elif media_path and media_path.exists():
        frames = max(25, int(25 * dur))
        cmd = ["ffmpeg","-y","-hide_banner","-loglevel","error",
               "-i",str(media_path),"-i",str(audio_path),
               "-filter_threads","1",
               "-vf",("scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
                      "zoompan=z='min(zoom+0.0006,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                      f"d={frames}:s=720x1280:fps=25"),
               "-map","0:v:0","-map","1:a:0"] + common
    else:
        cmd = ["ffmpeg","-y","-hide_banner","-loglevel","error",
               "-f","lavfi","-i",f"color=c=0x0f172a:s=720x1280:r=25:d={dur:.2f}",
               "-i",str(audio_path),"-filter_threads","1",
               "-map","0:v:0","-map","1:a:0"] + common

    _run(cmd)
    if downloaded and media_path and media_path.exists():
        media_path.unlink(missing_ok=True)
    return out, dur

def generate_video(scenes):
    if not scenes: raise ValueError("Aucune scène")
    job = uuid.uuid4().hex[:8]
    tmp = STORAGE / f"tmp_{job}"
    tmp.mkdir(parents=True, exist_ok=True)
    files, total = [], 0.0
    try:
        for i, s in enumerate(scenes, 1):
            p, d = _render_scene(s, i, tmp)
            files.append(p); total += d
        lst = tmp / "list.txt"
        lst.write_text("\n".join(f"file '{p.name}'" for p in files), encoding="utf-8")
        final = EXPORTS_DIR / f"zeus_{job}.mp4"
        _run(["ffmpeg","-y","-hide_banner","-loglevel","error",
              "-f","concat","-safe","0","-i",str(lst),"-c","copy",str(final)])
        return {"filename": final.name, "video_url": f"/exports/{final.name}",
                "scenes_count": len(files), "duration": round(total, 2)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
