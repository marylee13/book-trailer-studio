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
    for candidate in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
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


def _prepare_image(upload, path: Path, size: tuple[int, int], palette: str, overlay: str):
    upload.seek(0)
    with Image.open(upload) as source:
        im = source.convert("RGB")
    w, h = size
    ratio = max(w / im.width, h / im.height)
    im = im.resize((max(w, int(im.width * ratio)), max(h, int(im.height * ratio))), Image.Resampling.LANCZOS)
    left, top = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((left, top, left + w, top + h))
    grades = {
        "horror": (.48, 1.22, .82), "thriller": (.66, 1.22, .88),
        "fantasy": (1.18, 1.10, 1.00), "romance": (1.10, 1.03, 1.04),
        "scifi": (.92, 1.20, .92), "historical": (.78, 1.12, .96),
        "adventure": (1.12, 1.12, 1.00), "drama": (.92, 1.10, .97),
    }
    saturation, contrast, brightness = grades.get(palette, grades["drama"])
    im = ImageEnhance.Color(im).enhance(saturation)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(brightness)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((-w*.22, -h*.16, w*1.22, h*1.16), fill=175)
    mask = mask.filter(ImageFilter.GaussianBlur(max(30, w//12)))
    dark = Image.new("RGB", (w, h), (5, 7, 12))
    im = Image.composite(im, dark, Image.eval(mask, lambda p: 255-p))
    if overlay.strip():
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        font = _font(max(26, w // 21))
        lines = _fit_text(overlay.strip(), font, int(w*.82), draw)
        heights = [draw.textbbox((0, 0), line, font=font)[3] for line in lines]
        gap = max(8, w//110)
        y = int(h*.77 - (sum(heights)+gap*(len(lines)-1))/2)
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        sd.rectangle((0, int(h*.65), w, h), fill=(0, 0, 0, 82))
        im = Image.alpha_composite(im.convert("RGBA"), shade)
        for line, line_h in zip(lines, heights):
            box = draw.textbbox((0, 0), line, font=font)
            x = (w-(box[2]-box[0]))//2
            draw.text((x+2, y+3), line, font=font, fill=(0, 0, 0, 190), stroke_width=3, stroke_fill=(0, 0, 0, 150))
            draw.text((x, y), line, font=font, fill=(255, 249, 235, 255), stroke_width=1, stroke_fill=(30, 20, 15, 180))
            y += line_h + gap
        im = Image.alpha_composite(im, layer).convert("RGB")
    im.save(path, quality=95)


def _make_atmosphere(path: Path, size: tuple[int, int], atmosphere: str, seed: int):
    import random
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    rng = random.Random(seed)
    if atmosphere == "fog":
        for _ in range(16):
            x, y = rng.randint(-w//3, w), rng.randint(int(h*.25), h)
            rx, ry = rng.randint(w//7, w//2), rng.randint(max(18,h//35), max(24,h//14))
            draw.ellipse((x-rx,y-ry,x+rx,y+ry), fill=(205,218,235,rng.randint(10,25)))
        layer = layer.filter(ImageFilter.GaussianBlur(max(15,w//28)))
    elif atmosphere in ("particles", "snow"):
        for _ in range(max(75,w*h//9000)):
            x,y=rng.randrange(w),rng.randrange(h); r=rng.choice((1,1,2,3))
            draw.ellipse((x,y,x+r,y+r),fill=(255,241,211,rng.randint(45,150)))
    elif atmosphere == "rain":
        for _ in range(max(100,w*h//7000)):
            x,y=rng.randrange(w),rng.randrange(h); length=rng.randint(max(12,h//75),max(20,h//30))
            draw.line((x,y,x-length//5,y+length),fill=(185,205,225,rng.randint(35,95)),width=max(1,w//850))
    layer.save(path)


def _run(args):
    process = subprocess.run(args, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError((process.stderr or "Ошибка FFmpeg")[-3500:])


def _allocate_frames(storyboard: list[dict], total_frames: int) -> list[int]:
    weights = [max(.1,float(scene.get("seconds") or 1)) for scene in storyboard]
    raw = [total_frames*x/sum(weights) for x in weights]
    frames = [max(1,int(x)) for x in raw]
    while sum(frames)<total_frames:
        i=max(range(len(raw)),key=lambda j:raw[j]-frames[j]); frames[i]+=1
    while sum(frames)>total_frames:
        choices=[i for i,x in enumerate(frames) if x>1]
        if not choices: break
        i=min(choices,key=lambda j:raw[j]-frames[j]); frames[i]-=1
    return frames


def render_trailer(storyboard, uploaded_files, aspect: str, duration: int, fps: int, title: str, soundtrack=None) -> str:
    ffmpeg=find_ffmpeg()
    if not uploaded_files: raise RuntimeError("Загрузите хотя бы одно изображение.")
    if not storyboard: raise RuntimeError("Сначала создайте раскадровку.")
    if duration<1 or fps not in (24,25,30): raise RuntimeError("Проверьте длительность и частоту кадров.")
    width,height=target_size(aspect); work=Path(tempfile.mkdtemp(prefix="book_trailer_"))
    lookup={f"{i+1}. {file.name}":file for i,file in enumerate(uploaded_files)}
    frames_per_scene=_allocate_frames(storyboard,int(duration*fps))
    clips=[]
    for i,(scene,frame_count) in enumerate(zip(storyboard,frames_per_scene)):
        ref=scene.get("reference","")
        upload=lookup.get(ref,uploaded_files[min(i,len(uploaded_files)-1)])
        still=work/f"still_{i:02d}.jpg"; clip=work/f"scene_{i:02d}.mp4"; atmosphere_path=work/f"atmosphere_{i:02d}.png"
        _prepare_image(upload,still,(width,height),scene.get("palette","drama"),scene.get("overlay", ""))
        motion=scene.get("motion","slow_push")
        zoom={"slow_push":"min(zoom+0.00085,1.14)","slow_pull":"max(1.13-on*0.00085,1.0)","pan_left":"1.10","pan_right":"1.10","drift":"min(zoom+0.00035,1.045)"}.get(motion,"min(zoom+0.00085,1.14)")
        x="iw/2-(iw/zoom/2)"
        if motion=="pan_left": x=f"(iw-iw/zoom)*on/{max(1,frame_count-1)}"
        elif motion=="pan_right": x=f"(iw-iw/zoom)*(1-on/{max(1,frame_count-1)})"
        y="ih/2-(ih/zoom/2)"
        vf=(f"zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps},"
            f"eq=gamma=1.02:saturation=1.04,unsharp=5:5:0.35:3:3:0.0,noise=alls=2:allf=t+u,format=yuv420p")
        atmosphere=scene.get("atmosphere","none")
        if atmosphere in ("fog","particles","snow","rain"):
            _make_atmosphere(atmosphere_path,(width,height),atmosphere,i+41)
            fc=f"[0:v]{vf}[base];[1:v]format=rgba,rotate='0.012*sin(t*0.5)':ow=iw:oh=ih:c=none[fx];[base][fx]overlay=x='18*sin(t*0.42)':y='12*cos(t*0.31)':format=auto,format=yuv420p[out]"
            cmd=[ffmpeg,"-y","-loop","1","-framerate",str(fps),"-i",str(still),"-loop","1","-framerate",str(fps),"-i",str(atmosphere_path),"-filter_complex",fc,"-map","[out]","-frames:v",str(frame_count),"-r",str(fps),"-an","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p",str(clip)]
        else:
            cmd=[ffmpeg,"-y","-loop","1","-framerate",str(fps),"-i",str(still),"-vf",vf,"-frames:v",str(frame_count),"-r",str(fps),"-an","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p",str(clip)]
        _run(cmd); clips.append(clip)

    transition_names=["fade","smoothleft","fadeblack","wipeleft","circleopen","fade"]
    inputs=[]
    for clip in clips: inputs += ["-i",str(clip)]
    transition=min(.48,max(.28,duration/(len(clips)*8)))
    graph=[]
    for i in range(len(clips)): graph.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps={fps},format=yuv420p[v{i}]")
    current="v0"; elapsed=frames_per_scene[0]/fps
    for i in range(1,len(clips)):
        out=f"mix{i}"; offset=max(0,elapsed-transition)
        trans=transition_names[(i-1)%len(transition_names)]
        graph.append(f"[{current}][v{i}]xfade=transition={trans}:duration={transition:.3f}:offset={offset:.6f}[{out}]")
        current=out; elapsed += frames_per_scene[i]/fps-transition
    final=work/"book_trailer.mp4"
    graph.append(f"[{current}]fade=t=in:st=0:d=0.35,fade=t=out:st={max(0,duration-.65):.3f}:d=0.65,tpad=stop_mode=clone:stop_duration={duration:.3f},trim=duration={duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[outv]")
    _run([ffmpeg,"-y",*inputs,"-filter_complex",";".join(graph),"-map","[outv]","-t",str(duration),"-r",str(fps),"-an","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-movflags","+faststart",str(final)])
    output=final
    if soundtrack is not None:
        suffix=Path(getattr(soundtrack,"name","soundtrack.mp3")).suffix.lower()
        if suffix not in (".mp3",".wav",".m4a",".aac",".ogg"): raise RuntimeError("Поддерживаются MP3, WAV, M4A, AAC и OGG.")
        audio=work/f"soundtrack{suffix}"; soundtrack.seek(0); audio.write_bytes(soundtrack.getvalue())
        muxed=work/"book_trailer_with_audio.mp4"; fade_start=max(0,duration-1.4)
        af=f"volume=0.78,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.3f}:d=1.4"
        _run([ffmpeg,"-y","-i",str(final),"-stream_loop","-1","-i",str(audio),"-map","0:v:0","-map","1:a:0","-t",str(duration),"-c:v","copy","-af",af,"-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(muxed)])
        output=muxed
    return str(output)
