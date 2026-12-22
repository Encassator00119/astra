# Астра (Табакошка)

Локальный голосовой помощник для Linux (KDE Plasma). Всё работает на компьютере, без облака:

- **Распознавание речи:** [faster-whisper](https://github.com/SYSTRAN/faster-whisper), модель `whisper-small`
- **Мозг:** [Ollama](https://ollama.com), модель `astra`
- **Голос:** [Silero TTS](https://github.com/snakers4/silero-models) (`v5_5_ru`) и голоса [Piper](https://github.com/rhasspy/piper)
- **Питомец на рабочем столе:** PySide6 (`pet.py`)

Астра умеет выполнять команды на компьютере через `run_command`. Каждую команду пользователь подтверждает сам.

## Файлы

| Файл | Что делает |
|---|---|
| `astra.py` | Основная логика: запись голоса, Whisper, запросы к Ollama, озвучка |
| `listen.py` | Прослушивание микрофона и определение речи (VAD) |
| `speech.py` | Подготовка текста к озвучке |
| `pet.py`, `girl.py` | Питомец на рабочем столе |
| `kwin-watch.js` | Скрипт KWin для отслеживания окон |

## Установка

```bash
python -m venv venv
venv/bin/pip install -r requirements.txt
```

Модели в репозиторий не входят, их нужно скачать отдельно и положить рядом со скриптами:

- `whisper-small/` — модель faster-whisper `small` (CTranslate2)
- `silero/v5_5_ru.pt` — Silero TTS для русского языка
- `voices/` — голоса Piper (`ru_RU-irina-medium`, `ru_RU-natasha-medium`)

Ещё нужна установленная Ollama с моделью `astra`.

## Запуск

```bash
venv/bin/python pet.py
```

## Лицензия

[MIT](LICENSE)
