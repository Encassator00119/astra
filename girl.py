"""Рисунок Астры в духе Табакошки. Поле 300x420, лицом вправо, t - время в секундах."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen

C = {k: QColor(v) for k, v in dict(
    line="#23262a", hair="#c9d6cf", hair2="#8fa49b", strand="#6f857d", shine="#f3faf6", skin="#f3d5bd", skin2="#d9a893",
    shirt="#ecefdc", shirt2="#c3cab2", pants="#4a5058", pants2="#363b42", shoe="#e9e6df", sole="#8b6f5c",
    ear="#dc9a92", fluff="#f8fbf8", tip="#3c4043", eye="#8a3d0c", eye2="#f0a03a", white="#fbfbf6",
    mouth="#9b4038", blush="#c97a68", mark="#e39a4a").items()}


def P(x, y):
    return QPointF(x, y)


def pen(color, width):
    return QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def trace(start, curves, close):
    path = QPainterPath(P(*start))
    for c in curves:
        (path.cubicTo if len(c) == 6 else path.quadTo if len(c) == 4 else path.lineTo)(*c)
    if close:
        path.closeSubpath()
    return path


def shape(p, start, *curves, fill=None, width=1.8, line=None, close=True):
    path = trace(start, curves, close)
    p.setBrush(fill if fill is not None else Qt.NoBrush)
    p.setPen(pen(line or C["line"], width) if width else Qt.NoPen)
    p.drawPath(path)
    return path


def limb(p, pts, width, color):
    path = QPainterPath(P(*pts[0]))
    path.quadTo(P(*pts[1]), P(*pts[2]))
    p.setBrush(Qt.NoBrush)
    for w, c in ((width + 3.6, C["line"]), (width, color)):
        p.setPen(pen(c, w))
        p.drawPath(path)


def shoe(p, x, y, tilt=0):
    p.save()
    p.translate(x, y)
    p.rotate(tilt)
    p.scale(0.88, 0.95)
    shape(p, (-10, 9), (-12, -8, -2, -9), (6, -8, 10, -1), (21, 1, 21, 9), fill=C["shoe"])
    p.setPen(pen(C["sole"], 3))
    p.drawLine(P(-9, 8), P(19, 8))
    p.restore()


def arm(p, side, elbow, hand):
    """Голое предплечье и широкий рукав до локтя."""
    sx, sy = 150 + side * 25, 170
    limb(p, [((sx + elbow[0]) / 2, (sy + elbow[1]) / 2), elbow, hand], 9, C["skin"])
    p.setPen(pen(C["line"], 2.2))
    p.setBrush(C["skin"])
    p.drawEllipse(P(*hand), 5.6, 6.4)
    p.setPen(pen(C["skin2"], 1.6))
    for d in (-2, 0.8):
        p.drawLine(P(hand[0] + d, hand[1] + 1), P(hand[0] + d + 1, hand[1] + 5))
    dx, dy = elbow[0] - sx, elbow[1] - sy
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    ex, ey = sx + ux * min(n, 40), sy + uy * min(n, 40)
    a, b = (sx - uy * 10, sy + ux * 10), (sx + uy * 10, sy - ux * 10)
    p.setPen(Qt.NoPen)
    p.setBrush(C["shirt"])
    p.drawEllipse(P(sx, sy), 10, 10)
    cuff = [(ex - uy * 17, ey + ux * 13), (ex + ux * 5, ey + uy * 5, ex + uy * 13, ey - ux * 13)]
    p.drawPath(trace(a, cuff + [b], True))
    p.setBrush(Qt.NoBrush)
    p.setPen(pen(C["line"], 1.8))
    out = side if uy > -0.3 else -side                      # плечо скругляем с внешней стороны
    p.drawPath(trace(a, cuff + [b], False))
    q = b if (b[0] - a[0]) * out > 0 else a
    p.drawPath(trace(q, [(q[0] - ux * 10, q[1] - uy * 10, sx - ux * 10 - side * 5, sy - uy * 10 - 1)], False))
    p.setPen(pen(C["shirt2"], 2))
    p.drawLine(P(ex - ux * 5 - uy * 9, ey - uy * 5 + ux * 9), P(ex - ux * 5 + uy * 9, ey - uy * 5 - ux * 9))


def eye(p, x, y, w, state, openness, look, side):
    if state == "happy" or openness < 0.12:
        p.setBrush(Qt.NoBrush)
        p.setPen(pen(C["line"], 3.2))
        p.drawPath(trace((x - w, y + 4), [(x, y - 10 if state == "happy" else y + 10, x + w, y + 4)], False))
        return
    top = y - 19 * openness
    white = trace((x - w, y + 1), [(x - w * 0.75, top, x + w * 0.7, top, x + w, y), (x + w * 0.75, y + 14, x - w * 0.7, y + 14, x - w, y + 1)], True)
    p.setPen(Qt.NoPen)
    p.setBrush(C["white"])
    p.drawPath(white)
    p.save()
    p.setClipPath(white, Qt.IntersectClip)
    ix, iy = x + 1 + look[0], y + look[1]
    g = QLinearGradient(0, iy - 12, 0, iy + 12)
    g.setColorAt(0, QColor("#5e2406"))
    g.setColorAt(0.45, QColor("#cf7317"))
    g.setColorAt(1, QColor("#ffd070"))
    p.setBrush(g)
    p.setPen(pen(QColor("#5e2406"), 1.3))
    p.drawEllipse(P(ix, iy), w * 0.62, 12)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2a1206"))
    p.drawEllipse(P(ix, iy), 2.3, 6.5)
    p.setBrush(QColor(60, 30, 20, 60))
    p.drawRect(QRectF(x - w, top - 3, 2 * w, 7.5))
    p.setBrush(C["white"])
    p.drawEllipse(P(ix + 3.2, iy - 4), 2.7, 3.2)
    p.drawEllipse(P(ix - 3, iy + 5.5), 1.5, 1.7)
    p.restore()
    # верхние ресницы со стрелкой
    o, i = x + side * (w + 1), x - side * (w - 0.5)
    p.setPen(pen(C["line"], 1))
    p.setBrush(C["line"])
    p.drawPath(trace((i, y - 1), [(x - side * w * 0.6, top - 1.5, x + side * w * 0.7, top - 3, o + side * 4, y - 4), (o, y + 1),
                                  (x + side * w * 0.6, top + 3, x - side * w * 0.5, top + 2, i, y - 1)], True))
    p.setBrush(Qt.NoBrush)
    p.setPen(pen(C["skin2"], 1.5))
    p.drawPath(trace((x - w * 0.7, top - 1), [(x, top - 6, x + w * 0.7, top - 2)], False))
    p.setPen(pen(C["skin2"], 1.6))
    p.drawPath(trace((x - w * 0.45, y + 12), [(x, y + 13.5, x + w * 0.5, y + 11.5)], False))


def ear(p, x, y, tilt, far):
    p.save()
    p.translate(x, y)
    p.rotate(tilt)
    p.scale(1.02, 1.02)
    outer = shape(p, (-19, 16), (-17, -10, -1, -31), (17, -12, 20, 16), fill=C["hair"], width=0)
    p.save()
    p.setClipPath(outer, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    p.setBrush(C["tip"])
    p.drawPath(trace((-14, -17), [(-4, -12), (0, -18), (5, -11), (14, -16), (8, -40), (-8, -40)], True))
    p.restore()
    shape(p, (-11, 18), (-9, -7, 0, -21), (10, -7, 12, 18), fill=C["ear"], width=1.4)
    shape(p, (-15, 13), (-15, 3), (-9, 6), (-8, -7), (-2, 2), (3, -10), (6, 2), (13, -2), (13, 9), (18, 14), (10, 15), (9, 23), (3, 16), (-1, 25), (-5, 16), (-12, 21), (-10, 14), fill=C["fluff"], width=1.2, line=C["strand"])
    p.setPen(pen(C["line"], 1.8))
    p.setBrush(Qt.NoBrush)
    p.drawPath(trace((-19, 16), [(-17, -10, -1, -31), (17, -12, 20, 16)], False))
    p.restore()


PUFF = 5.4              # сколько длится одна затяжка, секунд
EVERY = 12.5            # в среднем раз во столько секунд (10-15)
REST = ((186, 212), (184, 250))
AT_MOUTH = ((208, 192), (176, 128))
AWAY = ((216, 202), (214, 162))
TO_FILTER, TO_EMBER = (-12.4, -1.7), (15.9, 4.5)    # где сигарета относительно кисти


def puff_time(t):
    """Сколько секунд идёт текущая затяжка или None. Затяжки раз в 10-15 секунд."""
    n = math.floor(t / EVERY)
    start = n * EVERY + (math.sin(n * 12.9898 + 1) * 43758.5453 % 1) * 2.5
    u = t - start
    return u if 0 <= u < PUFF else None


def smooth(a, b, x):
    x = min(1, max(0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def mix(p, q, k):
    return tuple((a + (b - a) * k for a, b in zip(p, q)))


def puff_arm(u):
    """Правая рука во время затяжки и где сигарета: (локоть, кисть), в руке ли сигарета."""
    if u < 0.7:                                          # поднять руку ко рту
        k, a, b = smooth(0, 0.7, u), REST, AT_MOUTH
    elif u < 1.7:                                        # затянуться
        k, a, b = 1, AT_MOUTH, AT_MOUTH
    elif u < 2.4:                                        # вынуть сигарету
        k, a, b = smooth(1.7, 2.4, u), AT_MOUTH, AWAY
    elif u < 3.9:                                        # выдохнуть дым
        k, a, b = 1, AWAY, AWAY
    elif u < 4.6:                                        # вернуть сигарету в рот
        k, a, b = smooth(3.9, 4.6, u), AWAY, AT_MOUTH
    else:                                                # опустить руку
        k, a, b = smooth(4.6, PUFF, u), AT_MOUTH, REST
    pose = (mix(a[0], b[0], k), mix(a[1], b[1], k))
    return pose, 1.7 <= u < 4.6


def ember(p, x, y, glow, big=1.0):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 120, 40, int(min(255, 50 + 70 * glow))))
    p.drawEllipse(P(x, y), 5.5 * big, 5.5 * big)
    p.setBrush(QColor(255, int(min(255, 90 + 70 * glow)), 40))
    p.drawEllipse(P(x, y), 2.8 * big, 2.8 * big)


def cigarette(p, a, b, scale=1.0):
    for c, wd in ((C["line"], 6 * scale), (C["white"], 3.6 * scale)):
        p.setPen(QPen(c, wd, Qt.SolidLine, Qt.FlatCap))
        p.drawLine(P(*a), P(*b))
    p.setPen(QPen(QColor("#d99a55"), 3.6 * scale, Qt.SolidLine, Qt.FlatCap))
    p.drawLine(P(*a), P(*mix(a, b, 0.28)))


def cloud(p, u, mouth):
    """Клуб дыма изо рта: клубки рождаются во время выдоха и уплывают вверх и вправо."""
    for i in range(11):
        born = 2.45 + i * 0.11
        age = u - born
        if age < 0 or age > 2.6:
            continue
        life = age / 2.6
        x = mouth[0] + 6 + age * 32 + math.sin(i * 2.1 + age * 2) * 5
        y = mouth[1] - age * 14 - age * age * 6 + math.sin(i * 1.3) * 3
        r = 4 + age * 10 + (i % 3) * 2
        alpha = int(205 * (1 - life) * min(1, age * 8))
        p.setBrush(QColor(236, 240, 241, alpha))
        p.setPen(pen(QColor(150, 160, 165, int(alpha * 0.5)), 1.2))
        p.drawEllipse(P(x, y), r, r * 0.82)


def draw(p, state, t, pose="stand", flip=False):
    """state: idle listen think talk happy confused ask sleep; pose: stand walk sit."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    if flip:
        p.translate(300, 0)
        p.scale(-1, 1)
    p.translate(150, 411)
    p.scale(0.96, 0.96)
    p.translate(-150, -411)
    sit, walk = pose == "sit", pose == "walk"
    s = math.sin
    step = t * 6.5
    breath = s(t * (1.2 if state == "sleep" else 1.9)) * 1.2
    bob = -abs(s(step)) * 4 if walk else -abs(s(t * 7)) * 10 if state == "happy" and not sit else 0
    drop = 118 if sit else 12
    tilt = {"listen": 5, "think": -4, "confused": 8, "ask": 3, "sleep": 10}.get(state, s(t * 0.9) * 1.3)

    def head():
        p.translate(150, 146)
        p.rotate(tilt)
        p.scale(1.13, 1.13)
        p.translate(-150, -144)
    air = bob if state == "happy" else 0

    # хвост
    p.save()
    p.translate(0, bob + drop)
    sw = s(t * (3.2 if state == "happy" else 1.4)) * 14
    limb(p, [(140, 246), (76, 280 - (22 if sit else 0)), (68 + sw, 192)], 9, C["hair"])
    p.setPen(Qt.NoPen)
    p.setBrush(C["tip"])
    p.drawEllipse(P(68 + sw, 192), 4.6, 7)
    p.restore()

    # волосы сзади: растрёпанное каре
    hs = s(t * 1.6) * 2 + (3 * s(step) if walk else 0)
    p.save()
    p.translate(0, bob + drop + breath)
    head()
    shape(p, (98, 76), (96, 22, 206, 22, 203, 76), (206, 118, 212 + hs, 146), (203, 143, 198, 136), (200, 152, 196 + hs, 162),
          (186, 154, 183, 144), (178, 156, 170 + hs, 164), (150, 160), (130 + hs, 168), (122, 158, 121, 148), (114, 160, 104 + hs, 167),
          (105, 152, 104, 143), (96, 152, 86 + hs, 154), (95, 130, 98, 76), fill=C["hair2"])
    p.restore()

    # ноги
    if sit:
        for side in (1, -1):
            k = s(t * 1.8 + side) * 3 if state != "sleep" else 0
            limb(p, [(150 + side * 10, 368), (150 + side * 29, 364), (150 + side * 27 + k * 0.4, 394)], 15, C["pants"])
            shoe(p, 150 + side * 27 + k * 0.4, 403, 4)
    else:
        for side in (1, -1):
            phase = step + (0 if side < 0 else math.pi)
            ph = s(phase) if walk else 0
            lift = max(0, math.cos(phase)) * 9 if walk else 0
            x = 150 + side * 11
            top, knee, foot = (x, 262 + bob), (x + ph * 11 + lift * 0.9, 326 + bob / 2), (x + ph * 25, 392 - lift + air)
            leg = trace((top[0] - 12, top[1]), [(knee[0] - 10, knee[1], foot[0] - 6.5, foot[1]), (foot[0] + 6.5, foot[1]),
                                                (knee[0] + 9, knee[1], top[0] + 12, top[1])], True)
            p.setBrush(C["pants"] if side < 0 else C["pants2"])
            p.setPen(pen(C["line"], 1.8))
            p.drawPath(leg)
            shoe(p, x + ph * 26, 401 - lift + air, ph * -9 if ph < 0 else -ph * 5)

    p.translate(0, bob + drop + breath)
    w = s(t * 8) * 6
    swing = s(step) * 16 if walk else 0
    rest = ([(114, 212), (117 - swing, 250)], [(186, 212), (184 + swing, 250)])
    left, right = {
        "happy": ([(96, 166), (72, 116 + w)], [(204, 166), (230, 116 - w)]),
        "listen": (rest[0], [(206, 186), (209, 124)]),
        "think": ([(114, 220), (160, 212)], [(202, 212), (171, 146)]),
        "confused": ([(102, 206), (78, 182 + w / 3)], [(198, 206), (222, 182 + w / 3)]),
        "ask": (rest[0], [(200, 208), (219, 176 + w / 2)]),
        "talk": (rest[0], [(198, 210), (214, 182 + w)]),
    }.get(state, rest)
    u = puff_time(t) if state == "idle" else None       # затяжка
    in_hand = False
    if u is not None:
        right, in_hand = puff_arm(u)

    # шея и футболка
    shape(p, (142, 126), (143, 146, 139, 160), (163, 160), (159, 146, 160, 126), fill=C["skin2"], width=2)
    body = shape(p, (131, 155), (150, 161, 171, 155), (186, 160, 184, 186), (178, 216, 187, 262), (150, 272, 113, 262),
                 (122, 216, 116, 186), (114, 160, 131, 155), fill=C["shirt"], width=0)
    p.save()
    p.setClipPath(body, Qt.IntersectClip)
    shape(p, (190, 180), (168, 218, 178, 275), (200, 275), fill=C["shirt2"], width=0)
    shape(p, (128, 156), (150, 176, 174, 156), (174, 166), (150, 188, 126, 164), fill=C["shirt2"], width=0)
    p.restore()
    shape(p, (133, 154), (151, 174, 169, 154), (150, 160, 133, 154), fill=C["skin"], width=0)
    shape(p, (133, 154), (151, 174, 169, 154), close=False, width=1.7)
    p.setPen(pen(C["skin2"], 1.6))
    p.drawLine(P(143, 163), P(148, 165))
    p.drawLine(P(159, 163), P(154, 165))
    p.setBrush(Qt.NoBrush)
    p.setPen(pen(C["line"], 1.8))
    p.drawPath(trace((169, 155), [(186, 160, 184, 186), (178, 216, 187, 262), (150, 272, 113, 262), (122, 216, 116, 186), (114, 160, 133, 155)], False))
    p.setPen(pen(C["shirt2"], 1.8))
    for a in [((124, 214), (131, 222, 141, 224)), ((122, 226), (128, 234, 136, 236)), ((116, 256), (150, 266, 184, 256))]:
        p.drawPath(trace(a[0], [a[1]], False))
    front = state in ("think", "listen") or u is not None
    arm(p, -1, *left)
    if not front:
        arm(p, 1, *right)

    # голова
    p.save()
    head()
    droop = {"confused": 16, "sleep": 14, "listen": -5}.get(state, 0)
    twitch = 9 if (t % 5) < 0.22 else 0
    # лицо в лёгком повороте
    shape(p, (107, 74), (107, 40, 193, 40, 193, 76), (194, 112, 184, 122, 160, 140), (154, 143, 148, 140),
          (114, 124, 107, 110, 107, 74), fill=C["skin"], width=1.7)
    blink = (t % 4.6) < 0.13
    opened = {"sleep": 0, "listen": 0.95, "confused": 0.95, "talk": 0.8, "ask": 0.85}.get(state, 0.66)
    if u is not None and 0.8 < u < 3.9:
        opened = 0.38                                    # прищурилась от удовольствия
    look = {"think": (2, -3), "listen": (2, 0)}.get(state, (s(t * 0.5) * 1.6, 0))
    for x, wd, side in ((133, 14, -1), (174, 11.5, 1)):
        eye(p, x, 99, wd, state, 0 if blink else opened, look, side)
    p.setPen(pen(C["strand"], 2.2))
    up = {"confused": -5, "ask": -4, "listen": -3}.get(state, 0)
    p.drawLine(P(122, 83 + up), P(144, 82 + up + (4 if state == "confused" else 0)))
    p.drawLine(P(165, 82 + up), P(183, 83 + up))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(235, 120, 105, 105 if state in ("happy", "talk") else 65))
    p.drawEllipse(P(124, 118), 9, 4.5)
    p.drawEllipse(P(180, 116), 7, 4)
    p.setPen(pen(C["blush"], 1.2))
    for i in range(3):
        p.drawLine(P(121 + i * 4, 116), P(119 + i * 4, 120))
    p.setPen(pen(C["skin2"], 1.8))
    p.drawLine(P(160, 113), P(161, 115))
    # рот
    p.setPen(pen(C["line"], 2.1))
    p.setBrush(Qt.NoBrush)
    if state == "talk":
        p.setBrush(C["mouth"])
        p.drawEllipse(P(157, 126), 5.5, 1.5 + 5 * abs(s(t * 12) * s(t * 4.7 + 1)))
    elif state == "happy":
        shape(p, (147, 122), (157, 124, 167, 121), (165, 134, 157, 134), (149, 133, 147, 122), fill=C["mouth"], width=2)
    elif state == "sleep":
        p.drawEllipse(P(157, 127), 2.8, 2.2 + breath * 0.6)
    elif u is not None and 2.4 <= u < 3.9:              # выдыхает: рот «о»
        p.setBrush(C["mouth"])
        p.drawEllipse(P(157, 127), 3.4, 3.2 + 0.8 * s(u * 9))
    elif state == "confused":
        shape(p, (150, 128), (154, 123, 157, 127), (161, 131, 165, 126), close=False, width=2.1)
    else:
        shape(p, (150, 126), (157, 129, 164, 125), close=False, width=2.1)
    # чёлка: острые пряди
    k = hs * 0.6
    shade = QLinearGradient(0, 22, 0, 150)
    shade.setColorAt(0, QColor("#dbe6e0"))
    shade.setColorAt(0.5, C["hair"])
    shade.setColorAt(1, QColor("#a9bbb3"))
    shape(p, (112, 72), (112, 84, 116, 90), (150, 96, 188, 88), (190, 72), fill=QColor(150, 90, 70, 55), width=0)   # тень чёлки
    shape(p, (98, 98), (90, 23, 150, 23), (210, 23, 203, 98), (203, 108, 198 + k, 116), (194, 100, 188, 80), (187, 92, 181 + k, 99),
          (179, 82, 172, 68), (170, 88, 159 + k, 103), (159, 84, 154, 66), (149, 88, 139 + k, 97), (141, 82, 139, 66),
          (131, 84, 118 + k, 94), (121, 82, 121, 70), (112, 90, 108 + k, 118), (99, 112, 98, 98), fill=shade)
    shape(p, (104, 72), (94, 106, 97, 128), (97, 142, 90 + k, 152), (107, 148, 110, 140), (113, 150, 121 + k, 156), (113, 128, 115, 86),
          (112, 74, 104, 72), fill=shade)
    shape(p, (197, 74), (206, 106, 203, 126), (203, 138, 209 + k, 146), (196, 143, 193, 136), (190, 146, 183 + k, 150), (190, 126, 189, 88),
          (191, 76, 197, 74), fill=shade)
    p.setBrush(Qt.NoBrush)
    p.setPen(pen(C["strand"], 1.6))
    for a in [((128, 36), (116, 48, 113, 72)), ((143, 32), (131, 46, 130, 66)), ((160, 31), (166, 46, 164, 64)), ((178, 37), (188, 50, 189, 70)),
              ((106, 88), (105, 108, 99, 124)), ((197, 90), (199, 108, 203, 120))]:
        p.drawPath(trace(a[0], [a[1]], False))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawPath(trace((117, 60), [(126, 49, 141, 47), (138, 52, 137, 57), (133, 53, 131, 60), (127, 56, 124, 64), (121, 60, 117, 60)], True))
    p.drawPath(trace((150, 46), [(166, 45, 179, 54), (175, 56, 173, 61), (169, 54, 165, 58), (160, 51, 156, 56), (154, 50, 150, 46)], True))
    if state in ("idle", "think", "listen", "ask") and not in_hand:   # сигарета, огонёк и дым
        cigarette(p, (162, 126.5), (187, 132))
        glow = 0.5 + 0.5 * s(t * 1.7)
        inhale = smooth(0.6, 1.0, u) * (1 - smooth(1.5, 1.8, u)) if u is not None else 0
        ember(p, 187, 132, glow + 1.6 * inhale, 1 + 0.35 * inhale)   # затяжка: огонёк разгорается
        p.setBrush(Qt.NoBrush)
        for i in range(3 if u is None else 0):
            q = (t * 0.28 + i / 3) % 1
            x, y = 189 + s(t * 1.3 + i * 2) * 4 * q, 127 - 62 * q
            p.setPen(pen(QColor(245, 248, 248, int(190 * (1 - q) * min(1, q * 6))), 2 + 4 * q))
            p.drawPath(trace((x, y), [(x + 6 + 5 * q, y - 6, x + 1, y - 12), (x - 5 - 4 * q, y - 18, x + 2, y - 23)], False))
    ear(p, 116, 35, -20 - droop, False)
    ear(p, 186, 35, 20 + droop + twitch, True)
    p.restore()
    if front:
        arm(p, 1, *right)
    if in_hand:
        hand = right[1]
        tip = (hand[0] + TO_EMBER[0], hand[1] + TO_EMBER[1])
        cigarette(p, (hand[0] + TO_FILTER[0], hand[1] + TO_FILTER[1]), tip, 1.13)
        ember(p, *tip, 0.5 + 0.5 * s(t * 1.7))
    if u is not None and u > 2.4:
        mouth = (150 + 1.13 * (157 - 150), 146 + 1.13 * (127 - 144))
        cloud(p, u, mouth)
    p.restore()

    # значки
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    y0 = drop + 4
    p.setFont(QFont("Sans", 28, QFont.Bold))
    p.setPen(C["mark"])
    if state in ("confused", "ask"):
        p.drawText(P(248, y0 + 18 + s(t * 4) * 4), "?")
    elif state == "think":
        p.setPen(pen(C["line"], 1.4))
        p.setBrush(C["mark"])
        for i in range(int(t * 2.5) % 4):
            p.drawEllipse(P(230 + i * 16, y0 - 6), 5, 5)
    elif state == "sleep":
        for i in range(3):
            q = (t * 0.4 + i / 3) % 1
            p.setOpacity(1 - q)
            p.setFont(QFont("Sans", int(12 + 14 * q), QFont.Bold))
            p.drawText(P(228 + 28 * q, y0 + 30 - 26 * q), "z")
    elif state == "listen":
        p.setBrush(Qt.NoBrush)
        p.setPen(pen(C["mark"], 4.5))
        for i in range(1 + int(t * 3) % 3):
            r = 12 + i * 10
            p.drawArc(QRectF(240 - r, y0 + 74 - r, 2 * r, 2 * r), -45 * 16, 90 * 16)
    p.restore()
