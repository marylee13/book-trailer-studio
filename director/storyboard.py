"""Rule-based trailer direction: turn a synopsis into a compact story arc."""
from __future__ import annotations
import re
from director.genre_profiles import GENRE_PROFILES

MOTIONS = {
    "slow_push": "Кинематографичное приближение",
    "slow_pull": "Отдаление с раскрытием пространства",
    "pan_left": "Панорама влево",
    "pan_right": "Панорама вправо",
    "drift": "Плавное движение",
}
ROLE_SEQUENCE = ["Хук", "Мир истории", "Герой", "Завязка", "Конфликт", "Нарастание", "Финальный крючок"]
MOTION_SEQUENCE = ["slow_push", "slow_pull", "pan_left", "slow_push", "pan_right", "slow_push", "slow_pull"]


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text.strip())
    chunks = re.split(r"(?<=[.!?…])\s+", text)
    return [x.strip(" \n\t—–") for x in chunks if len(x.strip()) >= 24]


def build_storyboard(title: str, synopsis: str, key_scenes: str, genre: str, duration: int) -> list[dict]:
    profile = GENRE_PROFILES.get(genre, GENRE_PROFILES["Драма"])
    supplied = [x.strip(" •-\t") for x in key_scenes.splitlines() if x.strip()]
    sentences = _sentences(synopsis)
    beats = supplied[:7] if supplied else sentences[:7]
    if not beats:
        beats = ["Мир истории", "Главный персонаж", "Событие, которое меняет привычную жизнь", "Главный конфликт", "Цена выбора", "Опасность приближается", "Вопрос, на который хочется узнать ответ"]
    if not supplied and len(beats) < 5:
        beats += ["История подходит к точке невозврата", "Но главный ответ пока скрыт"][:5-len(beats)]
    beats = beats[:7]
    weights = [0.9, 1.0, 1.0, 1.15, 1.2, 1.0, 0.85][:len(beats)]
    total = sum(weights)
    scenes = []
    for i, description in enumerate(beats):
        motion = MOTION_SEQUENCE[i % len(MOTION_SEQUENCE)]
        scenes.append({
            "role": ROLE_SEQUENCE[i],
            "description": description,
            "motion": motion,
            "motion_label": MOTIONS[motion],
            "seconds": round(duration * weights[i] / total, 2),
            "overlay": title if i == len(beats)-1 else "",
            "palette": profile["palette"],
            "reference": "",
            "atmosphere": "fog" if profile["palette"] in ("fantasy", "horror") else "particles" if profile["palette"] == "scifi" else "none",
        })
    return scenes
