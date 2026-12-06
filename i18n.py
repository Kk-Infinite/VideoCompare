import json
from pathlib import Path


LANGUAGES = {
    "zh-CN": "简体中文", "zh-TW": "繁體中文", "en": "English",
    "ru": "Русский", "fr": "Français", "ko": "한국어", "ja": "日本語",
}
catalog = {}


def set_language(code):
    global catalog
    path = Path(__file__).resolve().parent / "locales" / f"{code}.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))


def tr(key, **values):
    text = catalog.get(key, key)
    return text.format(**values) if values else text
