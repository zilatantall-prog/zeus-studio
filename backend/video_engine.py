import os
import shutil
import subprocess
import uuid
from pathlib import Path

from backend.media_engine import download_media
from backend.voice_engine import generate_voice

STORAGE = Path(__file__).resolve().parent.parent / "storage"
EXPORTS_DIR = STORAGE / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _run_ffmpeg(cmd, timeout=180):
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "1"
    subprocess.run(
        cmd,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        timeout=timeout,
    )


def _render_scene(scene, index, tmp_dir):
    audio_info = scene.get("audio")
    if not audio_info or not audio_info.get("filename"):
        narration = scene.get("narration") or ""
        if narration.strip():
            audio_info = generate_voice(narration)
            scene["audio"] = audio_info
        else:
            raise ValueError(f"Scène {index} sans narration ni audio")

    audio_path = STORAGE / "audio" / audio_info["filename"]
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio introuvable : {audio_path}")

    dur = float(audio_info.get("duration") or 5.0)
    if dur < 1.0:
        dur = 3.0

    out_path = tmp_dir / f"scene_{index:02d}.mp4"
    media = scene.get("media")
    media_path = None
    downloaded = False

    common_out = [
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-threads", "1",
        "-crf", "28",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "96k",
        "-ac", "1",
        "-ar", "44100",
        "-shortest",
        str(out_path),
    ]

    if media and media.get("local_path"):
        media_path = Path(media["local_path"])
    elif media and media.get("url"):
        media_path = download_media(media, subfolder=f"tmp_{tmp_dir.name}")
        downloaded = True

        if media.get("type") == "video":
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(media_path),
                "-i", str(audio_path),
                "-t", f"{dur:.2f}",
                "-filter_threads", "1",
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=25",
                "-map", "0:v:0", "-map", "1:a:0",
            ] + common_out
        else:
            frames = max(25, int(25 * dur))
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(media_path),
                "-i", str(audio_path),
                "-t", f"{dur:.2f}",
                "-filter_threads", "1",
                "-vf", (
                    "scale=720:1280:force_original_aspect_ratio=increase,"
                    "crop=720:1280,"
                    f"zoompan=z='min(zoom+0.0006,1.12)':"
                    "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s=720x1280:fps=25"
                ),
                "-map", "0:v:0", "-map", "1:a:0",
            ] + common_out
    else:
        # Fond sombre si aucun média trouvé
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi",
            "-i", f"color=c=0x0f172a:s=720x1280:r=25:d={dur:.2f}",
            "-i", str(audio_path),
            "-t", f"{dur:.2f}",
            "-filter_threads", "1",
            "-map", "0:v:0", "-map", "1:a:0",
        ] + common_out

    _run_ffmpeg(cmd)

    if downloaded and media_path and media_path.exists():
        try:
            media_path.unlink()
        except Exception:
            pass

    return out_path, dur


def generate_video(scenes):
    if not scenes:
        raise ValueError("Aucune scène à assembler")

    job_id = uuid.uuid4().hex[:8]
    tmp_dir = STORAGE / f"tmp_{job_id}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    scene_files = []
    total_dur = 0.0

    try:
        for i, scene in enumerate(scenes, start=1):
            out_path, dur = _render_scene(scene, i, tmp_dir)
            scene_files.append(out_path)
            total_dur += dur

        list_file = tmp_dir / "list.txt"
        list_file.write_text(
            "\n".join(f"file '{p.name}'" for p in scene_files),
            encoding="utf-8",
        )

        final_name = f"zeus_{job_id}.mp4"
        final_path = EXPORTS_DIR / final_name

        concat_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            str(final_path),
        ]
        _run_ffmpeg(concat_cmd)

        return {
            "filename": final_name,
            "video_url": f"/exports/{final_name}",
            "scenes_count": len(scene_files),
            "duration": round(total_dur, 2),
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
