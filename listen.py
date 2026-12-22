"""Постоянное слушание: ловит имя и сам определяет конец фразы. Звук живёт только в памяти."""
import collections, re, subprocess, threading, time
from difflib import SequenceMatcher

import numpy as np

RATE = 16000
BLOCK = 4096                               # 0,26 секунды
STEP = BLOCK / RATE
NAME = "табакошка"
PAUSE = {"name": 0.75, "command": 1.25, "followup": 1.0}   # сколько тишины считать концом фразы
LONGEST = {"name": 14, "command": 40, "followup": 30}      # предел длины фразы
PATIENCE = 8                               # сколько ждать вопроса после имени
FOLLOWUP = 10                              # сколько после ответа слушать продолжение без имени


def after_name(text):
    """None - имени нет; иначе то, что сказано кроме имени (может быть пусто)."""
    words = list(re.finditer(r"[а-яёa-z]+", text.lower()))
    for i in range(len(words)):
        for n in (1, 2):
            group = words[i:i + n]
            joined = "".join(w[0] for w in group)
            if len(group) < n or not 7 <= len(joined) <= 12 or SequenceMatcher(None, joined, NAME).ratio() < 0.75:
                continue
            if n == 2 and not joined.startswith("таб"):    # «там кошка» - не имя
                continue
            before, after = text[:group[0].start()].strip(" ,.!?-"), text[group[-1].end():].strip(" ,.!?-")
            if i <= 2 and (after or i == 0):
                return after
            if i + n == len(words):        # «Который час, Табакошка?»
                return before if len(before.split()) > 1 else ""
    return None


def microphone():
    while True:
        p = subprocess.Popen(["pw-record", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "s16", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while len(raw := p.stdout.read(BLOCK * 2)) == BLOCK * 2:
                yield np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        finally:
            p.kill()
            p.wait()
        time.sleep(2)                      # микрофон отключили - пробуем снова


class Listener(threading.Thread):
    """mode: off - микрофон закрыт, deaf - не слушаем (говорит сама), name - ждём имя, command - ждём вопрос,
    followup - после ответа ждём продолжение разговора без имени."""
    def __init__(self, heard, source=microphone):
        super().__init__(daemon=True)
        from faster_whisper.vad import get_vad_model
        self.vad, self.heard, self.source = get_vad_model(), heard, source
        self.mode, self.turn, self.hurry = "off", 0, False
        self.wake = threading.Event()

    def set_mode(self, mode):
        self.mode, self.hurry = mode, False
        self.turn += 1                     # забыть всё, что накоплено
        self.wake.set() if mode != "off" else self.wake.clear()

    def finish(self):
        self.hurry = True

    def speech(self, recent):
        audio = np.concatenate(recent)
        peak = float(np.abs(audio).max())
        if peak < 0.004:
            return False
        probs = np.asarray(self.vad(audio * min(0.5 / peak, 12))).reshape(-1)
        return float(np.sort(probs[-8:])[-3]) > 0.5

    def run(self):
        while True:
            self.wake.wait()
            stream = self.source()
            self.follow(stream)
            stream.close()

    def follow(self, stream):
        recent, phrase = collections.deque(maxlen=4), None
        quiet = waited = 0.0
        turn = self.turn
        for block in stream:
            mode = self.mode
            if mode == "off":
                return
            if turn != self.turn or mode == "deaf":
                turn, phrase, quiet, waited = self.turn, None, 0.0, 0.0
                recent.clear()
                if mode == "deaf":
                    continue
            recent.append(block)
            talking = self.speech(recent)
            if phrase is None:
                waited += STEP
                if talking:
                    phrase, quiet = list(recent)[-3:], 0.0
                elif mode == "command" and (waited > PATIENCE or self.hurry):
                    self.mode = "deaf"
                    self.heard("timeout", None)
                elif mode == "followup" and waited > FOLLOWUP:
                    self.mode = "deaf"
                    self.heard("followup_end", None)
                continue
            phrase.append(block)
            quiet = 0.0 if talking else quiet + STEP
            if quiet >= PAUSE[mode] or len(phrase) * STEP >= LONGEST[mode] or (self.hurry and mode == "command"):
                audio, phrase = np.concatenate(phrase), None
                if mode in ("command", "followup"):
                    self.mode = "deaf"
                self.heard(mode, audio)
