from __future__ import annotations

import math
import hashlib
import io
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("FFmpeg не найден. Установите FFmpeg и добавьте его в PATH.")
    return exe


def target_size(aspect: str) -> tuple[int, int]:
    if aspect.startswith("16:9"): return (1280, 720)
    if aspect.startswith("1:1"): return (1080, 1080)
    return (720, 1280)


def _font(size: int, bold: bool = False):
    candidates = (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else []) + [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        try: return ImageFont.truetype(candidate, size)
        except OSError: pass
    return ImageFont.load_default()


def _fit_text(text: str, font, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current); current = word
        else: current = candidate
    if current: lines.append(current)
    return lines


def _grade(im: Image.Image, palette: str) -> Image.Image:
    grades = {
        "horror": (.48, 1.22, .82), "thriller": (.66, 1.22, .88),
        "fantasy": (1.18, 1.10, 1.00), "romance": (1.10, 1.03, 1.04),
        "scifi": (.92, 1.20, .92), "historical": (.78, 1.12, .96),
        "adventure": (1.12, 1.12, 1.00), "drama": (.92, 1.10, .97),
    }
    saturation, contrast, brightness = grades.get(palette, grades["drama"])
    im = ImageEnhance.Color(im).enhance(saturation)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    return ImageEnhance.Brightness(im).enhance(brightness)


def _crop(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    w, h = size
    ratio = max(w / im.width, h / im.height)
    im = im.resize((max(w, int(im.width * ratio)), max(h, int(im.height * ratio))), Image.Resampling.LANCZOS)
    left, top = (im.width-w)//2, (im.height-h)//2
    return im.crop((left, top, left+w, top+h))


def _make_title_layer(text: str, size: tuple[int, int], role: str, path: Path):
    w, h = size
    layer = Image.new("RGBA", size, (0,0,0,0))
    if not text.strip():
        layer.save(path); return
    draw = ImageDraw.Draw(layer)
    font = _font(max(27, w//19), True)
    lines = _fit_text(text.strip(), font, int(w*.82), draw)[:3]
    line_boxes = [draw.textbbox((0,0), line, font=font) for line in lines]
    line_h = max(box[3]-box[1] for box in line_boxes)
    gap = max(8, w//100)
    block_h = len(lines)*line_h+(len(lines)-1)*gap
    y = int(h*.76-block_h/2)
    panel = Image.new("RGBA", size, (0,0,0,0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle((int(w*.07), y-max(25,h*.025), int(w*.93), y+block_h+max(25,h*.025)),
                         radius=max(16,w//35), fill=(7,8,14,100))
    panel=panel.filter(ImageFilter.GaussianBlur(max(2,w//220)))
    layer=Image.alpha_composite(layer,panel); draw=ImageDraw.Draw(layer)
    for line,box in zip(lines,line_boxes):
        tw=box[2]-box[0]; x=(w-tw)//2
        draw.text((x+3,y+4),line,font=font,fill=(0,0,0,210),stroke_width=3,stroke_fill=(0,0,0,180))
        draw.text((x,y),line,font=font,fill=(255,247,228,255),stroke_width=1,stroke_fill=(35,25,24,220))
        y+=line_h+gap
    layer.save(path)


def _make_light(path: Path, size: tuple[int,int], palette: str, seed: int):
    w,h=size
    # Soft, asymmetrical anamorphic glow; transparent and intentionally restrained.
    layer=Image.new("RGBA",size,(0,0,0,0))
    glow=Image.new("RGBA",size,(0,0,0,0)); d=ImageDraw.Draw(glow)
    colors={"fantasy":(255,205,125),"romance":(255,173,165),"horror":(115,145,190),
            "thriller":(190,165,125),"scifi":(90,190,255),"historical":(255,185,105),
            "adventure":(255,200,125),"drama":(230,190,155)}
    color=colors.get(palette,(230,190,155))
    d.ellipse((-w*.5,-h*.35,w*.52,h*.72),fill=(*color,95))
    glow=glow.filter(ImageFilter.GaussianBlur(max(35,w//9)))
    layer=Image.alpha_composite(layer,glow)
    layer.save(path)


def _make_atmosphere(path: Path, size: tuple[int, int], atmosphere: str, seed: int):
    import random
    w,h=size; layer=Image.new("RGBA",size,(0,0,0,0)); draw=ImageDraw.Draw(layer,"RGBA"); rng=random.Random(seed)
    if atmosphere=="fog":
        for _ in range(18):
            x,y=rng.randint(-w//3,w),rng.randint(int(h*.25),h)
            rx,ry=rng.randint(w//7,w//2),rng.randint(max(18,h//35),max(24,h//14))
            draw.ellipse((x-rx,y-ry,x+rx,y+ry),fill=(205,218,235,rng.randint(9,24)))
        layer=layer.filter(ImageFilter.GaussianBlur(max(15,w//28)))
    elif atmosphere in ("particles","snow"):
        for _ in range(max(90,w*h//8500)):
            x,y=rng.randrange(w),rng.randrange(h); r=rng.choice((1,1,2,3))
            draw.ellipse((x,y,x+r,y+r),fill=(255,241,211,rng.randint(45,150)))
    elif atmosphere=="rain":
        for _ in range(max(100,w*h//7000)):
            x,y=rng.randrange(w),rng.randrange(h); length=rng.randint(max(12,h//75),max(20,h//30))
            draw.line((x,y,x-length//5,y+length),fill=(185,205,225,rng.randint(35,95)),width=max(1,w//850))
    layer.save(path)


def _prepare_layers(upload, work: Path, index: int, size: tuple[int,int], palette: str, overlay: str, layer_cache=None):
    """Create a blurred cinematic background and an automatically segmented foreground.
    GrabCut is deliberately conservative; on ambiguous photos we fall back to a clean
    full-frame plate rather than showing a broken cut-out.
    """
    upload.seek(0)
    raw = upload.getvalue() if hasattr(upload, "getvalue") else upload.read()
    cache_key = hashlib.sha1(raw + f"{size}:{palette}".encode()).hexdigest()
    cached = (layer_cache or {}).get(cache_key)
    bg_path=work/f"bg_{index:02d}.jpg"; fg_path=work/f"fg_{index:02d}.png"
    if cached and cached[0].exists() and cached[1].exists():
        import shutil as _shutil
        _shutil.copyfile(cached[0], bg_path); _shutil.copyfile(cached[1], fg_path)
    else:
        with Image.open(io.BytesIO(raw)) as source: original=source.convert("RGB")
        original=_crop(original,size); original=_grade(original,palette)
        w,h=size
        rgb=np.asarray(original)
        # Lower-resolution segmentation is visually sufficient after feathering,
        # and much faster on Streamlit's limited CPU.
        small_w=min(420,w); small_h=max(1,int(h*small_w/w))
        small=cv2.resize(rgb,(small_w,small_h),interpolation=cv2.INTER_AREA)
        mask=np.zeros((small_h,small_w),np.uint8)
        margin=max(4,int(min(small_w,small_h)*.12))
        rect=(margin,margin,max(1,small_w-2*margin),max(1,small_h-2*margin))
        bg=np.zeros((1,65),np.float64); fg=np.zeros((1,65),np.float64)
        try:
            cv2.grabCut(cv2.cvtColor(small,cv2.COLOR_RGB2BGR),mask,rect,bg,fg,2,cv2.GC_INIT_WITH_RECT)
            alpha=np.where((mask==cv2.GC_FGD)|(mask==cv2.GC_PR_FGD),255,0).astype(np.uint8)
            ratio=float(np.count_nonzero(alpha))/alpha.size
            if not .08<ratio<.92: raise ValueError("ambiguous mask")
            alpha=cv2.resize(alpha,(w,h),interpolation=cv2.INTER_CUBIC)
            alpha=np.clip(alpha,0,255).astype(np.uint8)
            alpha=cv2.GaussianBlur(alpha,(0,0),max(1.2,w/500))
            fg_layer=Image.fromarray(np.dstack((rgb,alpha)),"RGBA")
        except Exception:
            fg_layer=Image.new("RGBA",size,(0,0,0,0))
        background=original.filter(ImageFilter.GaussianBlur(max(9,w//55)))
        background=ImageEnhance.Brightness(background).enhance(.66)
        tint=Image.new("RGB",size,(8,11,20))
        background=Image.blend(background,tint,.16)
        background.save(bg_path,quality=92)
        fg_layer.save(fg_path)
        if layer_cache is not None: layer_cache[cache_key]=(bg_path,fg_path)
    title_path=work/f"title_{index:02d}.png"; _make_title_layer(overlay,size,"",title_path)
    light_path=work/f"light_{index:02d}.png"; _make_light(light_path,size,palette,index)
    return bg_path,fg_path,title_path,light_path


def _run(args):
    process=subprocess.run(args,capture_output=True,text=True)
    if process.returncode: raise RuntimeError((process.stderr or "Ошибка FFmpeg")[-3500:])


def _allocate_frames(storyboard: list[dict], total_frames: int) -> list[int]:
    weights=[max(.1,float(scene.get("seconds") or 1)) for scene in storyboard]
    raw=[total_frames*x/sum(weights) for x in weights]
    frames=[max(1,int(x)) for x in raw]
    while sum(frames)<total_frames:
        i=max(range(len(raw)),key=lambda j:raw[j]-frames[j]); frames[i]+=1
    while sum(frames)>total_frames:
        choices=[i for i,x in enumerate(frames) if x>1]
        if not choices: break
        i=min(choices,key=lambda j:raw[j]-frames[j]); frames[i]-=1
    return frames


def render_trailer(storyboard, uploaded_files, aspect: str, duration: int, fps: int, title: str, soundtrack=None, progress_callback=None) -> str:
    ffmpeg=find_ffmpeg()
    if not uploaded_files: raise RuntimeError("Загрузите хотя бы одно изображение.")
    if not storyboard: raise RuntimeError("Сначала создайте раскадровку.")
    if duration<1 or fps not in (24,25,30): raise RuntimeError("Проверьте длительность и частоту кадров.")
    width,height=target_size(aspect); size=(width,height); work=Path(tempfile.mkdtemp(prefix="book_trailer_"))
    lookup={f"{i+1}. {file.name}":file for i,file in enumerate(uploaded_files)}
    frames_per_scene=_allocate_frames(storyboard,int(duration*fps))
    clips=[]; layer_cache={}
    for i,(scene,frame_count) in enumerate(zip(storyboard,frames_per_scene)):
        ref=scene.get("reference",""); upload=lookup.get(ref,uploaded_files[min(i,len(uploaded_files)-1)])
        if progress_callback: progress_callback((i+1)/(len(storyboard)+2), f"Готовим сцену {i+1} из {len(storyboard)}")
        bg,fg,title_layer,light=_prepare_layers(upload,work,i,size,scene.get("palette","drama"),scene.get("overlay",""),layer_cache)
        atmosphere_path=work/f"atmosphere_{i:02d}.png"; _make_atmosphere(atmosphere_path,size,scene.get("atmosphere","none"),i+41)
        clip=work/f"scene_{i:02d}.mp4"; motion=scene.get("motion","slow_push")
        zoom={"slow_push":"min(zoom+0.0007,1.10)","slow_pull":"max(1.09-on*0.00055,1.0)",
              "pan_left":"1.06","pan_right":"1.06","drift":"min(zoom+0.0003,1.035)"}.get(motion,"min(zoom+0.0007,1.10)")
        x="iw/2-(iw/zoom/2)"
        if motion=="pan_left": x=f"(iw-iw/zoom)*on/{max(1,frame_count-1)}"
        elif motion=="pan_right": x=f"(iw-iw/zoom)*(1-on/{max(1,frame_count-1)})"
        y="ih/2-(ih/zoom/2)"
        base_vf=f"zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps},eq=gamma=1.02:saturation=1.04,noise=alls=2:allf=t+u,format=yuv420p"
        # Separate foreground drifts independently from the background for a restrained 2.5D effect.
        fg_vf=(f"format=rgba,scale=w='iw*(1+0.018*sin(t*0.55))':"
               f"h='ih*(1+0.018*sin(t*0.55))':eval=frame,format=rgba")
        trans=work/f"transition_{i:02d}.mp4"
        graph=(f"[0:v]{base_vf}[bg];"
               f"[1:v]{fg_vf}[fg];"
               f"[2:v]format=rgba,fade=t=in:st=0:d=0.45:alpha=1,fade=t=out:st={max(0,frame_count/fps-.5):.3f}:d=0.5:alpha=1[tit];"
               f"[3:v]format=rgba,colorchannelmixer=aa=0.24,fade=t=in:st=0:d=0.7:alpha=1,fade=t=out:st={max(0,frame_count/fps-.8):.3f}:d=0.8:alpha=1[glow];"
               f"[4:v]format=rgba,colorchannelmixer=aa=0.42[atm];"
               f"[bg][glow]overlay=x='-w*.1+W*.18*sin(t*.23)':y='-h*.1+H*.08*cos(t*.2)':shortest=1[tmp1];"
               f"[tmp1][fg]overlay=x='(W-w)/2+7*sin(t*1.1)':y='(H-h)/2-5*cos(t*.8)':shortest=1:format=auto[tmp2];"
               f"[tmp2][atm]overlay=x='12*sin(t*.6)':y='8*cos(t*.4)':shortest=1[tmp3];"
               f"[tmp3][tit]overlay=shortest=1:format=auto,eq=contrast=1.04:saturation=1.05,"
               f"vignette=PI/5,unsharp=5:5:0.35:3:3:0,format=yuv420p[out]")
        _run([ffmpeg,"-y","-loop","1","-framerate",str(fps),"-i",str(bg),
              "-loop","1","-framerate",str(fps),"-i",str(fg),
              "-loop","1","-framerate",str(fps),"-i",str(title_layer),
              "-loop","1","-framerate",str(fps),"-i",str(light),
              "-loop","1","-framerate",str(fps),"-i",str(atmosphere_path),
              "-filter_complex",graph,"-map","[out]","-frames:v",str(frame_count),"-r",str(fps),"-an",
              "-c:v","libx264","-preset","ultrafast","-crf","22","-pix_fmt","yuv420p",str(clip)])
        clips.append(clip)

    if progress_callback: progress_callback((len(storyboard)+1)/(len(storyboard)+2), "Собираем сцены и переходы")
    inputs=[]
    for clip in clips: inputs += ["-i",str(clip)]
    names=["fade","smoothleft","fadeblack","wipeleft","circleopen","fade"]
    transition=min(.48,max(.28,duration/(len(clips)*8)))
    graph=[]
    for i in range(len(clips)): graph.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps={fps},format=yuv420p[v{i}]")
    current="v0"; elapsed=frames_per_scene[0]/fps
    for i in range(1,len(clips)):
        out=f"mix{i}"; offset=max(0,elapsed-transition)
        graph.append(f"[{current}][v{i}]xfade=transition={names[(i-1)%len(names)]}:duration={transition:.3f}:offset={offset:.6f}[{out}]")
        current=out; elapsed+=frames_per_scene[i]/fps-transition
    final=work/"book_trailer.mp4"
    graph.append(f"[{current}]fade=t=in:st=0:d=0.35,fade=t=out:st={max(0,duration-.65):.3f}:d=0.65,tpad=stop_mode=clone:stop_duration={duration:.3f},trim=duration={duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[outv]")
    _run([ffmpeg,"-y",*inputs,"-filter_complex",";".join(graph),"-map","[outv]","-t",str(duration),"-r",str(fps),"-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(final)])
    output=final
    if progress_callback: progress_callback(0.94 if soundtrack is not None else 1.0, "Видео собрано" if soundtrack is None else "Добавляем музыку")
    if soundtrack is not None:
        suffix=Path(getattr(soundtrack,"name","soundtrack.mp3")).suffix.lower()
        if suffix not in (".mp3",".wav",".m4a",".aac",".ogg"): raise RuntimeError("Поддерживаются MP3, WAV, M4A, AAC и OGG.")
        audio=work/f"soundtrack{suffix}"; soundtrack.seek(0); audio.write_bytes(soundtrack.getvalue())
        muxed=work/"book_trailer_with_audio.mp4"; fade_start=max(0,duration-1.4)
        af=f"volume=0.78,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.3f}:d=1.4"
        _run([ffmpeg,"-y","-i",str(final),"-stream_loop","-1","-i",str(audio),"-map","0:v:0","-map","1:a:0","-t",str(duration),"-c:v","copy","-af",af,"-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(muxed)])
        output=muxed
    if progress_callback: progress_callback(1.0, "Буктрейлер готов")
    return str(output)
