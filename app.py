from __future__ import annotations
import os
import io
import streamlit as st
from audio_library import BUILTIN_TRACKS, get_track
from director.genre_profiles import GENRE_PROFILES, get_photo_guidance
from director.storyboard import build_storyboard, MOTIONS
from rendering.ffmpeg_engine import render_trailer, find_ffmpeg


@st.cache_data(show_spinner=False)
def cached_builtin_track(track_id: str) -> bytes:
    return get_track(track_id)

st.set_page_config(page_title="Book Trailer Studio", page_icon="🎬", layout="wide")
st.markdown("""<style>.block-container{max-width:1180px;padding-top:1.8rem}.hero{padding:1.5rem 1.7rem;border-radius:18px;background:linear-gradient(120deg,#171923,#34304a);color:white;margin-bottom:1rem}.hero h1{color:white;margin:0 0 .3rem}.hero p{color:#ddd;margin:0}</style><div class="hero"><h1>🎬 Book Trailer Studio</h1><p>Кинематографичные буктрейлеры из ваших изображений — без платных AI API.</p></div>""", unsafe_allow_html=True)

for key, default in [("storyboard", []), ("render_path", None), ("generated_for", "")]:
    if key not in st.session_state:
        st.session_state[key] = default

try:
    find_ffmpeg()
    st.caption("🟢 FFmpeg готов к монтажу. Изображения и синопсис обрабатываются на сервере приложения.")
except RuntimeError as exc:
    st.error(str(exc))

with st.sidebar:
    st.header("Параметры трейлера")
    genre = st.selectbox("Жанр", list(GENRE_PROFILES))
    aspect = st.selectbox("Формат", ["9:16 — вертикальный", "16:9 — горизонтальный", "1:1 — квадратный"])
    duration = st.select_slider("Длительность", options=[20, 30, 40, 50, 60], value=30, format_func=lambda x: f"{x} секунд")
    fps = st.selectbox("Частота кадров", [24, 25, 30], index=2)
    st.caption("Рендеринг выполняется на сервере с помощью FFmpeg. Платные AI API не используются.")

st.subheader("1. Расскажите о книге")
title = st.text_input("Название книги", placeholder="Название")
synopsis = st.text_area("Синопсис", height=180, placeholder="Опишите героев, завязку, конфликт, атмосферу и интригу. Не раскрывайте финал, если хотите сохранить интригу трейлера.")
key_scenes = st.text_area("Ключевые сцены (необязательно)", height=110, placeholder="Каждая сцена с новой строки. Например:\nПервая встреча героев\nГероиня находит старое письмо\nПобег из замка")
st.caption("Профиль режиссуры: " + GENRE_PROFILES[genre]["description"])

if synopsis.strip():
    st.subheader("2. Подготовьте референсы")
    st.info("Перед загрузкой фотографий посмотрите, какие изображения помогут рассказать именно вашу историю. Необязательно иметь все типы — подойдут и атмосферные изображения.")
    for item in get_photo_guidance(genre, synopsis, key_scenes):
        with st.container(border=True):
            st.markdown("**" + item["title"] + "**")
            st.write(item["why"])
            st.caption("Что подойдёт: " + item["example"])
    st.caption("Подсказки создаются локально по жанру и ключевым словам. Синопсис не отправляется во внешние сервисы.")

    st.subheader("3. Загрузите изображения и музыку")
    uploads = st.file_uploader("Референсы персонажей, локаций и важных предметов — до пяти изображений", type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key="reference_uploads")
    if len(uploads) > 5:
        st.warning("Можно загрузить максимум пять изображений. Используются первые пять файлов.")
        uploads = uploads[:5]
    if uploads:
        cols = st.columns(min(5, len(uploads)))
        for i, file in enumerate(uploads):
            try:
                cols[i].image(file, caption=f"{i + 1}. {file.name}", use_container_width=True)
            except Exception:
                cols[i].warning("Не удалось показать файл")
    soundtrack_upload = st.file_uploader("Загрузить свою музыку (необязательно)", type=["mp3", "wav", "m4a", "aac", "ogg"], key="soundtrack_upload", help="Если загрузить свой файл, он будет использован вместо встроенной музыки.")
    track_labels = {"auto": "Автоматически подобрать по жанру", "none": "Без музыки", **{key: item["label"] for key, item in BUILTIN_TRACKS.items()}}
    selected_track = st.selectbox("Фоновая музыка", list(track_labels), format_func=lambda key: track_labels[key], index=0, key="builtin_track")
    soundtrack = soundtrack_upload
    if soundtrack_upload is None and selected_track != "none":
        if selected_track == "auto":
            genre_defaults = {
                "Фэнтези": "pillow_waltz", "Романтика": "nocturne", "Триллер и детектив": "blackhole",
                "Ужасы": "blackhole", "Фантастика": "galaxy", "Исторический роман": "nocturne",
                "Драма": "nocturne", "Приключения": "orchestral",
            }
            selected_track = genre_defaults.get(genre, "quiet_room")
        try:
            track_data = cached_builtin_track(selected_track)
            soundtrack = io.BytesIO(track_data)
            soundtrack.name = BUILTIN_TRACKS[selected_track]["filename"]
            st.audio(track_data, format="audio/mp3")
            st.caption("Встроенная музыка из CC0-библиотеки — её можно использовать в роликах без указания авторства.")
        except Exception as exc:
            st.warning(f"Не удалось загрузить встроенную музыку: {exc}. Можно загрузить собственный файл или собрать ролик без музыки.")

    if st.button("Создать предварительную раскадровку", type="primary", use_container_width=True):
        if not title.strip():
            st.warning("Добавьте название книги.")
        else:
            st.session_state.storyboard = build_storyboard(title, synopsis, key_scenes, genre, duration)
            st.session_state.generated_for = title + synopsis + key_scenes + genre + str(duration)
            st.session_state.render_path = None
            st.rerun()
else:
    uploads = []
    soundtrack = None

if st.session_state.storyboard:
    st.divider()
    st.subheader("4. Предварительный просмотр раскадровки")
    st.write("Проверьте последовательность сцен, отредактируйте описания и назначьте изображения. Это режиссёрский план, а не сгенерированные кадры.")
    current_fingerprint = title + synopsis + key_scenes + genre + str(duration)
    if st.session_state.generated_for != current_fingerprint:
        st.warning("Вы изменили исходные данные или параметры после создания раскадровки. Текущая раскадровка не обновится автоматически — создайте её заново, чтобы учесть изменения.")
    files = uploads if synopsis.strip() else []
    ref_options = ["— Автоматически —"] + [f"{i + 1}. {file.name}" for i, file in enumerate(files)]
    atmosphere_options = {"none": "Без эффекта", "fog": "Туман", "particles": "Светящиеся частицы", "snow": "Снег", "rain": "Дождь"}
    for i, scene in enumerate(st.session_state.storyboard):
        with st.expander(f"Кадр {i + 1:02d} · {scene['role']} · {scene['seconds']} сек.", expanded=i == 0):
            left, right = st.columns([1, 2])
            with left:
                selected = st.selectbox("Изображение", ref_options, index=(ref_options.index(scene.get("reference")) if scene.get("reference") in ref_options else 0), key=f"ref_{i}")
                if selected != "— Автоматически —" and files:
                    file = files[ref_options.index(selected) - 1]
                    st.image(file, use_container_width=True)
                scene["reference"] = "" if selected == "— Автоматически —" else selected
            with right:
                scene["description"] = st.text_area("Содержание кадра", scene["description"], key=f"desc_{i}", height=85)
                scene["overlay"] = st.text_input("Текст на экране (необязательно)", scene.get("overlay", ""), key=f"overlay_{i}")
                motion_keys = list(MOTIONS)
                current_motion = scene.get("motion", "slow_push")
                scene["motion"] = st.selectbox("Движение камеры", motion_keys, index=motion_keys.index(current_motion) if current_motion in motion_keys else 0, format_func=lambda x: MOTIONS[x], key=f"motion_{i}")
                scene["atmosphere"] = st.selectbox("Атмосферный эффект", list(atmosphere_options), index=list(atmosphere_options).index(scene.get("atmosphere", "none")) if scene.get("atmosphere", "none") in atmosphere_options else 0, format_func=lambda x: atmosphere_options[x], key=f"atmosphere_{i}")
                scene["seconds"] = st.number_input("Относительная длительность сцены", min_value=1.0, max_value=30.0, value=float(scene["seconds"]), step=0.5, key=f"sec_{i}")
    st.session_state.storyboard = st.session_state.storyboard

    planned_total = sum(float(scene.get("seconds", 0)) for scene in st.session_state.storyboard)
    col_a, col_b = st.columns(2)
    col_a.metric("Длительность готового ролика", f"{duration} сек.")
    col_b.metric("Сумма длительностей сцен", f"{planned_total:.1f} сек.")
    st.caption("Длительность сцен задаёт их относительный вес в монтаже. При сборке ролик точно подгоняется под выбранную общую длительность.")

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Переместить последнюю сцену в начало"):
            st.session_state.storyboard = [st.session_state.storyboard[-1]] + st.session_state.storyboard[:-1]
            st.session_state.render_path = None
            st.rerun()
    with col_b:
        if st.button("Сбросить раскадровку"):
            st.session_state.storyboard = []
            st.session_state.render_path = None
            st.rerun()

    st.divider()
    st.subheader("5. Финальный монтаж")
    if st.button("🎞️ Собрать MP4", type="primary", use_container_width=True):
        if not files:
            st.error("Загрузите хотя бы одно изображение перед монтажом.")
        else:
            with st.spinner("FFmpeg монтирует сцены и обрабатывает атмосферные эффекты..."):
                try:
                    st.session_state.render_path = render_trailer(st.session_state.storyboard, files, aspect, duration, fps, title, soundtrack=soundtrack)
                except Exception as exc:
                    st.error(f"Ошибка рендеринга: {exc}")
    if st.session_state.render_path and os.path.exists(st.session_state.render_path):
        st.video(st.session_state.render_path)
        with open(st.session_state.render_path, "rb") as video_file:
            st.download_button("Скачать MP4", video_file, file_name="book_trailer.mp4", mime="video/mp4", use_container_width=True)
else:
    st.info("Добавьте синопсис и нажмите «Создать предварительную раскадровку», чтобы увидеть план трейлера.")
