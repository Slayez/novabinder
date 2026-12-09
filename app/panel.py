"""Геометрия админ-панели по одному якорю.

Панель администратора ищется по жёлтой кнопке «Закрыть обращение» в нижней
части экрана: подходит и яркая заливка, и затемнённая оливковая кнопка с жёлтым
текстом. Все остальные точки (поле ответа, «Ответить») считаются от её
прямоугольника. Ни OCR, ни заголовок окна игры не нужны: работает и для игры,
и для отдельного окна браузера.
"""
from dataclasses import dataclass
import numpy as np

# Прямоугольник жёлтой кнопки на эталонном скриншоте 1920x1080.
REF_CLOSE = (1584.0, 993.0, 148.0, 28.0)
# Центры кнопок относительно левого верхнего угла жёлтой кнопки.
OFFSETS = {
    "tp_to_player": (-219.5, -54.0),
    "tp_to_self": (-84.0, -54.0),
    "spectate": (48.0, -54.0),
    "spectate_cheat": (207.5, -54.0),
    "mute": (-265.0, -19.0),
    "kick": (-215.0, -19.0),
    "mark": (-227.5, 13.5),
    "transfer": (-83.5, 13.5),
    "close": (73.5, 13.5),
    "input": (-29.0, 67.0),
    "answer": (279.0, 67.0),
    "back": (-284.0, -861.0),
}
TITLES = {
    "tp_to_player": "Телепорт к игроку",
    "tp_to_self": "Телепорт к себе",
    "spectate": "Наблюдение",
    "spectate_cheat": "Наблюдение за читом",
    "mute": "Мут",
    "kick": "Кик",
    "mark": "Передать метку",
    "transfer": "Передать обращение",
    "close": "Закрыть обращение",
    "input": "Поле ответа",
    "answer": "Ответить",
    "back": "← К списку",
}
# Порядок для страницы диагностики.
POINT_ORDER = ["input", "answer", "close"]

# Новая широкая админ-панель: отдельная геометрия только для поля ответа,
# кнопки «Ответить» и жёлтой «Закрыть обращение». Действия после ответа не нужны.
WIDE_REF_CLOSE = (1230.0, 1018.0, 157.0, 30.0)
WIDE_OVERRIDES = {
    "input": (470.0, 58.0),
    "answer": (665.0, 49.0),
    "close": (78.5, 15.0),
}


@dataclass(frozen=True)
class PanelGeometry:
    """Найденный якорь и экран, на котором он находится (физ. координаты)."""
    box: tuple          # left, top, width, height жёлтой кнопки
    monitor: tuple      # left, top, width, height монитора
    layout: str = "narrow"

    @property
    def _reference(self):
        return WIDE_REF_CLOSE if self.layout == "wide" else REF_CLOSE

    @property
    def _offsets(self):
        return WIDE_OVERRIDES if self.layout == "wide" else OFFSETS

    @property
    def scale(self):
        ref = self._reference
        return (self.box[2] / ref[2], self.box[3] / ref[3])

    def point(self, name):
        if self.layout == "wide" and name not in WIDE_OVERRIDES:
            raise RuntimeError("Кнопка отсутствует в упрощённой версии.")
        dx, dy = self._offsets[name]
        sx, sy = self.scale
        return (round(self.box[0] + dx * sx), round(self.box[1] + dy * sy))

    def points(self):
        return {name: self.point(name) for name in POINT_ORDER}


def yellow_mask(frame):
    """Маска жёлтой заливки кнопки. Проходит и по затемнённой панели.

    Только uint8-сравнения: на экране 5120×1440 это в ~2 раза быстрее, чем
    приведение каналов к int16. Условие b < 45 отсекает серые кнопки, поэтому
    возможное переполнение b + 4 на результат не влияет.
    """
    r = frame[:, :, 0]
    g = frame[:, :, 1]
    b = frame[:, :, 2]
    return ((r > 35) & (g > 25) & (b < 45) &
            (r > g) & (g > b + 4) & (r > b + 8))


def dim_yellow_mask(frame):
    """Маска затемнённой оливковой кнопки «Закрыть обращение».

    В новой широкой панели кнопка не залита ярко-жёлтым: фон тёмно-оливковый
    (~93, 84, 53), а жёлтым нарисован только текст. Яркая маска видит лишь
    буквы и не может собрать прямоугольник кнопки. Границы каналов подобраны
    так, чтобы оливковый фон проходил, а серые панели и яркий текст — нет.
    """
    r = frame[:, :, 0]
    g = frame[:, :, 1]
    b = frame[:, :, 2]
    return ((r > 55) & (r < 160) & (g > 45) & (g < 150) & (b < 85) &
            (r > g + 5) & (g > b + 15))


def _runs(flags):
    """Непрерывные отрезки True в одномерной маске."""
    runs = []
    start = None
    for i, value in enumerate(flags):
        if value:
            if start is None:
                start = i
        elif start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(flags)))
    return runs


def _row_runs(counts, threshold):
    """Непрерывные отрезки строк, где count >= threshold."""
    return _runs(counts >= threshold)


def _box_ok(box, frame_w, frame_h):
    x, y, w, h = box
    if w < 72 or h < 10 or h > 100:
        return False
    if w > min(1200, frame_w * 0.55):
        return False
    aspect = w / max(h, 1)
    # Мелкие якоря (окно 1024×576) уже, поэтому допускаем их только при
    # эталонных пропорциях. Случайные жёлтые плашки 69×17 и 64×18 не проходят.
    if w < 80:
        return 4.6 <= aspect <= 6.2
    return 4.0 <= aspect <= 6.8


def _sample(frame, x, y, radius=2):
    h, w = frame.shape[:2]
    x0, x1 = max(0, int(x) - radius), min(w, int(x) + radius + 1)
    y0, y1 = max(0, int(y) - radius), min(h, int(y) + radius + 1)
    if x0 >= x1 or y0 >= y1:
        return None
    patch = frame[y0:y1, x0:x1].reshape(-1, 3).astype(np.int16)
    return patch.mean(axis=0)


def _context_score(frame, box):
    """Проверяет окружение по «пустым» местам кнопок: красный Мут слева,
    серый ряд действий, тёмное поле ответа и кнопка «Ответить»."""
    x, y, w, h = box
    sx, sy = w / REF_CLOSE[2], h / REF_CLOSE[3]

    def sample(dx, dy):
        return _sample(frame, x + dx * sx, y + dy * sy)

    score = 0
    color = sample(-284.0, -19.0)   # левый край красной «Мут»
    if color is not None and color[0] > 28 and color[1] < 45 and color[2] < 50 \
            and color[0] > color[1] + 6:
        score += 1
    color = sample(-279.0, -63.0)   # левый край серого «Телепорт к игроку»
    if color is not None:
        mx, mn = color.max(), color.min()
        if 15 < mx < 95 and mx - mn < 20:
            score += 1
    color = sample(-264.0, 67.0)    # левый край поля ответа
    if color is not None and color.max() < 55:
        score += 1
    color = sample(211.0, 67.0)     # правый край поля ответа
    if color is not None and color.max() < 55:
        score += 1
    color = sample(246.0, 67.0)     # левый край «Ответить»
    if color is not None and color.max() < 70:
        score += 1
    return score


def _redish(color):
    return (color is not None and color[0] > 35 and color[1] < 55
            and color[2] < 55 and color[0] > color[1] + 8)


def _wide_context_score(frame, box):
    """Распознавание раскладки новой широкой панели (без кнопок-действий)."""
    x, y, w, h = box
    sx, sy = w / WIDE_REF_CLOSE[2], h / WIDE_REF_CLOSE[3]

    def sample(dx, dy):
        return _sample(frame, x + dx * sx, y + dy * sy)

    score = 0
    if _redish(sample(321.0, -33.0)):       # Мут в первом ряду
        score += 1
    if _redish(sample(375.0, -33.0)):       # Кик в первом ряду
        score += 1
    color = sample(470.0, 58.0)             # поле ответа
    if color is not None and color.max() < 55:
        score += 1
    color = sample(665.0, 49.0)             # «Ответить»
    if color is not None and color.max() < 70:
        score += 1
    color = sample(78.5, 15.0)              # жёлтая «Закрыть обращение»
    if color is not None:
        r, g, b = color
        if r > 35 and g > 25 and b < 45 and r > g:
            score += 1
    return score


def _wide_alignment(frame, box):
    """Проверяет взаимное расположение поля ответа и кнопки «Ответить».

    На широкой панели они находятся на фиксированных смещениях от кнопки
    закрытия. Совпадение обоих тёмных прямоугольников надёжно отличает новую
    раскладку от классической, даже если сама кнопка закрытия затемнена.
    """
    x, y, w, h = box
    sx, sy = w / WIDE_REF_CLOSE[2], h / WIDE_REF_CLOSE[3]
    field = _sample(frame, x + 470.0 * sx, y + 58.0 * sy)
    answer = _sample(frame, x + 665.0 * sx, y + 49.0 * sy)
    return (field is not None and field.max() < 55 and
            answer is not None and answer.max() < 70)


def infer_layout(frame, box):
    """narrow = классическая панель; wide = новая широкая админка."""
    wide_matches = _wide_context_score(frame, box)
    if wide_matches >= 3 and _wide_alignment(frame, box):
        return "wide"
    return "wide" if wide_matches > _context_score(frame, box) else "narrow"


def _mask_candidates(mask, rx, ry, frame_w, frame_h, min_fill):
    """Собирает прямоугольные кандидаты из маски в пределах ROI."""
    rows = mask.sum(axis=1)
    peak = int(rows.max()) if len(rows) else 0
    if peak < 10:
        return []
    # Несколько порогов: рядом с панелью может быть большая жёлтая плашка,
    # из-за которой 55% от пика «съедят» узкую кнопку закрытия.
    thresholds = {
        10, 30, 70, 130,
        max(10, int(peak * 0.35)),
        max(10, int(peak * 0.45)),
        max(10, int(peak * 0.55)),
    }
    found = {}
    for threshold in sorted(thresholds):
        for y0, y1 in _row_runs(rows, threshold):
            band = mask[y0:y1]
            # Разбиваем строку на колонки: иначе элемент в другой части
            # широкого экрана раздувает общий bbox и ломает детект.
            for x0, x1 in _runs(band.any(axis=0)):
                if x1 - x0 < 20:
                    continue
                box = (rx + x0, ry + y0, x1 - x0, y1 - y0)
                if not _box_ok(box, frame_w, frame_h):
                    continue
                fill = float(band[:, x0:x1].mean())
                if fill < min_fill:
                    continue
                if fill > found.get(box, 0.0):
                    found[box] = fill
    return found.items()


def find_close_box(frame, rois=None):
    """Ищет кнопку закрытия обращения. rois — (x,y,w,h) в кадре."""
    h, w = frame.shape[:2]
    if rois is None:
        rois = [(0, 0, w, h)]
    candidates = {}
    for rx, ry, rw, rh in rois:
        rx = max(0, int(rx))
        ry = max(0, int(ry))
        rw = min(int(rw), w - rx)
        rh = min(int(rh), h - ry)
        if rw < 60 or rh < 40:
            continue
        sub = frame[ry:ry + rh, rx:rx + rw]
        masks = ((yellow_mask(sub), 0.82, True),
                 (dim_yellow_mask(sub), 0.80, False))
        for mask, min_fill, solid in masks:
            for box, fill in _mask_candidates(mask, rx, ry, w, h, min_fill):
                narrow_matches = _context_score(frame, box)
                wide_matches = _wide_context_score(frame, box)
                layout = "wide" if (wide_matches >= 3 and
                                    _wide_alignment(frame, box)) else (
                    "wide" if wide_matches > narrow_matches else "narrow")
                matches = wide_matches if layout == "wide" else narrow_matches
                aspect = box[2] / max(box[3], 1)
                if solid:
                    required_fill = 0.90 if layout == "wide" else 0.97
                    accepted = (matches >= 4 or
                                (fill >= required_fill and
                                 4.6 <= aspect <= 6.0 and matches >= 3))
                else:
                    # Затемнённая кнопка не даёт яркой заливки, поэтому
                    # дополнительно сверяем позиции поля ответа и «Ответить».
                    accepted = (matches >= 4 or
                                (layout == "wide" and matches >= 3 and
                                 fill >= 0.80 and
                                 _wide_alignment(frame, box)))
                if accepted:
                    if fill > candidates.get(box, (0.0, 0))[0]:
                        candidates[box] = (fill, matches)
    if not candidates:
        return None
    # Большая кнопка важнее мелкой, контекст — при близких размерах.
    ranked = [(box, fill, matches) for box, (fill, matches) in candidates.items()]
    ranked.sort(key=lambda c: ((c[0][2] * c[0][3]) * (1.0 + 0.35 * c[2]), c[1]),
                reverse=True)
    return ranked[0][0]


def detect(frame, monitor_rects, origin=(0, 0)):
    """frame — RGB кадра; monitor_rects — прямоугольники в координатах кадра."""
    rois = []
    for x, y, w, h in monitor_rects:
        # Правая и нижняя части экрана: там живёт панель администратора.
        rois.append((x + int(w * 0.38), y + int(h * 0.34),
                     w - int(w * 0.38), h - int(h * 0.34)))
    box = find_close_box(frame, rois)
    if box is None:
        return None
    ox, oy = origin
    abs_box = (box[0] + ox, box[1] + oy, box[2], box[3])
    # Монитор, в котором лежит найденный якорь.
    cx = abs_box[0] + abs_box[2] / 2
    cy = abs_box[1] + abs_box[3] / 2
    chosen = None
    for x, y, w, h in monitor_rects:
        if x + ox <= cx < x + ox + w and y + oy <= cy < y + oy + h:
            chosen = (x + ox, y + oy, w, h)
            break
    if chosen is None:
        mx, my, mw, mh = monitor_rects[0]
        chosen = (mx + ox, my + oy, mw, mh)
    return PanelGeometry(abs_box, chosen, layout=infer_layout(frame, box))
