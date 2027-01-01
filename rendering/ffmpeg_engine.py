from __future__ import annotations

import hashlib
import io
import math
import random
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
    # Keep a useful output resolution without making the free hosting encode
    # unnecessarily large frames.
    if aspect.startswith("16:9"):
        return (1280, 720)
    if aspect.startswith("1:1"):
        return (720, 720)
    return (720, 1280)


def _font(size: int, bold: bool = False):
    candidates = (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else []) + [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _fit_text(text: str, font, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _grade(im: Image.Image, palette: str) -> Image.Image:
    grades = {
        "horror": (.55, 1.16, .84), "thriller": (.72, 1.15, .90),
        "fantasy": (1.12, 1.08, 1.00), "romance": (1.08, 1.02, 1.03),
        "scifi": (.94, 1.14, .94), "historical": (.82, 1.08, .96),
        "adventure": (1.08, 1.08, 1.00), "drama": (.94, 1.06, .97),
    }
    saturation, contrast, brightness = grades.get(palette, grades["drama"])
    im = ImageEnhance.Color(im).enhance(saturation)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    return ImageEnhance.Brightness(im).enhance(brightness)


def _crop(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    w, h = size
    ratio = max(w / im.width, h / im.height)
    im = im.resize((max(w, int(im.width * ratio)), max(h, int(im.height * ratio))), Image.Resampling.LANCZOS)
    left, top = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((left, top, left + w, top + h))


def _compose_scene(upload, work: Path, index: int, size: tuple[int, int],
                   palette: str, overlay: str, atmosphere: str, base_cache=None) -> Path:
    """Prepare one flattened cinematic still per scene; FFmpeg only animates/encodes it."""
    upload.seek(0)
    raw = upload.getvalue() if hasattr(upload, "getvalue") else upload.read()
    key = hashlib.sha1(raw + f"{size}:{palette}".encode()).hexdigest()
    base_path = work / f"base_{key[:12]}.jpg"
    if base_cache is not None and key in base_cache and base_cache[key].exists():
        base_path = base_cache[key]
    else:
        with Image.open(io.BytesIO(raw)) as source:
            original = source.convert("RGB")
        w, h = size
        # Fill the canvas with a soft, darkened version of the photo, then
        # place the complete original photo on top without cutting off faces.
        background = _crop(original, size).filter(ImageFilter.GaussianBlur(max(18, w // 24)))
        background = ImageEnhance.Brightness(background).enhance(0.58)
        background = Image.blend(background, Image.new("RGB", size, (8, 10, 18)), 0.20)
        foreground = _grade(original, palette)
        scale = min(w / foreground.width, h / foreground.height)
        new_size = (max(1, int(foreground.width * scale)), max(1, int(foreground.height * scale)))
        foreground = foreground.resize(new_size, Image.Resampling.LANCZOS)
        x = (w - new_size[0]) // 2
        y = (h - new_size[1]) // 2
        background.paste(foreground, (x, y))
        image = background
        image.save(base_path, quality=88, optimize=False)
        if base_cache is not None:
            base_cache[key] = base_path

    with Image.open(base_path) as source:
        frame = source.convert("RGBA")
    w, h = size
    draw = ImageDraw.Draw(frame, "RGBA")

    # Atmospheric details are baked into the still once, not composited on every frame.
    rng = random.Random(index + 41)
    if atmosphere == "fog":
        fog = Image.new("RGBA", size, (0, 0, 0, 0))
        fd = ImageDraw.Draw(fog, "RGBA")
        for _ in range(7):
            x, y = rng.randint(-w // 4, w), rng.randint(int(h * .35), h)
            rx, ry = rng.randint(w // 8, w // 3), rng.randint(max(15, h // 45), max(22, h // 18))
            fd.ellipse((x-rx, y-ry, x+rx, y+ry), fill=(205, 218, 235, 24))
        fog = fog.filter(ImageFilter.GaussianBlur(max(12, w // 35)))
        frame = Image.alpha_composite(frame, fog)
        draw = ImageDraw.Draw(frame, "RGBA")
    elif atmosphere in ("particles", "snow"):
        for _ in range(max(35, w * h // 18000)):
            x, y = rng.randrange(w), rng.randrange(h)
            r = rng.choice((1, 1, 2))
            draw.ellipse((x, y, x+r, y+r), fill=(255, 241, 211, rng.randint(55, 125)))
    elif atmosphere == "rain":
        for _ in range(max(45, w * h // 16000)):
            x, y = rng.randrange(w), rng.randrange(h)
            length = rng.randint(max(10, h // 90), max(16, h // 45))
            draw.line((x, y, x-length//5, y+length), fill=(185, 205, 225, 65), width=1)

    # No raster stripe gradient: keep the lower image clean and artifact-free.

    if overlay and overlay.strip():
        font = _font(max(25, w // 20), True)
        lines = _fit_text(overlay.strip(), font, int(w * .82), draw)[:3]
        boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
        line_h = max((b[3] - b[1] for b in boxes), default=font.size)
        gap = max(7, w // 110)
        block_h = len(lines) * line_h + max(0, len(lines)-1) * gap
        y = int(h * .77 - block_h / 2)
        pad_y = max(18, h // 45)
        draw.rounded_rectangle((int(w*.06), y-pad_y, int(w*.94), y+block_h+pad_y),
                               radius=max(14, w//40), fill=(5, 7, 13, 105))
        for line, box in zip(lines, boxes):
            tw = box[2] - box[0]
            x = (w - tw) // 2
            draw.text((x+3, y+3), line, font=font, fill=(0, 0, 0, 220),
                      stroke_width=2, stroke_fill=(0, 0, 0, 180))
            draw.text((x, y), line, font=font, fill=(255, 247, 228, 255),
                      stroke_width=1, stroke_fill=(35, 25, 24, 220))
            y += line_h + gap

    output = work / f"scene_{index:02d}.jpg"
    frame.convert("RGB").save(output, quality=88, optimize=False)
    return output


def _run(args):
    process = subprocess.run(args, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError((process.stderr or "Ошибка FFmpeg")[-3500:])


def _allocate_frames(storyboard: list[dict], total_frames: int) -> list[int]:
    weights = [max(.1, float(scene.get("seconds") or 1)) for scene in storyboard]
    raw = [total_frames * x / sum(weights) for x in weights]
    frames = [max(1, int(x)) for x in raw]
    while sum(frames) < total_frames:
        i = max(range(len(raw)), key=lambda j: raw[j] - frames[j])
        frames[i] += 1
    while sum(frames) > total_frames:
        choices = [i for i, x in enumerate(frames) if x > 1]
        if not choices:
            break
        i = min(choices, key=lambda j: raw[j] - frames[j])
        frames[i] -= 1
    return frames


def render_trailer(storyboard, uploaded_files, aspect: str, duration: int, fps: int,
                   title: str, soundtrack=None, progress_callback=None) -> str:
    ffmpeg = find_ffmpeg()
    if not uploaded_files:
        raise RuntimeError("Загрузите хотя бы одно изображение.")
    if not storyboard:
        raise RuntimeError("Сначала создайте раскадровку.")
    if duration < 1 or fps not in (24, 25, 30):
        raise RuntimeError("Проверьте длительность и частоту кадров.")

    width, height = target_size(aspect)
    size = (width, height)
    work = Path(tempfile.mkdtemp(prefix="book_trailer_"))
    lookup = {f"{i+1}. {file.name}": file for i, file in enumerate(uploaded_files)}
    frames_per_scene = _allocate_frames(storyboard, int(duration * fps))
    base_cache = {}
    scene_paths = []

    for i, (scene, frame_count) in enumerate(zip(storyboard, frames_per_scene)):
        ref = scene.get("reference", "")
        upload = lookup.get(ref, uploaded_files[min(i, len(uploaded_files)-1)])
        if progress_callback:
            progress_callback((i + 1) / (len(storyboard) + 2), f"Готовим сцену {i+1} из {len(storyboard)}")
        scene_paths.append(_compose_scene(
            upload, work, i, size, scene.get("palette", "drama"),
            scene.get("overlay", ""), scene.get("atmosphere", "none"), base_cache
        ))

    if progress_callback:
        progress_callback(.58, "Собираем видео и кинематографичные переходы")

    # One FFmpeg encoding pass for all scenes instead of encoding every scene
    # separately and then decoding/re-encoding them again for transitions.
    inputs = []
    filters = []
    for i, (path, scene, count) in enumerate(zip(scene_paths, storyboard, frames_per_scene)):
        seconds = count / fps
        inputs.extend(["-loop", "1", "-framerate", str(fps), "-t", f"{seconds:.6f}", "-i", str(path)])
        motion = scene.get("motion", "slow_push")
        # Very restrained movement prevents close crops on portraits and faces.
        zoom = {
            "slow_push": "min(zoom+0.00022,1.035)",
            "slow_pull": "max(1.025-on*0.00018,1.0)",
            "pan_left": "1.018",
            "pan_right": "1.018",
            "drift": "min(zoom+0.00012,1.02)",
        }.get(motion, "min(zoom+0.00022,1.035)")
        if motion == "pan_left":
            x = f"(iw-iw/zoom)*on/{max(1, count-1)}"
        elif motion == "pan_right":
            x = f"(iw-iw/zoom)*(1-on/{max(1, count-1)})"
        else:
            x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
        scene_seconds = count / fps
        transition = min(.32, max(.22, scene_seconds * .12))
        filters.append(
            f"[{i}:v]zoompan=z='{zoom}':x='{x}':y='{y}':d=1:"
            f"s={width}x{height}:fps={fps},fps={fps},"
            f"trim=end_frame={count},setsar=1,format=yuv420p,"
            f"setpts=PTS-STARTPTS,"
            f"fade=t=in:st=0:d={transition:.3f},"
            f"fade=t=out:st={max(0, scene_seconds-transition):.3f}:d={transition:.3f}[v{i}]"
        )

    final = work / "book_trailer.mp4"
    # xfade is unreliable on some Streamlit Cloud FFmpeg builds (it reports
    # an undefined 1/0 frame rate even after fps normalization). Short fades
    # to black keep scene changes cinematic while concat remains robust.
    concat_inputs = "".join(f"[v{i}]" for i in range(len(scene_paths)))
    filters.append(f"{concat_inputs}concat=n={len(scene_paths)}:v=1:a=0,format=yuv420p[outv]")
    _run([
        ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters),
        "-map", "[outv]", "-t", str(duration), "-r", str(fps), "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22",
        "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)
    ])

    output = final
    if progress_callback:
        progress_callback(.94 if soundtrack is not None else 1.0,
                          "Добавляем музыку" if soundtrack is not None else "Видео собрано")

    if soundtrack is not None:
        suffix = Path(getattr(soundtrack, "name", "soundtrack.mp3")).suffix.lower()
        if suffix not in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
            raise RuntimeError("Поддерживаются MP3, WAV, M4A, AAC и OGG.")
        audio = work / f"soundtrack{suffix}"
        soundtrack.seek(0)
        audio.write_bytes(soundtrack.getvalue())
        muxed = work / "book_trailer_with_audio.mp4"
        fade_start = max(0, duration - 1.4)
        af = f"volume=0.78,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.3f}:d=1.4"
        _run([
            ffmpeg, "-y", "-i", str(final), "-stream_loop", "-1", "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-t", str(duration),
            "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "128k",
            "-threads", "2", "-shortest", "-movflags", "+faststart", str(muxed)
        ])
        output = muxed

    if progress_callback:
        progress_callback(1.0, "Буктрейлер готов")
    return str(output)
