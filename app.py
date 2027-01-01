from __future__ import annotations
import os
import streamlit as st
from PIL import Image
from director.genre_profiles import GENRE_PROFILES, get_photo_guidance
from director.storyboard import build_storyboard, MOTIONS
from rendering.ffmpeg_engine import render_trailer, find_ffmpeg

st.set_page_config(page_title="Book Trailer Studio",page_icon="🎬",layout="wide")
st.markdown("""<style>.block-container{max-width:1180px;padding-top:1.8rem}.hero{padding:1.5rem 1.7rem;border-radius:18px;background:linear-gradient(120deg,#171923,#34304a);color:white;margin-bottom:1rem}.hero h1{color:white;margin:0 0 .3rem}.hero p{color:#ddd;margin:0}</style><div class="hero"><h1>🎬 Book Trailer Studio</h1><p>Кинематографичные буктрейлеры из ваших изображений — без платных AI API.</p></div>""",unsafe_allow_html=True)

for key,default in [("storyboard",[]),("render_path",None),("generated_for","")]:
    if key not in st.session_state: st.session_state[key]=default

with st.sidebar:
    st.header("Параметры трейлера")
    genre=st.selectbox("Жанр",list(GENRE_PROFILES))
    aspect=st.selectbox("Формат",["9:16 — вертикальный","16:9 — горизонтальный","1:1 — квадратный"])
    duration=st.select_slider("Длительность",options=[20,30,40,50,60],value=30,format_func=lambda x:f"{x} секунд")
    fps=st.selectbox("Частота кадров",[24,25,30],index=2)
    st.caption("Рендеринг выполняется локально на сервере приложения с помощью FFmpeg.")

st.subheader("1. Расскажите о книге")
title=st.text_input("Название книги",placeholder="Название")
synopsis=st.text_area("Синопсис",height=180,placeholder="Опишите героев, завязку, конфликт, атмосферу и интригу. Не раскрывайте финал, если хотите сохранить интригу трейлера.")
key_scenes=st.text_area("Ключевые сцены (необязательно)",height=110,placeholder="Каждая сцена с новой строки. Например:\nПервая встреча героев\nГероиня находит старое письмо\nПобег из замка")
st.caption("Профиль режиссуры: "+GENRE_PROFILES[genre]["description"])

if synopsis.strip():
    st.subheader("2. Подготовьте референсы")
    st.info("Перед загрузкой фотографий посмотрите, какие изображения помогут рассказать именно вашу историю. Необязательно иметь все типы — подойдут и атмосферные изображения.")
    for item in get_photo_guidance(genre,synopsis,key_scenes):
        with st.container(border=True):
            st.markdown("**"+item["title"]+"**")
            st.write(item["why"])
            st.caption("Что подойдёт: "+item["example"])
    st.caption("Подсказки создаются локально по жанру и ключевым словам. Синопсис не отправляется во внешние сервисы.")
    st.subheader("3. Загрузите до пяти изображений")
    uploads=st.file_uploader("Референсы персонажей, локаций и важных предметов",type=["png","jpg","jpeg","webp"],accept_multiple_files=True)
    if len(uploads)>5:
        st.warning("Можно загрузить максимум пять изображений. Используйте первые пять файлов.")
        uploads=uploads[:5]
    if uploads:
        cols=st.columns(min(5,len(uploads)))
        for i,file in enumerate(uploads):
            try: cols[i].image(file,caption=f"{i+1}. {file.name}",use_container_width=True)
            except Exception: cols[i].warning("Не удалось показать файл")
    if st.button("Создать предварительную раскадровку",type="primary",use_container_width=True):
        if not title.strip(): st.warning("Добавьте название книги.")
        else:
            st.session_state.storyboard=build_storyboard(title,synopsis,key_scenes,genre,duration)
            st.session_state.generated_for=title+synopsis+key_scenes+genre+str(duration)
            st.session_state.render_path=None
            st.rerun()
else:
    uploads=[]

if st.session_state.storyboard:
    st.divider()
    st.subheader("4. Предварительный просмотр раскадровки")
    st.write("Проверьте последовательность сцен, отредактируйте описания и назначьте изображения. Это режиссёрский план, а не сгенерированные кадры.")
    files=uploads if synopsis.strip() else []
    ref_options=["— Автоматически —"]+[f"{i+1}. {f.name}" for i,f in enumerate(files)]
    for i,scene in enumerate(st.session_state.storyboard):
        with st.expander(f"Кадр {i+1:02d} · {scene['role']} · {scene['seconds']} сек.",expanded=i==0):
            left,right=st.columns([1,2])
            with left:
                selected=st.selectbox("Изображение",ref_options,index=(ref_options.index(scene.get("reference")) if scene.get("reference") in ref_options else 0),key=f"ref_{i}")
                if selected!="— Автоматически —" and files:
                    file=files[ref_options.index(selected)-1]
                    st.image(file,use_container_width=True)
                scene["reference"]="" if selected=="— Автоматически —" else selected
            with right:
                scene["description"]=st.text_area("Содержание кадра",scene["description"],key=f"desc_{i}",height=85)
                scene["overlay"]=st.text_input("Текст на экране (необязательно)",scene.get("overlay",""),key=f"overlay_{i}")
                motion_keys=list(MOTIONS)
                current=scene.get("motion","slow_push")
                scene["motion"]=st.selectbox("Движение камеры",motion_keys,index=motion_keys.index(current) if current in motion_keys else 0,format_func=lambda x:MOTIONS[x],key=f"motion_{i}")
                scene["seconds"]=st.number_input("Длительность кадра, сек.",min_value=1.5,max_value=20.0,value=float(scene["seconds"]),step=.5,key=f"sec_{i}")
    st.session_state.storyboard=st.session_state.storyboard
    col_a,col_b=st.columns(2)
    with col_a:
        if st.button("Переместить последнюю сцену в начало"):
            st.session_state.storyboard=[st.session_state.storyboard[-1]]+st.session_state.storyboard[:-1]
            st.rerun()
    with col_b:
        if st.button("Сбросить раскадровку"):
            st.session_state.storyboard=[]; st.session_state.render_path=None; st.rerun()
    st.divider()
    st.subheader("5. Финальный монтаж")
    if st.button("🎞️ Собрать MP4",type="primary",use_container_width=True):
        if not files: st.error("Загрузите хотя бы одно изображение перед монтажом.")
        else:
            with st.spinner("FFmpeg монтирует сцены..."):
                try:
                    st.session_state.render_path=render_trailer(st.session_state.storyboard,files,aspect,duration,fps,title)
                except Exception as exc: st.error(f"Ошибка рендеринга: {exc}")
    if st.session_state.render_path and os.path.exists(st.session_state.render_path):
        st.video(st.session_state.render_path)
        with open(st.session_state.render_path,"rb") as f:
            st.download_button("Скачать MP4",f,file_name="book_trailer.mp4",mime="video/mp4",use_container_width=True)
else:
    st.info("Добавьте синопсис и нажмите «Создать предварительную раскадровку», чтобы увидеть план трейлера.")
