"""Curated built-in instrumental tracks released under CC0 1.0.

Tracks are downloaded on demand from the original public GitHub repository.
The app does not bundle large audio binaries in its source repository.
"""
from __future__ import annotations

from urllib.request import Request, urlopen

BUILTIN_TRACKS = {
    "signal_lost": {
        "label": "Кинематографичный саспенс — Signal Lost",
        "filename": "signal-lost.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/signal-lost.mp3",
        "mood": "Напряжение, тайна, нарастание конфликта",
        "genres": ["Триллер и детектив", "Ужасы", "Фантастика"],
    },
    "beneath": {
        "label": "Мрачная атмосфера — Beneath",
        "filename": "beneath.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/beneath.mp3",
        "mood": "Тёмная, тревожная, глубокая",
        "genres": ["Ужасы", "Фэнтези", "Триллер и детектив"],
    },
    "horizon": {
        "label": "Светлое приключение — Horizon Monolith",
        "filename": "horizon-monolith.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/horizon-monolith.mp3",
        "mood": "Воодушевляющая, масштабная",
        "genres": ["Приключения", "Исторический роман", "Фэнтези"],
    },
    "quiet_room": {
        "label": "Тихая атмосферная — Quiet Room",
        "filename": "quiet-room.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/quiet-room.mp3",
        "mood": "Спокойная, воздушная, созерцательная",
        "genres": ["Драма", "Романтика", "Исторический роман"],
    },
    "ash": {
        "label": "Тёмный минимализм — Ash",
        "filename": "ash.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/ash.mp3",
        "mood": "Сдержанная, холодная, драматичная",
        "genres": ["Ужасы", "Триллер и детектив", "Драма"],
    },
    "old_photos": {
        "label": "Ностальгия — Old Photos",
        "filename": "old-photos-outlands.mp3",
        "url": "https://raw.githubusercontent.com/farmmer938-lgtm/aeris-cc0-music/main/tracks/old-photos-outlands.mp3",
        "mood": "Меланхоличная, тёплая, ностальгическая",
        "genres": ["Романтика", "Драма"],
    },
}

def get_track(track_id: str) -> bytes:
    """Download a CC0 track only when the user selects it."""
    if track_id not in BUILTIN_TRACKS:
        raise ValueError("Неизвестная композиция.")
    item = BUILTIN_TRACKS[track_id]
    request = Request(item["url"], headers={"User-Agent": "BookTrailerStudio/1.0"})
    with urlopen(request, timeout=25) as response:
        data = response.read()
    if len(data) < 10_000:
        raise RuntimeError("Источник вернул слишком маленький аудиофайл.")
    return data
