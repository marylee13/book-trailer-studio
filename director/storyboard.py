"""Transparent, editable storyboard planner; intentionally no AI dependency."""
from __future__ import annotations
from director.genre_profiles import GENRE_PROFILES

MOTIONS = {
    "slow_push":"Медленное приближение",
    "slow_pull":"Медленное отдаление",
    "pan_left":"Панорама влево",
    "pan_right":"Панорама вправо",
    "drift":"Едва заметное движение",
}
ROLE_SEQUENCE = ["Открывающий кадр","Знакомство с героем","Завязка","Развитие конфликта","Нарастание напряжения","Кульминационный образ","Финальный крючок","Атмосферная перебивка","Поворот сюжета","Титульный кадр"]
MOTION_SEQUENCE = ["slow_push","pan_left","slow_push","pan_right","slow_push","drift","slow_pull","pan_left","slow_push","slow_pull"]

def build_storyboard(title: str, synopsis: str, key_scenes: str, genre: str, duration: int) -> list[dict]:
    profile = GENRE_PROFILES.get(genre, GENRE_PROFILES["Драма"])
    supplied = [x.strip(" •-\t") for x in key_scenes.splitlines() if x.strip()]
    if supplied:
        descriptions = supplied[:10]
    else:
        descriptions = [
            "Атмосферное открытие: визуально представить мир истории",
            "Первое знакомство с главным персонажем",
            "Событие, которое нарушает привычный порядок",
            "Конфликт и препятствия становятся серьёзнее",
            "Нарастание напряжения без раскрытия развязки",
            "Самый интригующий образ и финальный крючок",
        ]
    count = len(descriptions)
    seconds = round(duration / count, 2)
    scenes = []
    for i, description in enumerate(descriptions):
        motion = MOTION_SEQUENCE[i % len(MOTION_SEQUENCE)]
        scenes.append({
            "role": ROLE_SEQUENCE[i] if i < len(ROLE_SEQUENCE) else f"Дополнительная сцена {i+1}",
            "description": description,
            "motion": motion,
            "motion_label": MOTIONS[motion],
            "seconds": seconds,
            "overlay": title if i == count - 1 else "",
            "palette": profile["palette"],
            "reference": "",
            "atmosphere": "fog" if profile["palette"] in ("fantasy","horror") else "particles" if profile["palette"]=="scifi" else "none",
        })
    return scenes
