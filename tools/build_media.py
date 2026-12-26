"""Fetch the approved Creative Commons films and reproduce the practice reels."""
import hashlib
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import numpy as np
import pyopenjtalk

URL = (
    "https://upload.wikimedia.org/wikipedia/commons/8/84/"
    "Hiwa_Kouta_-_O_N%C4%93san_ni_Matta_Mimi-chan_%282019%29_"
    "%28without_audio_variant%29.webm"
)
EXPECTED = "d1f584c45e8a2bcc96d65d148ae384e05df106917928f20525532969bd2955f4"
PONKO_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/a/a8/"
    "Zokune_-_Tanuki_Musume_Ponko_%282022%29_%28without_audio_variant%29.webm"
)
PONKO_EXPECTED = "2518a31682b57094f2d7dd574dd3e25edd3a9dda12e9a5e4adf089014aa2c1fe"
FILMS = (
    (URL, EXPECTED, (
        ("morning", 21, "おはよう。元気？"),
        ("thanks", 69, "これ、どうぞ。"),
        ("together", 128, "一緒に行こう。"),
    )),
    (PONKO_URL, PONKO_EXPECTED, (
        ("surprise", 96, "えっ、何それ？"),
        ("wait", 127, "ちょっと待って！"),
    )),
)

def ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", *map(str, args)], check=True
    )

def main():
    assets = Path(__file__).resolve().parents[1] / "assets"
    assets.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        for url, expected, clips in FILMS:
            video = Path(tmp) / "source.webm"
            if not url.startswith("https://"):
                raise ValueError("Source URL must use HTTPS.")
            request = Request(url, headers={"User-Agent": "Anilingo-Demo-Media/1.0 (licensed Wikimedia asset fetcher)"})
            with urlopen(request, timeout=60) as response:  # nosec B310
                content = response.read(48 * 1024 * 1024)
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError("The source no longer matches the reviewed film; no reels generated.")
            video.write_bytes(content)
            for key, start, line in clips:
                samples, rate = pyopenjtalk.tts(line, speed=.89)
                audio = Path(tmp) / f"{key}.wav"
                with wave.open(str(audio), "wb") as out:
                    out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                    out.writeframes(np.clip(samples, -32767, 32767).astype("<i2").tobytes())
                clip = assets / f"{key}.mp4"
                ffmpeg(
                    "-ss", start, "-i", video, "-i", audio, "-t", 7, "-map", "0:v:0",
                    "-map", "1:a:0", "-vf", "scale=768:-2,fps=24",
                    "-af", "volume=3dB,alimiter=limit=0.85,adelay=950,apad",
                    "-c:v", "libx264", "-crf", 23, "-c:a", "aac", "-b:a", "96k",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", clip
                )
                ffmpeg("-ss", 1.2, "-i", clip, "-vf", "scale=640:-2",
                       "-frames:v", 1, "-y", assets / f"{key}.webp")

if __name__ == "__main__":
    main()
