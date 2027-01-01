from __future__ import annotations
import shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageEnhance, ImageDraw, ImageFont

def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("FFmpeg не найден. Установите FFmpeg и добавьте его в PATH.")
    return exe

def target_size(aspect: str) -> tuple[int,int]:
    if aspect.startswith("16:9"): return (1280,720)
    if aspect.startswith("1:1"): return (1080,1080)
    return (720,1280)

def _prepare_image(upload, path: Path, size: tuple[int,int], palette: str, overlay: str):
    upload.seek(0)
    im = Image.open(upload).convert("RGB")
    w,h=size
    ratio=max(w/im.width,h/im.height)
    nw,nh=int(im.width*ratio),int(im.height*ratio)
    im=im.resize((nw,nh),Image.Resampling.LANCZOS)
    left=(nw-w)//2; top=(nh-h)//2
    im=im.crop((left,top,left+w,top+h))
    if palette=="horror":
        im=ImageEnhance.Color(im).enhance(.58); im=ImageEnhance.Contrast(im).enhance(1.16)
    elif palette=="fantasy":
        im=ImageEnhance.Color(im).enhance(1.10); im=ImageEnhance.Contrast(im).enhance(1.05)
    elif palette=="romance":
        im=ImageEnhance.Color(im).enhance(1.07); im=ImageEnhance.Brightness(im).enhance(1.04)
    elif palette=="scifi":
        im=ImageEnhance.Color(im).enhance(1.18); im=ImageEnhance.Contrast(im).enhance(1.12)
    if overlay.strip():
        draw=ImageDraw.Draw(im)
        font=None
        for candidate in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]:
            try: font=ImageFont.truetype(candidate,max(24,w//18)); break
            except OSError: pass
        if font:
            text=overlay.strip()
            box=draw.textbbox((0,0),text,font=font)
            tw=box[2]-box[0]; th=box[3]-box[1]
            x=(w-tw)//2; y=int(h*.82)-th//2
            draw.rounded_rectangle((x-22,y-14,x+tw+22,y+th+14),radius=12,fill=(0,0,0,145))
            draw.text((x,y),text,font=font,fill="white")
    im.save(path,quality=94)

def _run(args):
    p=subprocess.run(args,capture_output=True,text=True)
    if p.returncode: raise RuntimeError((p.stderr or "FFmpeg error")[-3000:])

def render_trailer(storyboard, uploaded_files, aspect: str, duration: int, fps: int, title: str) -> str:
    ffmpeg=find_ffmpeg()
    if not uploaded_files: raise RuntimeError("Загрузите хотя бы одно изображение.")
    width,height=target_size(aspect)
    work=Path(tempfile.mkdtemp(prefix="book_trailer_"))
    lookup={f"{i+1}. {f.name}":f for i,f in enumerate(uploaded_files)}
    clips=[]
    scene_total=len(storyboard)
    for i,scene in enumerate(storyboard):
        ref=scene.get("reference","")
        upload=lookup.get(ref,uploaded_files[min(i,len(uploaded_files)-1)])
        seconds=float(scene.get("seconds") or duration/scene_total)
        seconds=max(1.5,seconds)
        frames=max(2,int(seconds*fps))
        src=work/f"still_{i:02d}.jpg"; clip=work/f"scene_{i:02d}.mp4"
        _prepare_image(upload,src,(width,height),scene.get("palette","drama"),scene.get("overlay",""))
        motion=scene.get("motion","slow_push")
        zoom={"slow_push":"min(zoom+0.0007,1.10)","slow_pull":"if(eq(on,1),1.10,max(zoom-0.0007,1.0))","pan_left":"1.07","pan_right":"1.07","drift":"min(zoom+0.0002,1.025)"}.get(motion,"min(zoom+0.0007,1.10)")
        x="iw/2-(iw/zoom/2)"
        if motion=="pan_left": x=f"iw/2-(iw/zoom/2)+(on/{frames})*iw*0.055"
        if motion=="pan_right": x=f"iw/2-(iw/zoom/2)-(on/{frames})*iw*0.055"
        fade_out=max(.5,seconds-.45)
        vf=(f"zoompan=z='{zoom}':x='{x}':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps},"
            f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out:.3f}:d=0.35,format=yuv420p")
        _run([ffmpeg,"-y","-loop","1","-i",str(src),"-vf",vf,"-t",f"{seconds:.3f}","-r",str(fps),"-an","-c:v","libx264","-preset","veryfast","-crf","23",str(clip)])
        clips.append(clip)
    concat=work/"concat.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
    output=work/"book_trailer.mp4"
    _run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(output)])
    return str(output)
