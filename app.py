from __future__ import annotations
import io, os
import streamlit as st
import rendering.ffmpeg_engine as ffmpeg_engine
import importlib, inspect
importlib.reload(ffmpeg_engine)
from audio_library import BUILTIN_TRACKS, get_track
from director.genre_profiles import GENRE_PROFILES, get_photo_guidance
from director.storyboard import build_storyboard, MOTIONS

@st.cache_data(show_spinner=False)
def cached_builtin_track(track_id: str) -> bytes:
    return get_track(track_id)

st.set_page_config(page_title="Book Trailer Studio", page_icon="🎬", layout="wide")
st.caption("Монтажный движок: build 2027.01.01-fix10")
st.caption(f"Загружен модуль: {os.path.realpath(ffmpeg_engine.__file__)}")
st.markdown("""<style>
.block-container{max-width:1080px;padding-top:1.5rem;padding-bottom:3rem}
.hero{padding:1.65rem 1.8rem;border-radius:20px;background:linear-gradient(120deg,#151722,#40304b 58%,#654653);color:#fff;margin-bottom:1.2rem}
.hero h1{color:#fff;margin:0 0 .35rem;font-size:2rem}.hero p{color:#eee;margin:0;font-size:1.02rem}
.stButton>button[kind="primary"]{min-height:3.2rem;font-size:1.08rem;font-weight:650}
</style><div class="hero"><h1>🎬 Book Trailer Studio</h1><p>Расскажите о книге — получите готовый буктрейлер. Без навыков монтажа.</p></div>""", unsafe_allow_html=True)

if "render_path" not in st.session_state: st.session_state.render_path = None
if "storyboard" not in st.session_state: st.session_state.storyboard = []
if "last_fingerprint" not in st.session_state: st.session_state.last_fingerprint = ""
if "render_fingerprint" not in st.session_state: st.session_state.render_fingerprint = ""

try:
    ffmpeg_engine.find_ffmpeg(); st.caption("● Монтажный движок готов")
except RuntimeError as exc:
    st.error(str(exc))

st.subheader("1. Ваша книга")
left,right=st.columns([1,2])
with left:
    title=st.text_input("Название",placeholder="Название книги")
    genre=st.selectbox("Жанр",list(GENRE_PROFILES))
    aspect=st.selectbox("Формат ролика",["9:16 — вертикальный","16:9 — горизонтальный","1:1 — квадратный"],index=0)
    duration=st.select_slider("Длительность",options=[20,30,40,50,60],value=30,format_func=lambda x:f"{x} секунд")
with right:
    synopsis=st.text_area("Синопсис",height=190,placeholder="Кто ваши герои? Чего они хотят? Что им мешает? Что поставлено на карту? Опишите историю так, как рассказали бы её читателю.")
    st.caption("Не нужно писать сценарий или разбивать историю на сцены — режиссёр сам подготовит структуру трейлера.")

with st.expander("Дополнительно: указать важные сцены вручную"):
    key_scenes=st.text_area("Сцены (по одной на строку)",height=100,placeholder="Первая встреча героев\nСекретное письмо\nПобег из города")
if "key_scenes" not in locals(): key_scenes=""

if synopsis.strip():
    st.subheader("2. Изображения для вашей истории")
    st.write("Загрузите хотя бы одно изображение. Остальные можно добавить по желанию — сервис распределит их по сценам.")
    guidance=get_photo_guidance(genre,synopsis,key_scenes)
    with st.expander("Какие изображения лучше подготовить",expanded=True):
        for item in guidance:
            st.markdown(f"**{item['title']}** — {item['example']}")
            st.caption(item["why"])
    uploaded_now=st.file_uploader("Фотографии и иллюстрации (до 5 файлов)",type=["png","jpg","jpeg","webp"],accept_multiple_files=True,key="reference_uploads")
    # Keep uploaded bytes in the session: some mobile/WebView reruns can return
    # an empty uploader value on the button rerun even while the files look selected.
    if uploaded_now:
        st.session_state["_reference_upload_bytes"] = [(f.name, f.getvalue()) for f in uploaded_now[:5]]
    cached_refs = st.session_state.get("_reference_upload_bytes", [])
    uploads = uploaded_now[:5] if uploaded_now else []
    if not uploads and cached_refs:
        uploads = []
        for filename, payload in cached_refs:
            restored = io.BytesIO(payload)
            restored.name = filename
            uploads.append(restored)
    if len(uploaded_now)>5:
        st.warning("Используются первые пять изображений.")
    if uploads:
        st.caption(f"Изображений готово к монтажу: {len(uploads)}")
    else:
        st.warning("Изображения пока не переданы приложению. Выберите файлы ещё раз.")
    if uploads:
        cols=st.columns(min(5,len(uploads)))
        for i,file in enumerate(uploads): cols[i].image(file,caption=file.name,use_container_width=True)

    st.subheader("3. Музыка")
    soundtrack_upload=st.file_uploader("Своя музыка (необязательно)",type=["mp3","wav","m4a","aac","ogg"],key="soundtrack_upload")
    defaults={"Фэнтези":"pillow_waltz","Романтика":"nocturne","Триллер и детектив":"blackhole","Ужасы":"blackhole","Фантастика":"galaxy","Исторический роман":"nocturne","Драма":"nocturne","Приключения":"orchestral"}
    auto_id=defaults.get(genre,"nocturne")
    music_options={"auto":"Подобрать автоматически",**{k:v["label"] for k,v in BUILTIN_TRACKS.items()},"none":"Без музыки"}
    music_choice=st.selectbox("Фоновая музыка",list(music_options),index=0,format_func=lambda x:music_options[x])
    soundtrack=soundtrack_upload
    if soundtrack_upload is None and music_choice!="none":
        track_id=auto_id if music_choice=="auto" else music_choice
        try:
            data=cached_builtin_track(track_id); soundtrack=io.BytesIO(data); soundtrack.name=BUILTIN_TRACKS[track_id]["filename"]
            st.audio(data,format="audio/mp3")
            st.caption("Встроенная инструментальная музыка из каталога CC0 1.0. Свою музыку можно загрузить выше.")
        except Exception as exc: st.warning(f"Не удалось получить музыкальный файл: {exc}")

    advanced=st.checkbox("Показать режиссёрский план и ручную настройку (необязательно)",value=False)
    fingerprint=title+synopsis+key_scenes+genre+str(duration)+aspect
    if advanced:
        if st.session_state.last_fingerprint!=fingerprint or not st.session_state.storyboard:
            st.session_state.storyboard=build_storyboard(title,synopsis,key_scenes,genre,duration)
            st.session_state.last_fingerprint=fingerprint
        st.markdown("**План ролика**")
        ref_options=["Автоматически"]+[f"{i+1}. {f.name}" for i,f in enumerate(uploads)]
        for i,scene in enumerate(st.session_state.storyboard):
            with st.expander(f"{i+1:02d}. {scene['role']}"):
                scene["description"]=st.text_area("Содержание",scene["description"],key=f"adv_desc_{i}")
                scene["overlay"]=st.text_input("Текст на экране",scene.get("overlay",""),key=f"adv_overlay_{i}")
                current=scene.get("reference","") or "Автоматически"
                selected=st.selectbox("Изображение",ref_options,index=ref_options.index(current) if current in ref_options else 0,key=f"adv_ref_{i}")
                scene["reference"]="" if selected=="Автоматически" else selected
                motion=list(MOTIONS); scene["motion"]=st.selectbox("Движение",motion,index=motion.index(scene.get("motion","slow_push")),format_func=lambda x:MOTIONS[x],key=f"adv_motion_{i}")
        st.session_state.storyboard=st.session_state.storyboard

    if st.button("🎬 Создать буктрейлер",type="primary",use_container_width=True):
        if not title.strip(): st.error("Введите название книги.")
        elif len(synopsis.strip())<40: st.error("Добавьте немного больше информации о сюжете — хотя бы несколько предложений.")
        elif not uploads: st.error(f"Приложение не получило изображения (видит файлов: {len(uploads)}). Повторно выберите фото в поле загрузки.")
        else:
            if not advanced or st.session_state.last_fingerprint!=fingerprint:
                st.session_state.storyboard=build_storyboard(title,synopsis,key_scenes,genre,duration)
                st.session_state.last_fingerprint=fingerprint
            palette=GENRE_PROFILES[genre]["palette"]
            for scene in st.session_state.storyboard: scene["palette"]=palette
            try:
                progress_bar = st.progress(0, text="Готовим изображения и сцены…")
                def update_progress(value, message):
                    progress_bar.progress(min(100, max(0, int(value * 100))), text=message)
                with st.spinner("Идёт монтаж. Не закрывайте страницу до появления готового ролика."):
                    render_args = (st.session_state.storyboard, uploads, aspect, duration, 24, title)
                    render_kwargs = {"soundtrack": soundtrack}
                    if "progress_callback" in inspect.signature(ffmpeg_engine.render_trailer).parameters:
                        render_kwargs["progress_callback"] = update_progress
                    st.session_state.render_path = ffmpeg_engine.render_trailer(*render_args, **render_kwargs)
                    st.session_state.render_fingerprint=fingerprint
                progress_bar.progress(100, text="Буктрейлер готов")
            except Exception as exc: st.error(f"Не удалось собрать ролик. Build: 2027.01.01-fix10 | Модуль: {os.path.realpath(ffmpeg_engine.__file__)} | Ошибка: {exc}")

    if st.session_state.render_path and st.session_state.render_fingerprint==fingerprint and os.path.exists(st.session_state.render_path):
        st.divider(); st.subheader("Ваш буктрейлер готов")
        st.video(st.session_state.render_path)
        with open(st.session_state.render_path,"rb") as video:
            st.download_button("⬇️ Скачать готовый MP4",video,file_name="book_trailer.mp4",mime="video/mp4",use_container_width=True)
else:
    st.info("Начните с названия и синопсиса — сервис подскажет, какие изображения понадобятся.")
