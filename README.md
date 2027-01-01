# Book Trailer Studio

A no-paid-API prototype for turning author-provided images into cinematic book trailers using Streamlit, Pillow and FFmpeg.

## MVP features
- Synopsis, genre and key-scene intake.
- Local genre-based photo guidance shown before reference upload.
- Editable storyboard preview with per-scene reference assignment, camera movement, overlays and duration.
- FFmpeg Ken Burns-style motion, genre colour treatment, fades and MP4 export.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```
FFmpeg must be installed and available on PATH. Streamlit Community Cloud installs it via `packages.txt`.

## Important limitations
No AI model or paid API is used. Storyboard and photo suggestions are rule-based, not semantic AI analysis. The app does not generate new imagery or guarantee character identity. Parallax, atmospheric overlays and richer transition presets are planned next. Authors can edit every scene and assign their own references.
