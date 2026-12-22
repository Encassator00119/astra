"""Найти программу, игру Steam или папку по тому, как её назвал хозяин: «телеграм», «проводник», «дота», «загрузки»."""
import configparser, re, subprocess
from difflib import SequenceMatcher
from pathlib import Path

HOME = Path.home()
DESKTOP_DIRS = [HOME / ".local/share/applications", Path("/usr/share/applications"),
                HOME / ".local/share/flatpak/exports/share/applications", Path("/var/lib/flatpak/exports/share/applications")]
STEAM = HOME / ".local/share/Steam/steamapps"
# Как люди называют то, что называется иначе.
SYNONYMS = {
    "проводник": "dolphin", "файлы": "dolphin", "файловый менеджер": "dolphin",
    "настройки": "systemsettings", "параметры": "systemsettings", "параметры системы": "systemsettings",
    "терминал": "konsole", "консоль": "konsole", "командная строка": "konsole", "кмд": "konsole",
    "калькулятор": "kcalc", "блокнот": "kate", "текстовый редактор": "kate",
    "скриншот": "spectacle", "снимок экрана": "spectacle", "магазин": "discover", "магазин приложений": "discover",
    "браузер": "vivaldi", "ютуб": "https://youtube.com", "youtube": "https://youtube.com",
    "cs": "counter-strike 2", "cs2": "counter-strike 2", "dota": "dota 2", "кс": "counter-strike 2", "кс2": "counter-strike 2", "кс 2": "counter-strike 2", "контра": "counter-strike 2",
    "стим": "steam", "фаерфокс": "firefox", "файрфокс": "firefox", "фаирфокс": "firefox",
    "ворд": "libreoffice writer", "эксель": "libreoffice calc", "телега": "telegram", "обсидиан": "obsidian",
    "дота": "dota 2", "дота 2": "dota 2", "дота2": "dota 2", "майнкрафт": "tlauncher",
}
FOLDERS = {"DOWNLOAD": ["загрузки", "закачки", "downloads"], "DOCUMENTS": ["документы", "documents"],
           "PICTURES": ["изображения", "картинки", "фото", "фотографии", "pictures"], "MUSIC": ["музыка", "music"],
           "VIDEOS": ["видео", "videos"], "DESKTOP": ["рабочий стол", "desktop"]}
LAT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
               ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "i", "k", "l", "m", "n", "o", "p", "r", "s", "t",
                "u", "f", "h", "c", "ch", "sh", "sh", "", "y", "", "e", "u", "ya"]))


def norm(text):
    text = re.sub(r"[^\w ]+", " ", text.lower().replace("ё", "е"))
    return re.sub(r"\s+", " ", text).strip()


def latin(text):
    return "".join(LAT.get(c, c) for c in norm(text))


def desktop_entries():
    seen = {}
    for folder in DESKTOP_DIRS:
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.desktop")):
            if path.name in seen:
                continue
            cp = configparser.RawConfigParser(strict=False, interpolation=None)
            cp.optionxform = str
            try:
                cp.read(path, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if e.get("Type") != "Application" or e.get("NoDisplay") == "true" or e.get("Hidden") == "true":
                continue
            names = [e.get(k, "") for k in ("Name", "Name[ru]", "GenericName", "GenericName[ru]")]
            words = (e.get("Keywords[ru]", "") + ";" + e.get("Keywords", "")).split(";")
            run = e.get("Exec") or ""
            # Ярлыки игр Steam запускают «steam steam://...»: по имени программы их не ищем, иначе «стим» найдёт игру.
            exe = "" if "steam://" in run else Path((run or "x").split()[0]).name
            seen[path.name] = {"kind": "app", "id": path.stem, "title": e.get("Name[ru]") or e.get("Name", path.stem),
                               "names": [n for n in names + [path.stem.split(".")[-1], exe] if n],
                               "words": [w for w in words if w]}
    return list(seen.values())


def steam_games():
    games = []
    for f in STEAM.glob("appmanifest_*.acf"):
        text = f.read_text(errors="replace")
        m, i = re.search(r'"name"\s+"([^"]+)"', text), re.search(r'"appid"\s+"(\d+)"', text)
        if m and i and not re.search(r"(?i)runtime|redistributable|proton", m.group(1)):
            games.append({"kind": "game", "id": i.group(1), "title": m.group(1), "names": [m.group(1)], "words": []})
    return games


def folders():
    out = []
    for key, names in FOLDERS.items():
        path = subprocess.run(["xdg-user-dir", key], capture_output=True, text=True).stdout.strip()
        if path:
            out.append({"kind": "folder", "id": path, "title": Path(path).name, "names": names, "words": []})
    return out


def score(query, item):
    q, ql = norm(query), latin(query)
    best = 0.0
    for name in item["names"]:
        n, nl = norm(name), latin(name)
        if q == n or ql == nl:
            return 1.0
        if q and (q in n.split() or ql in nl.split()):
            best = max(best, 0.9)
        best = max(best, SequenceMatcher(None, q, n).ratio(), SequenceMatcher(None, ql, nl).ratio() - 0.03)
    if any(q == norm(w) for w in item["words"]):
        best = max(best, 0.8)
    return best


def find(query, need=0.75):
    """Лучшее совпадение (или None) и пара близких вариантов для подсказки. need - насколько точно должно совпасть."""
    query = SYNONYMS.get(norm(query), query)
    if query.startswith("https://"):
        return {"kind": "url", "id": query, "title": query}, []
    items = folders() + steam_games() + desktop_entries()
    ranked = sorted(((score(query, it), it) for it in items), key=lambda x: -x[0])
    good = ranked[0][1] if ranked and ranked[0][0] >= need else None
    return good, [it["title"] for s, it in ranked[:3] if s >= 0.5]


def command(item):
    if item["kind"] == "app":
        return ["gtk-launch", item["id"]]
    if item["kind"] == "game":
        return ["xdg-open", f"steam://rungameid/{item['id']}"]
    return ["xdg-open", item["id"]]
