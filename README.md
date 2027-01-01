# Book Trailer Studio

A no-paid-API prototype for turning author-provided images into cinematic book trailers using Streamlit, Pillow and FFmpeg.

## Product flow

- The author enters a title, synopsis and genre; no manual script or scene list is required.
- The app recommends useful reference images before upload.
- One main action directs and renders the trailer; manual scene editing is optional.
- A local rule-based story planner creates a short arc from synopsis sentences.
- The FFmpeg renderer uses OpenCV GrabCut to attempt automatic foreground/background separation, then builds a restrained 2.5D composition with a softened background, independently moving foreground, moving light bloom, atmospheric layers, layered typography, film grain and varied cinematic transitions. Segmentation is heuristic and can fall back to a full-frame composition on ambiguous images.
- Built-in instrumental music is selected by genre, or the author can upload a soundtrack. The starter catalogue uses CC0 1.0 tracks from [DURU-AI CC0 BGM](https://github.com/uncle-sheepsky/duru-ai-cc0-bgm).
- Exports MP4 in vertical, horizontal or square formats with exact duration.

## Run locally

\`\`\`bash
pip install -r requirements.txt
streamlit run app.py
\`\`\`

FFmpeg must be installed and available on PATH. Streamlit Community Cloud installs it via \`packages.txt\`.

## Important limitations

No AI model or paid API is used. Storyboard and photo suggestions are rule-based, not semantic AI analysis. The app does not generate new imagery or guarantee character identity. Effects and transitions improve the presentation of supplied images but do not turn still images into fully generated video footage.
