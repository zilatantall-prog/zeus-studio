import asyncio
import subprocess
import uuid
from pathlib import Path

import edge_tts

STORAGE = Path(__file__).resolve().parent.parent / "storage"
AUDIO_DIR = STORAGE / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_VOICE = "fr-FR-HenriNeural"


def _probe_duration(path: Path):
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
        return round(float(out), 2)
    except Exception:
        return None


async def _synthesize(text: str, voice: str, out_path: Path):
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(out_path))


def generate_voice(text: str, voice: str = DEFAULT_VOICE):
    """Génère un fichier MP3 français à partir d'un texte."""
    clean = " ".join(text.strip().split())
    if not clean:
        raise ValueError("Texte vide pour la voix off")

    filename = f"voice_{uuid.uuid4().hex[:10]}.mp3"
    out_path = AUDIO_DIR / filename

    asyncio.run(_synthesize(clean, voice, out_path))
    duration = _probe_duration(out_path)

    return {
        "filename": filename,
        "audio_url": f"/audio/{filename}",
        "duration": duration,
        "voice": voice,
    }
