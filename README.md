# Book Trailer Studio

A no-paid-API prototype for turning author-provided images into cinematic book trailers using Streamlit, Pillow and FFmpeg.

## MVP features

- Synopsis, genre and key-scene intake.
- Local genre-based photo guidance shown before reference upload.
- Editable storyboard preview with per-scene reference assignment, camera movement, atmosphere, text overlays and relative scene timing.
- Ken Burns-style zoom/pan, genre colour treatment, vignette and soft scene fades.
- Optional soundtrack upload (MP3, WAV, M4A, AAC, OGG), looped to fit the selected duration with fade-in/fade-out.
- Built-in instrumental soundtrack choices, automatically selected by genre or manually chosen; user uploads take priority. The starter catalogue uses CC0 1.0 tracks downloaded on demand from [AERIS CC0 Music](https://github.com/farmmer938-lgtm/aeris-cc0-music).
- Exact output duration and MP4 export in vertical, horizontal or square formats.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

FFmpeg must be installed and available on PATH. Streamlit Community Cloud installs it via `packages.txt`.

## Important limitations

No AI model or paid API is used. Storyboard and photo suggestions are rule-based, not semantic AI analysis. The app does not generate new imagery or guarantee character identity. Atmospheric layers are procedural overlays applied to supplied images; they do not create new scene content. Authors can edit every scene and assign their own references.
