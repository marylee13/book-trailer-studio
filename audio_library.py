"""Curated built-in instrumental soundtrack catalogue.

The tracks are released under CC0 1.0 by the upstream author. They are
downloaded on demand so the app repository does not contain multi-megabyte
binary files.
"""
from __future__ import annotations

from urllib.request import Request, urlopen

_SOURCE = "https://raw.githubusercontent.com/uncle-sheepsky/duru-ai-cc0-bgm/main/mp3/"

BUILTIN_TRACKS = {
    "nocturne": {
        "label": "Тёплая кинематографичная — Warm Milk Nocturne",
        "filename": "duru-zoneout-11-warm-milk-nocturne.mp3",
        "url": _SOURCE + "duru-zoneout-11-warm-milk-nocturne.mp3",
        "mood": "Мягкая, эмоциональная, фортепиано и струнные",
        "genres": ["Романтика", "Драма", "Исторический роман"],
    },
    "pillow_waltz": {
        "label": "Сказочная — Pillow Waltz",
        "filename": "duru-zoneout-04-pillow-waltz.mp3",
        "url": _SOURCE + "duru-zoneout-04-pillow-waltz.mp3",
        "mood": "Музыкальная шкатулка и арфа, ощущение сказки",
        "genres": ["Фэнтези", "Романтика", "Исторический роман"],
    },
    "galaxy": {
        "label": "Таинственная — Galaxy Spin",
        "filename": "duru-bed-galaxy-spin.mp3",
        "url": _SOURCE + "duru-bed-galaxy-spin.mp3",
        "mood": "Орган, кларнет и флейта; масштабная загадочная атмосфера",
        "genres": ["Фантастика", "Фэнтези", "Приключения"],
    },
    "shooting_star": {
        "label": "Волшебная — Shooting-Star Whistle",
        "filename": "duru-zoneout-16-shootingstar-whistle.mp3",
        "url": _SOURCE + "duru-zoneout-16-shootingstar-whistle.mp3",
        "mood": "Невесомая, воздушная, арфа и колокольчики",
        "genres": ["Фэнтези", "Приключения", "Романтика"],
    },
    "orchestral": {
        "label": "Оркестровая — Duru Reacts",
        "filename": "duru-reacts.mp3",
        "url": _SOURCE + "duru-reacts.mp3",
        "mood": "Мелодичная оркестровая фактура, маримба и струнные",
        "genres": ["Приключения", "Драма", "Исторический роман"],
    },
    "blackhole": {
        "label": "Космическая — Black Hole",
        "filename": "hyak-ep4-blackhole.mp3",
        "url": _SOURCE + "hyak-ep4-blackhole.mp3",
        "mood": "Электронная, загадочная, для необычных миров",
        "genres": ["Фантастика", "Триллер и детектив"],
    },
}

def get_track(track_id: str) -> bytes:
    """Download a CC0 track only when the user selects it."""
    if track_id not in BUILTIN_TRACKS:
        raise ValueError("Неизвестная композиция.")
    item = BUILTIN_TRACKS[track_id]
    request = Request(item["url"], headers={"User-Agent": "BookTrailerStudio/1.0"})
    with urlopen(request, timeout=30) as response:
        data = response.read()
    if len(data) < 10_000:
        raise RuntimeError("Источник вернул слишком маленький аудиофайл.")
    return data
