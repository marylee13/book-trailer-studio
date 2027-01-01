from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("FFmpeg не найден. Установите FFmpeg и добавьте его в PATH.")
    return exe


def target_size(aspect: str) -> tuple[int, int]:
    if aspect.startswith("16:9"):
        return (1280, 720)
    if aspect.startswith("1:1"):
        return (1080, 1080)
    return (720, 1280)


def _font(size: int):
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_text(text: str, font, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _prepare_image(upload, path: Path, size: tuple[int, int], palette: str, overlay: str):
    upload.seek(0)
    with Image.open(upload) as source:
        im = source.convert("RGB")
    w, h = size
    ratio = max(w / im.width, h / im.height)
    nw, nh = max(w, int(im.width * ratio)), max(h, int(im.height * ratio))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    im = im.crop((left, top, left + w, top + h))

    if palette in ("horror", "thriller"):
        im = ImageEnhance.Color(im).enhance(.58 if palette == "horror" else .72)
        im = ImageEnhance.Contrast(im).enhance(1.16)
        im = ImageEnhance.Brightness(im).enhance(.91)
    elif palette == "fantasy":
        im = ImageEnhance.Color(im).enhance(1.10)
        im = ImageEnhance.Contrast(im).enhance(1.05)
    elif palette == "romance":
        im = ImageEnhance.Color(im).enhance(1.07)
        im = ImageEnhance.Brightness(im).enhance(1.04)
    elif palette == "scifi":
        im = ImageEnhance.Color(im).enhance(1.18)
        im = ImageEnhance.Contrast(im).enhance(1.12)
    elif palette == "historical":
        im = ImageEnhance.Color(im).enhance(.82)
        im = ImageEnhance.Contrast(im).enhance(1.08)
    elif palette == "adventure":
        im = ImageEnhance.Color(im).enhance(1.12)
        im = ImageEnhance.Contrast(im).enhance(1.08)

    if overlay.strip():
        # Draw on RGBA and composite back to RGB: RGBA fills are invalid on RGB images.
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        font = _font(max(22, w // 24))
        lines = _fit_text(overlay.strip(), font, int(w * .82), draw)
        line_heights = [draw.textbbox((0, 0), line, font=font)[3] for line in lines]
        line_gap = max(6, w // 100)
        block_h = sum(line_heights) + line_gap * (len(lines) - 1)
        y = int(h * .80 - block_h / 2)
        for line, line_h in zip(lines, line_heights):
            box = draw.textbbox((0, 0), line, font=font)
            line_w = box[2] - box[0]
            x = (w - line_w) // 2
            draw.text((x, y), line, font=font, fill=(255, 255, 255, 255),
                      stroke_width=1, stroke_fill=(0, 0, 0, 180))
            y += line_h + line_gap
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        band_top = max(0, int(h * .68))
        for yy in range(band_top, h):
            alpha = int(95 * (yy - band_top) / max(1, h - band_top))
            sd.line((0, yy, w, yy), fill=(0, 0, 0, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), shade)
        im = Image.alpha_composite(im, layer).convert("RGB")

    im.save(path, quality=94)


def _make_atmosphere(path: Path, size: tuple[int, int], atmosphere: str, seed: int):
    """Create a lightweight transparent atmospheric layer without external assets."""
    import random

    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    rng = random.Random(seed)
    if atmosphere == "fog":
        for _ in range(10):
            x = rng.randint(-w // 3, w)
            y = rng.randint(int(h * .25), h)
            rx = rng.randint(w // 8, w // 3)
            ry = rng.randint(max(12, h // 45), max(20, h // 18))
            draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(220, 228, 238, 18))
        layer = layer.filter(ImageFilter.GaussianBlur(max(12, w // 35)))
    elif atmosphere in ("particles", "snow"):
        count = max(45, w * h // 12000)
        for _ in range(count):
            x, y = rng.randrange(w), rng.randrange(h)
            radius = rng.choice((1, 1, 2, 3))
            alpha = rng.randint(35, 115)
            draw.ellipse((x, y, x + radius, y + radius), fill=(235, 239, 255, alpha))
    elif atmosphere == "rain":
        for _ in range(max(80, w * h // 9000)):
            x, y = rng.randrange(w), rng.randrange(h)
            length = rng.randint(max(8, h // 90), max(15, h // 35))
            draw.line((x, y, x - length // 5, y + length),
                      fill=(190, 210, 230, rng.randint(35, 85)), width=max(1, w // 900))
    layer.save(path)


def _run(args):
    process = subprocess.run(args, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError((process.stderr or "Ошибка FFmpeg")[-3500:])


def _allocate_frames(storyboard: list[dict], total_frames: int) -> list[int]:
    weights = [max(0.1, float(scene.get("seconds") or 1)) for scene in storyboard]
    weight_sum = sum(weights)
    raw = [total_frames * weight / weight_sum for weight in weights]
    frames = [max(1, int(value)) for value in raw]
    while sum(frames) < total_frames:
        index = max(range(len(raw)), key=lambda i: raw[i] - frames[i])
        frames[index] += 1
    while sum(frames) > total_frames:
        candidates = [i for i, value in enumerate(frames) if value > 1]
        if not candidates:
            break
        index = min(candidates, key=lambda i: raw[i] - frames[i])
        frames[index] -= 1
    return frames


def render_trailer(storyboard, uploaded_files, aspect: str, duration: int, fps: int, title: str, soundtrack=None) -> str:
    ffmpeg = find_ffmpeg()
    if not uploaded_files:
        raise RuntimeError("Загрузите хотя бы одно изображение.")
    if not storyboard:
        raise RuntimeError("Сначала создайте раскадровку.")
    if duration < 1 or fps not in (24, 25, 30):
        raise RuntimeError("Проверьте длительность и частоту кадров.")

    width, height = target_size(aspect)
    work = Path(tempfile.mkdtemp(prefix="book_trailer_"))
    lookup = {f"{i + 1}. {file.name}": file for i, file in enumerate(uploaded_files)}
    frames_per_scene = _allocate_frames(storyboard, int(duration * fps))
    clips: list[Path] = []

    for i, (scene, frame_count) in enumerate(zip(storyboard, frames_per_scene)):
        ref = scene.get("reference", "")
        upload = lookup.get(ref, uploaded_files[min(i, len(uploaded_files) - 1)])
        still = work / f"still_{i:02d}.jpg"
        clip = work / f"scene_{i:02d}.mp4"
        atmosphere_path = work / f"atmosphere_{i:02d}.png"
        _prepare_image(upload, still, (width, height), scene.get("palette", "drama"), scene.get("overlay", ""))

        motion = scene.get("motion", "slow_push")
        zoom = {
            "slow_push": "min(zoom+0.0007,1.10)",
            "slow_pull": "max(1.10-on*0.0007,1.0)",
            "pan_left": "1.07",
            "pan_right": "1.07",
            "drift": "min(zoom+0.0002,1.025)",
        }.get(motion, "min(zoom+0.0007,1.10)")
        x_expr = "iw/2-(iw/zoom/2)"
        if motion == "pan_left":
            x_expr = f"(iw-iw/zoom)*on/{max(1, frame_count - 1)}"
        elif motion == "pan_right":
            x_expr = f"(iw-iw/zoom)*(1-on/{max(1, frame_count - 1)})"
        y_expr = "ih/2-(ih/zoom/2)"

        atmosphere = scene.get("atmosphere", "none")
        scene_seconds = frame_count / fps
        fade_out = max(0, scene_seconds - 0.35)
        vf = (
            f"zoompan=z='{zoom}':x='{x_expr}':y='{y_expr}':d=1:s={width}x{height}:fps={fps},"
            f"fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out:.3f}:d=0.35,"
            "vignette=PI/5,format=yuv420p"
        )
        if atmosphere in ("fog", "particles", "snow", "rain"):
            _make_atmosphere(atmosphere_path, (width, height), atmosphere, i + 41)
            filter_complex = f"[0:v]{vf}[base];[base][1:v]overlay=x='sin(t*0.35)*18':y='cos(t*0.25)*12':format=auto,format=yuv420p[out]"
            command = [ffmpeg, "-y", "-loop", "1", "-framerate", str(fps), "-i", str(still),
                       "-loop", "1", "-framerate", str(fps), "-i", str(atmosphere_path),
                       "-filter_complex", filter_complex, "-map", "[out]", "-frames:v", str(frame_count),
                       "-r", str(fps), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                       "-pix_fmt", "yuv420p", str(clip)]
        else:
            command = [ffmpeg, "-y", "-loop", "1", "-framerate", str(fps), "-i", str(still),
                       "-vf", vf, "-frames:v", str(frame_count), "-r", str(fps), "-an",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(clip)]
        _run(command)
        clips.append(clip)

    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{clip.as_posix()}'\n" for clip in clips), encoding="utf-8")
    output = work / "book_trailer.mp4"
    _run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
          "-r", str(fps), "-movflags", "+faststart", str(output)])

    if soundtrack is not None:
        suffix = Path(getattr(soundtrack, "name", "soundtrack.mp3")).suffix.lower()
        if suffix not in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
            raise RuntimeError("Поддерживаются аудиофайлы MP3, WAV, M4A, AAC и OGG.")
        audio_path = work / f"soundtrack{suffix}"
        soundtrack.seek(0)
        audio_path.write_bytes(soundtrack.getvalue())
        muxed = work / "book_trailer_with_audio.mp4"
        fade_start = max(0, duration - 1.2)
        audio_filter = f"volume=0.82,afade=t=in:st=0:d=0.8,afade=t=out:st={fade_start:.3f}:d=1.2"
        _run([ffmpeg, "-y", "-i", str(output), "-stream_loop", "-1", "-i", str(audio_path),
              "-map", "0:v:0", "-map", "1:a:0", "-t", str(duration), "-c:v", "copy",
              "-af", audio_filter, "-c:a", "aac", "-b:a", "192k", "-shortest",
              "-movflags", "+faststart", str(muxed)])
        output = muxed
    return str(output)
