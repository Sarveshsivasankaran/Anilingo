"""Rebuild the CC BY 4.0 KOSYS! excerpt with its original Japanese audio."""
import hashlib
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

URL = "https://upload.wikimedia.org/wikipedia/commons/3/31/%E3%80%90%E6%94%B9%E8%A8%82%E7%89%88%E3%80%91_%E3%81%93%E3%81%86%E3%81%97%E3%81%99%EF%BC%81_-2_%E3%80%8C%E3%82%84%E3%81%AF%E3%82%8A%E5%BC%8A%E7%A4%BE%E3%81%AE%E6%A5%AD%E5%8B%99%E3%82%B7%E3%82%B9%E3%83%86%E3%83%A0%E3%81%AF%E9%96%93%E9%81%95%E3%81%A3%E3%81%A6%E3%81%84%E3%82%8B%E3%80%8D_%28v1.1-8-gdee1231%29.webm"
SHA256 = "9a66638d2c92a43f792147d444d6e10a7ecc64f4bc929928d1e94b4ad1e4a574"
START, DURATION = "190.35", "8.9"

def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *map(str,args)], check=True)

def main():
    assets = Path(__file__).resolve().parents[1] / "assets"
    assets.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "source.webm"
        if not URL.startswith("https://"):
            raise ValueError("Source URL must use HTTPS.")
        req = Request(URL, headers={"User-Agent":"Anilingo-Demo-Media/1.0 (licensed Wikimedia asset fetcher)"})
        with urlopen(req, timeout=120) as response:  # nosec B310
            payload = response.read(110 * 1024 * 1024)
        if hashlib.sha256(payload).hexdigest() != SHA256:
            raise ValueError("The source does not match the reviewed edition.")
        source.write_bytes(payload)
        clip = assets / "kosys-greeting.mp4"
        ffmpeg("-ss", START, "-i", source, "-t", DURATION, "-map", "0:v:0", "-map", "0:a:0",
               "-vf", "scale=768:-2,fps=24", "-c:v", "libx264", "-crf", 22, "-c:a", "aac",
               "-b:a", "128k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", clip)
        ffmpeg("-ss", 2.6, "-i", clip, "-vf", "scale=640:-2",
               "-frames:v", 1, "-y", assets / "kosys-greeting.webp")

if __name__ == "__main__":
    main()
