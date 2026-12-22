"""Астра на рабочем столе. Скажи «Табакошка» и вопрос. Можно и нажать на неё.
Свободный рабочий стол: гуляет. Открыто окно: сидит маленькая над панелью. Полный экран: прячется."""
import json, os, queue, random, re, sys, threading, time
from difflib import SequenceMatcher

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")  # в Wayland окно не может само держаться поверх других
from PySide6.QtCore import ClassInfo, QLockFile, QObject, QRect, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface
from PySide6.QtGui import QAction, QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QInputDialog, QLabel, QMenu, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

import astra
import girl
import listen

INK, PAPER = QColor("#111"), QColor("#fff")
TOP = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool


class Signals(QObject):
    state = Signal(str)
    say = Signal(str)
    ask = Signal(str)


def bedtime(text):
    """«Спи», «иди спать» и похожее, даже если расслышано неточно."""
    words = [w for w in re.findall(r"[а-яё]+", text.lower())
             if w not in ("иди", "ложись", "давай", "пора", "пожалуйста", "всё", "а", "ну", "теперь")]
    return len(words) == 1 and any(SequenceMatcher(None, words[0], w).ratio() >= 0.8 for w in ("спать", "спи", "засыпай", "поспи"))


BORED = ["Скучно... Может, поиграем?", "Мрр. Я тут, если что.", "*зевает* Ты там чем занят?",
         "Хм, а что если вздремнуть?", "Эй, не забывай пить воду.", "Ты давно не делал перерыв, между прочим.",
         "Я тут подумала... нет, забыла.", "*потягивается*"]
GRABBED = ["Эй! Куда несёшь?", "Ай, лапы!", "Мя-а-у! Аккуратнее!", "Полетели?"]
DROPPED = ["Ну вот. Спасибо, что не уронил.", "Фух. Тут тоже ничего.", "Ладно, тут посижу.", "Хм, новое место."]


def greeting():
    hour = time.localtime().tm_hour
    if 5 <= hour < 12:
        return random.choice(["Доброе утро!", "Утречко... *зевает*"])
    if 12 <= hour < 18:
        return random.choice(["Привет!", "О, ты тут. Привет!"])
    if 18 <= hour < 23:
        return random.choice(["Добрый вечер!", "Вечер, мрр."])
    return random.choice(["Ты чего не спишь?", "Ночь же... Ну привет."])


class Worker(threading.Thread):
    """Вся долгая работа идёт здесь, чтобы персонаж не замирал."""
    def __init__(self, sig, voice=None):
        super().__init__(daemon=True)
        self.sig, self.voice, self.jobs = sig, voice, queue.Queue()
        self.answered, self.listener, self.waiting = threading.Event(), None, False
        self.asleep = False
        self.keep_talking = False
        self.setting = astra.HOME / "listen.txt"
        self.hands_free = not self.setting.exists() or self.setting.read_text().strip() != "off"
        self.allowed, self.history = False, []

    def heard(self, kind, audio):
        if kind != "name" or self.jobs.qsize() < 2:
            self.jobs.put((kind, audio))

    def expect(self, words):
        """Ждать вопрос. Конец фразы слушатель определит сам."""
        self.waiting = True
        self.sig.state.emit("listen")
        self.sig.say.emit(words)
        self.listener.set_mode("command")

    def fall_asleep(self):
        """Микрофон закрыт, модель выгружена. Разбудить можно только нажатием."""
        self.asleep = True
        self.sig.say.emit("Спокойной ночи. Нажми на меня, чтобы разбудить.")
        self.sig.state.emit("sleep")
        try:
            astra.api("/api/generate", {"model": astra.MODEL, "keep_alive": 0}, timeout=5)
        except OSError:
            pass

    def rest(self):
        self.listener.set_mode("name" if self.hands_free and not self.asleep else "off")

    def ask(self, command):
        self.answered.clear()
        self.allowed = False
        self.sig.state.emit("ask")
        self.sig.ask.emit(command)
        self.answered.wait()
        self.sig.state.emit("think")
        return self.allowed

    def run(self):
        while True:
            try:
                self.sig.state.emit("think")
                self.sig.say.emit("Просыпаюсь...")
                astra.ensure_ollama()
                self.voice = self.voice or astra.Voice()
                if self.listener is None:
                    self.listener = listen.Listener(self.heard)
                    self.listener.start()
                break
            except (SystemExit, Exception) as e:
                self.fail(f"{e} Нажми на меня, попробую ещё раз.")
                self.jobs.get()
        self.sig.say.emit(greeting() + (" Позови «Табакошка», если что." if self.hands_free else " Нажми на меня, если что."))
        self.sig.state.emit("idle")
        self.rest()
        while True:
            kind, text = self.jobs.get()
            if kind == "quit":
                return
            if self.asleep and kind == "name":
                continue                       # услышано до засыпания
            self.waiting = self.asleep = False
            try:
                if kind != "name":
                    self.listener.set_mode("deaf")
                self.handle(kind, text)
            except Exception as e:
                while self.history and self.history.pop()["role"] != "user":
                    pass
                self.fail(str(e))
            if not self.waiting and self.listener.mode == "deaf":
                time.sleep(0.4)            # не принять за вопрос хвост своего голоса
                if self.keep_talking and self.hands_free and not self.asleep:
                    self.sig.state.emit("listen")
                    self.listener.set_mode("followup")
                else:
                    self.rest()
            self.keep_talking = False

    def fail(self, text):
        self.sig.state.emit("confused")
        self.sig.say.emit(f"Чё-то сломалось: {text}")

    def handle(self, kind, text):
        audio = text
        if kind in ("hands_free", "reset", "speaker", "sleep", "text"):
            self.keep_talking = False
        if kind == "hands_free":
            self.hands_free = text
            self.setting.write_text("on" if text else "off")
            self.sig.say.emit("Теперь откликаюсь на имя." if text else "Микрофон выключила. Чтобы поговорить, нажми на меня.")
            self.sig.state.emit("idle")
            return
        if kind == "reset":
            self.history.clear()
            self.sig.say.emit("Начинаем сначала.")
            self.sig.state.emit("idle")
            return
        if kind == "speaker":
            self.voice.choose(text)
            line = "Привет! Теперь я говорю вот так. Тебе нравится?"
            self.sig.say.emit(line)
            self.sig.state.emit("talk")
            self.voice.say(line)
            self.sig.state.emit("idle")
            return
        if kind == "sleep":
            self.fall_asleep()
            return
        if kind == "wake":
            self.sig.say.emit("Мрр... Проснулась.")
            self.sig.state.emit("idle")
            return
        if kind == "timeout":
            self.sig.say.emit("Ладно. Позови, если что.")
            self.sig.state.emit("idle")
            return
        if kind == "open":
            self.expect("Слушаю.")
            return
        if kind == "followup_end":
            self.sig.state.emit("idle")        # разговор закончился, снова ждём имя
            return
        maybe_not_me = False
        if kind == "name":
            short = len(audio) <= 8 * listen.RATE      # короткую фразу распознаём один раз, сразу целиком
            heard = self.voice.recognize(audio if short else audio[:5 * listen.RATE], fast=True)
            text = listen.after_name(heard)
            if text is None:
                done = astra.quick_action(heard, strict=True) if heard else None   # команда без имени
                if done:
                    self.listener.set_mode("deaf")
                    self.sig.say.emit(f"Ты: {heard}\n{done}")
                    self.sig.state.emit("happy")
                return
            self.listener.set_mode("deaf")
            self.sig.state.emit("think")
            astra.warm_up()
            if not short:
                text = listen.after_name(self.voice.recognize(audio)) or text
            if not text:
                self.expect("Мяу? Слушаю.")
                return
        if kind == "followup":
            self.sig.state.emit("think")
            heard = self.voice.recognize(audio, fast=True)
            text = listen.after_name(heard)
            if text is None:
                text, maybe_not_me = heard, True
            elif not text:
                self.expect("Мяу? Слушаю.")
                return
            if not text.strip():
                self.sig.state.emit("idle")        # шум без слов - разговор окончен
                return
        if kind == "command":
            self.sig.state.emit("think")
            astra.warm_up()
            text = self.voice.recognize(audio)
            text = listen.after_name(text) or text
            if not text:
                self.sig.state.emit("confused")
                self.sig.say.emit("Чё? Не расслышала.")
                return
        if bedtime(text):
            self.fall_asleep()
            return
        self.sig.state.emit("think")
        if not maybe_not_me:
            self.sig.say.emit(f"Ты: {text}")
        self.history.append({"role": "user", "content": text})
        astra.trim(self.history)
        start = len(self.history)
        answer = astra.think(self.history, self.ask, maybe_not_me=maybe_not_me)
        if answer is None:                     # говорили не с ней
            self.sig.state.emit("idle")
            return
        answer = answer or "Не знаю, что сказать."
        if maybe_not_me:
            self.sig.say.emit(f"Ты: {text}")
        self.sig.say.emit(answer)
        self.sig.state.emit("talk")
        self.voice.say(answer)
        done = [m["content"] for m in self.history[start:] if m["role"] == "tool"]
        self.sig.state.emit("happy" if done and all(d.startswith("Код выхода: 0") for d in done) else "idle")
        self.keep_talking = True               # ещё немного слушать без имени


class Bubble(QWidget):
    def __init__(self):
        super().__init__(None, TOP)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("QWidget{color:#111;font-size:14px} QPlainTextEdit{background:#f1f1f1;border:0;"
                           "font-family:monospace} QPushButton{background:#eee;border:2px solid #111;"
                           "border-radius:9px;padding:5px 14px} QPushButton:hover{background:#ddd}")
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        self.label = QLabel(textFormat=Qt.PlainText, wordWrap=True)
        self.code = QPlainTextEdit(readOnly=True)
        self.code.setFixedHeight(90)
        self.yes, self.no = QPushButton("Выполнить"), QPushButton("Нет")
        for b in (self.yes, self.no):
            b.setFocusPolicy(Qt.NoFocus)
        row = QHBoxLayout()
        row.addWidget(self.yes)
        row.addWidget(self.no)
        for w in (self.label, self.code):
            box.addWidget(w)
        box.addLayout(row)
        self.setFixedWidth(320)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(INK, 3))
        p.setBrush(PAPER)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 16, 16)

    def show_text(self, text, command=None):
        self.label.setText(text)
        for w in (self.code, self.yes, self.no):
            w.setVisible(command is not None)
        self.code.setPlainText(command or "")
        self.show()
        self.adjustSize()


WATCH = """
const PID = %d;
function report() {
    const wins = workspace.windowList().filter(w => w.normalWindow && !w.minimized && w.pid !== PID
        && (w.onAllDesktops || w.desktops.includes(workspace.currentDesktop)));
    const list = workspace.screens.map(s => {
        const a = workspace.clientArea(KWin.MaximizeArea, s, workspace.currentDesktop), g = s.geometry;
        const here = wins.filter(w => w.output === s);
        return {screen: [g.x, g.y], area: [a.x, a.y, a.width, a.height].map(Math.round),
                busy: here.length > 0, full: here.some(w => w.fullScreen)};
    });
    callDBus("org.astra.Pet", "/pet", "org.astra.Pet", "windows", JSON.stringify(list));
}
function follow(w) {
    for (const s of ["minimizedChanged", "fullScreenChanged", "outputChanged", "desktopsChanged"])
        if (w[s]) w[s].connect(report);
}
workspace.windowList().forEach(follow);
workspace.windowAdded.connect(w => { follow(w); report(); });
workspace.windowRemoved.connect(report);
workspace.currentDesktopChanged.connect(report);
workspace.screensChanged.connect(report);
report();
"""


@ClassInfo({"D-Bus Interface": "org.astra.Pet"})
class Desktop(QObject):
    """Узнаёт у KWin, есть ли на экране открытые окна. Названия и содержимое окон не читает."""
    changed = Signal(list)

    def start(self):
        bus = QDBusConnection.sessionBus()
        bus.registerService("org.astra.Pet")
        bus.registerObject("/pet", self, QDBusConnection.RegisterOption.ExportAllSlots)
        path = astra.HOME / "kwin-watch.js"
        path.write_text(WATCH % os.getpid())
        self.kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
        self.stop()
        number = self.kwin.call("loadScript", str(path), "astra_watch").arguments()
        if number and isinstance(number[0], int) and number[0] >= 0:
            QDBusInterface("org.kde.KWin", f"/Scripting/Script{number[0]}", "org.kde.kwin.Script", bus).call("run")

    def stop(self):
        self.kwin.call("unloadScript", "astra_watch")

    @Slot(str)
    def windows(self, text):
        self.changed.emit(json.loads(text))


BIG, SMALL = 0.62, 0.30   # размер на рабочем столе и над панелью
MAX_FPS = 80 
SPEED = 70                # пикселей в секунду


class Pet(QWidget):
    def __init__(self, voice=None, start=True):
        super().__init__(None, TOP)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Астра")
        now = time.time()
        self.state, self.since, self.t0, self.press = "think", now, now, None
        self.last, self.rest, self.target, self.flip = now, now + 4, None, False
        self.scale, self.small, self.hidden = BIG, False, False
        self.chat_at = now + random.uniform(240, 600)   # когда сама что-нибудь скажет от скуки
        self.screen_at = QApplication.primaryScreen().geometry().topLeft()
        self.area = QRect(QApplication.primaryScreen().availableGeometry())
        self.fx = float(self.area.right() - 300)     # середина персонажа по горизонтали
        self.fy = float(self.area.bottom() + 1)      # где ноги
        self.bubble = Bubble()
        self.sig = Signals()
        self.sig.state.connect(self.set_state)
        self.sig.say.connect(self.on_say)
        self.sig.ask.connect(self.on_ask)
        self.worker = Worker(self.sig, voice)
        self.bubble.yes.clicked.connect(lambda: self.answer(True))
        self.bubble.no.clicked.connect(lambda: self.answer(False))
        self.settle()
        self.timer = QTimer(self, timeout=self.tick)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(self.frame())
        if start:
            self.worker.start()

    def frame(self):
        """Миллисекунд на кадр: по частоте экрана, но не меньше 60 кадров; во сне реже, чтобы не тратить заряд."""
        if self.hidden:
            return 250
        if self.state == "sleep":
            return 40
        hz = max(60, min(self.screen().refreshRate(), MAX_FPS))
        return max(1, int(1000 / hz))

    def set_state(self, state):
        self.state, self.since = state, time.time()

    def on_windows(self, screens):
        for s in screens:
            if s["screen"] == [self.screen_at.x(), self.screen_at.y()]:
                self.area = QRect(*s["area"])
                self.small, self.target = s["busy"], None
                if s["full"] != self.hidden:
                    self.hidden = s["full"]
                    self.setVisible(not self.hidden)
                    if not self.worker.asleep and self.worker.listener is not None:
                        # игра на весь экран: отдать видеопамять игре; вышли из игры - загрузить модель заранее
                        astra.KEEP_ALIVE = "1m" if self.hidden else -1   # в игре после ответа держать недолго
                        astra.warm_up(keep=0 if self.hidden else None)
                    if self.hidden and self.state != "ask":
                        self.bubble.hide()

    def settle(self):
        """Поставить окно по положению ног и размеру."""
        w, h = round(300 * self.scale), round(420 * self.scale)
        self.fx = min(max(self.fx, self.area.left() + w / 2), self.area.right() + 1 - w / 2)
        rect = QRect(round(self.fx - w / 2), round(self.fy - h), w, h)
        if rect != self.geometry():
            self.setFixedSize(w, h)
            self.move(rect.topLeft())
            if self.bubble.isVisible():
                self.place()

    def tick(self):
        if self.timer.interval() != self.frame():
            self.timer.start(self.frame())
        now = time.time()
        dt, self.last = min(now - self.last, 0.1), now
        age = now - self.since
        if self.state in ("happy", "confused") and age > 4:
            self.set_state("idle")
        elif self.state == "sleep" and age > 6:
            self.bubble.hide()
        elif self.state == "idle":
            if age > (6 if self.small else 10):
                self.bubble.hide()
            if age > 180:
                self.set_state("sleep")
            elif now > self.chat_at and not self.small and not self.hidden and self.worker.listener is not None:
                self.on_say(random.choice(BORED))
                self.set_state("idle")         # сказала - снова отсчёт до сна
                self.chat_at = now + random.uniform(240, 600)
        if self.hidden:
            return
        goal = SMALL if self.small else BIG
        self.scale += (goal - self.scale) * min(1, dt * 7) if abs(goal - self.scale) > 0.004 else goal - self.scale
        if not (self.press and self.press[2]):
            floor = self.area.bottom() + 1
            self.fy = min(floor, self.fy + 900 * dt) if self.fy < floor else float(floor)
            self.walk(now, dt)
            self.settle()
        self.update()

    def walk(self, now, dt):
        if self.small:                                # идёт в правый угол и садится там
            corner = self.area.right() - 300 * SMALL / 2 - 12
            self.target = corner if abs(self.fx - corner) > 3 else None
        elif self.state != "idle":
            self.target = None
            self.rest = now + 3
        elif self.target is None and now > self.rest:
            half = 300 * BIG / 2
            self.target = random.uniform(self.area.left() + half, self.area.right() - half)
        if self.target is not None:
            step = SPEED * (6 if self.small else 1) * dt
            gap = self.target - self.fx
            self.flip = gap < 0
            if abs(gap) <= step:
                self.fx, self.target = self.target, None
                self.rest = now + random.uniform(4, 14)
            else:
                self.fx += step if gap > 0 else -step

    def paintEvent(self, _):
        p = QPainter(self)
        p.scale(self.width() / 300, self.height() / 420)
        pose = "walk" if self.target is not None else "sit" if self.small else "stand"
        girl.draw(p, self.state, time.time() - self.t0, pose, self.flip and pose == "walk")

    def place(self):
        x = min(max(round(self.fx) - self.bubble.width() // 2, self.area.left()), self.area.right() - self.bubble.width())
        y = self.y() - self.bubble.height() - 2
        self.bubble.move(x, max(y, self.area.top()))

    def on_say(self, text):
        self.bubble.show_text(astra.visible(text))
        self.place()

    def on_ask(self, command):
        self.bubble.show_text("Можно выполнить эту команду?", astra.visible(command))
        self.place()

    def answer(self, ok):
        if self.state == "ask" and not self.worker.answered.is_set():
            self.worker.allowed = ok
            self.bubble.show_text("Выполняю..." if ok else "Ладно, не буду.")
            self.place()
            self.worker.answered.set()

    def following(self):
        """Ждёт продолжение разговора без имени: это не занятость, её можно настраивать и перебить."""
        return self.worker.listener is not None and self.worker.listener.mode == "followup"

    def busy(self):
        return self.state in ("listen", "think", "talk", "ask") and not self.following()

    def clicked(self):
        if self.following():
            self.worker.listener.set_mode("deaf")
            self.set_state("listen")
            self.worker.jobs.put(("open", ""))     # нажали во время продолжения - слушаю вопрос
        elif self.state == "listen":
            self.worker.listener.finish()
        elif self.worker.asleep:
            self.worker.jobs.put(("wake", ""))
        elif not self.busy() and self.worker.listener:
            self.set_state("listen")
            self.worker.jobs.put(("open", ""))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.press = (e.globalPosition().toPoint(), self.pos(), False)

    def mouseMoveEvent(self, e):
        if self.press:
            start, pos, moved = self.press
            delta = e.globalPosition().toPoint() - start
            if moved or delta.manhattanLength() > 6:
                if not moved and not self.busy() and not self.worker.asleep:
                    self.on_say(random.choice(GRABBED))
                self.press = (start, pos, True)
                self.move(pos + delta)
                self.fx = self.x() + self.width() / 2
                self.fy = float(self.y() + self.height())
                self.place()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.press:
            moved, self.press = self.press[2], None
            if not moved:
                self.clicked()
            elif not self.busy() and not self.worker.asleep:
                self.on_say(random.choice(DROPPED))
                self.set_state("idle")

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        write, reset = QAction("Написать...", menu), QAction("Новый разговор", menu)
        for a in (write, reset):
            a.setEnabled(not self.busy())
            menu.addAction(a)
        nap = menu.addAction("Разбудить" if self.worker.asleep else "Спать")
        nap.setEnabled(not self.busy() and self.worker.listener is not None)
        hands = menu.addAction("Откликаться на «Табакошка»")
        hands.setCheckable(True)
        hands.setChecked(self.worker.hands_free)
        hands.setEnabled(not self.busy())
        voices = menu.addMenu("Голос")
        voices.setEnabled(not self.busy() and self.worker.voice is not None)
        for key, name in astra.SPEAKERS.items():
            a = voices.addAction(name)
            a.setData(key)
            a.setCheckable(True)
            a.setChecked(self.worker.voice is not None and self.worker.voice.speaker == key)
        leave = menu.addAction("Выход")
        chosen = menu.exec(e.globalPos())
        if chosen is leave:
            QApplication.quit()
        elif chosen is not None and chosen.data() in astra.SPEAKERS and not self.busy():
            self.set_state("think")
            self.worker.jobs.put(("speaker", chosen.data()))
        elif chosen is nap and not self.busy():
            self.worker.jobs.put(("wake" if self.worker.asleep else "sleep", ""))
        elif chosen is hands and not self.busy():
            self.worker.jobs.put(("hands_free", hands.isChecked()))
        elif chosen is reset and not self.busy():
            self.worker.jobs.put(("reset", ""))
        elif chosen is write:
            text, ok = QInputDialog.getText(self, "Астра", "Что сделать?")
            if ok and text.strip() and not self.busy():
                self.set_state("think")
                self.worker.jobs.put(("text", text.strip()))


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(str(astra.HOME / "pet.lock"))
    if not lock.tryLock(100):
        sys.exit("Астра уже запущена.")
    pet = Pet()
    pet.show()
    desktop = Desktop()
    desktop.changed.connect(pet.on_windows)
    desktop.start()
    code = app.exec()
    desktop.stop()
    pet.worker.answered.set()
    try:
        astra.api("/api/generate", {"model": astra.MODEL, "keep_alive": 0}, timeout=5)
    except OSError:
        pass
    os._exit(code)


if __name__ == "__main__":
    main()
