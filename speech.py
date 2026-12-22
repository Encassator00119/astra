"""Подготовка текста для Silero: он умеет читать только русские буквы."""
import re

from num2words import num2words

UNITS = {"гб": "гигабайт гигабайта гигабайт", "gb": "гигабайт гигабайта гигабайт", "gib": "гигабайт гигабайта гигабайт",
         "мб": "мегабайт мегабайта мегабайт", "mb": "мегабайт мегабайта мегабайт", "mib": "мегабайт мегабайта мегабайт",
         "тб": "терабайт терабайта терабайт", "tb": "терабайт терабайта терабайт", "кб": "килобайт килобайта килобайт",
         "g": "гигабайт гигабайта гигабайт", "%": "процент процента процентов", "°c": "градус градуса градусов",
         "°": "градус градуса градусов", "ггц": "гигагерц гигагерца гигагерц"}
WORDS = {"linux": "линукс", "cachyos": "кэши о эс", "arch": "арч", "kde": "кэ дэ е", "plasma": "плазма", "python": "пайтон",
         "wi-fi": "вай фай", "wifi": "вай фай", "youtube": "ютуб", "telegram": "телеграм", "google": "гугл", "chrome": "хром",
         "steam": "стим", "discord": "дискорд", "firefox": "файрфокс", "vivaldi": "вивальди", "github": "гитхаб",
         "bluetooth": "блютуз", "windows": "виндоус", "nvidia": "энвидиа", "intel": "интел", "minecraft": "майнкрафт",
         "ok": "окей", "home": "хоум", "cpu": "процессор", "gpu": "видеокарта", "obsidian": "обсидиан", "django": "джанго",
         "ram": "оперативная память", "usb": "ю эс би", "ssd": "эс эс дэ", "pacman": "пакман"}
PAIRS = [("sch", "ш"), ("sh", "ш"), ("ch", "ч"), ("th", "т"), ("ph", "ф"), ("oo", "у"), ("ee", "и"), ("ck", "к"), ("qu", "кв")]
LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz", "а б к д е ф г х и дж к л м н о п к р с т у в в кс и з".split()))
SPELL = dict(zip("abcdefghijklmnopqrstuvwxyz",
                 "эй|би|си|ди|и|эф|джи|эйч|ай|джей|кей|эл|эм|эн|оу|пи|кью|ар|эс|ти|ю|ви|дабл ю|икс|вай|зед".split("|")))


def number(text):
    text = text.replace(",", ".")
    if text.count(".") > 1:                       # версия: 7.3.9
        return " точка ".join(num2words(int(x), lang="ru") for x in text.split("."))
    if "." in text:
        a, b = text.split(".")
        return f"{num2words(int(a), lang='ru')} и {num2words(int(b), lang='ru')}"
    return num2words(int(text), lang="ru") if len(text) < 13 else " ".join(num2words(int(c), lang="ru") for c in text)


def with_unit(m):
    n, forms = m[1], UNITS[m[2].lower()].split()
    if "." in n or "," in n:
        return f" {number(n)} {forms[1]} "
    i = int(n)
    k = 2 if 10 < i % 100 < 20 else 0 if i % 10 == 1 else 1 if 1 < i % 10 < 5 else 2
    return f" {number(n)} {forms[k]} "


def latin(m):
    w = m[0].lower()
    if w in WORDS:
        return WORDS[w]
    if len(w) < 3 or not re.search("[aeiouy]", w):
        return " ".join(SPELL[c] for c in w if c in SPELL)
    for a, b in PAIRS:
        w = w.replace(a, b)
    return "".join(LETTERS.get(c, c) for c in w)


def readable(text):
    text = re.sub(r"https?://\S+", "ссылка", text)
    units = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
    text = re.sub(rf"(\d+(?:[.,]\d+)?)\s*({units})(?![A-Za-zА-Яа-яё])", with_unit, text, flags=re.I)
    text = re.sub(r"(\d{1,2}):(\d{2})(?!\d)", r"\1 \2", text)
    text = re.sub(r"\d+(?:[.,]\d+)*", lambda m: f" {number(m[0])} ", text)
    text = re.sub(r"(?<=\w)\.(?=[A-Za-z])", " точка ", text)
    text = re.sub(r"[Ww]i-[Ff]i|[A-Za-z]+", latin, text)
    text = re.sub(r"(?<!\w)-|-(?!\w)", " ", text)  # дефис вне слова
    text = text.replace("/", " ").replace("_", " ").replace("+", " плюс ").replace("=", " равно ")
    text = re.sub(r"[^А-Яа-яЁё.,!?…:;\- —]", " ", text)
    text = re.sub(r"\s+([.,!?…:;])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def chunks(text, limit=600):
    out = [""]
    for s in re.split(r"(?<=[.!?…])\s+", text):
        for piece in (s[i:i + limit] for i in range(0, len(s), limit)):
            if len(out[-1]) + len(piece) > limit:
                out.append("")
            out[-1] = f"{out[-1]} {piece}".strip()
    return [x for x in out if re.search("[а-яё]", x, re.I)]
