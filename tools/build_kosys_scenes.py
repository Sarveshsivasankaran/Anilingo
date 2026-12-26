"""Fetch CC BY 4.0 KOSYS! episodes from Wikimedia Commons and slice study reels via PyAV."""

from __future__ import annotations

import hashlib
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import av

EPISODES = [
    {
        "name": "kosys-ep2.webm",
        "url": "https://upload.wikimedia.org/wikipedia/commons/3/31/%E3%80%90%E6%94%B9%E8%A8%82%E7%89%88%E3%80%91_%E3%81%93%E3%81%86%E3%81%97%E3%81%99%EF%BC%81_-2_%E3%80%8C%E3%82%84%E3%81%AF%E3%82%8A%E5%BC%8A%E7%A4%BE%E3%81%AE%E6%A5%AD%E5%8B%99%E3%82%B7%E3%82%B9%E3%83%86%E3%83%A0%E3%81%AF%E9%96%93%E9%81%95%E3%81%A3%E3%81%A6%E3%81%84%E3%82%8B%E3%80%8D_%28v1.1-8-gdee1231%29.webm",
        "sha1": "d455a73215664ceaa7933b11e135c5a38c7b85b4",
        "clips": [
            ("kosys-system-dept", 4.5, 12.8, 6.5),
        ],
    },
    {
        "name": "kosys-ep3-1.webm",
        "url": "https://upload.wikimedia.org/wikipedia/commons/1/1c/%E3%81%93%E3%81%86%E3%81%97%E3%81%99%EF%BC%81_-3.1%E3%80%8C%E3%82%BB%E3%82%AD%E3%83%A5%E3%83%AA%E3%83%86%E3%82%A3%E3%81%AB%E5%AE%8C%E7%92%A7%E3%82%92%E6%B1%82%E3%82%81%E3%82%8B%E3%81%AE%E3%81%AF%E9%96%93%E9%81%95%E3%81%A3%E3%81%A6%E3%81%84%E3%82%8B%E3%81%A0%E3%82%8D%E3%81%86%E3%81%8B%E3%80%8D%28Part1-4%29.webm",
        "sha1": "555240f79b07384c0b2b07a804493351b7e220a6",
        "clips": [
            ("kosys-digital-curse", 4.8, 19.2, 6.0),
            ("kosys-keep-quiet", 233.0, 19.0, 7.0),
        ],
    },
]


def download_verified(url: str, dest: Path, expected_sha1: str) -> None:
    if not url.startswith("https://"):
        raise ValueError("Source URL must use HTTPS.")
    req = Request(url, headers={"User-Agent": "Anilingo-Demo-Media/1.0 (licensed Wikimedia asset fetcher)"})
    sha = hashlib.sha1(usedforsecurity=False)
    with urlopen(req, timeout=180) as resp, dest.open("wb") as out:  # nosec B310
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            sha.update(chunk)
            out.write(chunk)
    if sha.hexdigest() != expected_sha1:
        raise ValueError(f"Checksum mismatch for {dest.name}: {sha.hexdigest()} != {expected_sha1}")


def slice_clip(src_path: Path, mp4_path: Path, webp_path: Path, start: float, duration: float, poster_offset: float) -> None:
    """Slice a WebM window into an H.264/AAC faststart MP4 and a WebP poster frame."""
    end = start + duration
    poster_at = start + poster_offset
    poster_saved = False

    with av.open(str(src_path)) as inp:
        in_video = inp.streams.video[0]
        in_audio = inp.streams.audio[0]
        in_video.thread_type = "AUTO"

        # Seek slightly before start so keyframe decoding is exact
        seek_sec = max(0.0, start - 3.0)
        inp.seek(int(seek_sec * av.time_base))

        src_w = in_video.codec_context.width
        src_h = in_video.codec_context.height
        out_w = 768
        out_h = int(round(src_h * out_w / src_w / 2) * 2)

        with av.open(str(mp4_path), mode="w", options={"movflags": "+faststart"}) as out:
            v_stream = out.add_stream("libx264", rate=24)
            v_stream.width = out_w
            v_stream.height = out_h
            v_stream.pix_fmt = "yuv420p"
            v_stream.options = {"crf": "23", "preset": "fast", "bf": "0"}

            a_rate = 44100
            a_stream = out.add_stream("aac", rate=a_rate)
            a_stream.layout = "stereo"
            a_stream.bit_rate = 128000

            resampler = av.audio.resampler.AudioResampler(format="fltp", layout="stereo", rate=a_rate)
            v_frame_idx = -1

            for packet in inp.demux(in_video, in_audio):
                if packet.dts is None:
                    continue
                if packet.pts is not None and float(packet.pts * packet.stream.time_base) > end + 1.5:
                    break
                for frame in packet.decode():
                    if frame.pts is None:
                        continue
                    t = float(frame.pts * packet.stream.time_base)
                    if t < start or t > end:
                        continue

                    if packet.stream.type == "video":
                        if not poster_saved and t >= poster_at:
                            img = frame.to_image().resize((640, int(round(src_h * 640 / src_w / 2) * 2)))
                            img.save(str(webp_path), format="WEBP", quality=82)
                            poster_saved = True
                        scaled = frame.reformat(width=out_w, height=out_h, format="yuv420p")
                        pts = round((t - start) * 24)
                        if pts <= v_frame_idx:
                            pts = v_frame_idx + 1
                        v_frame_idx = pts
                        scaled.pts = pts
                        scaled.time_base = Fraction(1, 24)
                        for p in v_stream.encode(scaled):
                            out.mux(p)
                    elif packet.stream.type == "audio":
                        for af in resampler.resample(frame):
                            af.pts = None
                            for p in a_stream.encode(af):
                                out.mux(p)

            for p in v_stream.encode(None):
                out.mux(p)
            for p in a_stream.encode(None):
                out.mux(p)


def main() -> None:
    assets = Path(__file__).resolve().parents[1] / "assets"
    assets.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for ep in EPISODES:
            src = tmp / ep["name"]
            print(f"Downloading {ep['name']}...", flush=True)
            download_verified(ep["url"], src, ep["sha1"])
            for clip_id, start, dur, poster_off in ep["clips"]:
                mp4_out = assets / f"{clip_id}.mp4"
                webp_out = assets / f"{clip_id}.webp"
                print(f"Slicing {clip_id} ({start}s +{dur}s)...", flush=True)
                slice_clip(src, mp4_out, webp_out, start, dur, poster_off)
                print(f"  wrote {mp4_out.name} ({mp4_out.stat().st_size // 1024} KB) and {webp_out.name}", flush=True)


if __name__ == "__main__":
    main()
