"""펌웨어 관리자의 공통 화면 요소."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)


def style(dark):
    bg, card, ink, hint, edge, hover, accent = (
        ("#101923", "#1c2936", "#f5f8fb", "#b2c3d2", "#384c5f", "#223c48", "#65dfcd")
        if dark else
        ("#f3f6f9", "#ffffff", "#11253a", "#52667a", "#d7e0e9", "#f2fcfa", "#087867")
    )
    return f"""
        QWidget#content {{ background: {bg}; }}
        QLabel, QCheckBox, QPushButton {{ color: {ink}; font-size: 14px; }}
        QLabel#title {{ font-size: 24px; font-weight: 700; }}
        QLabel#subhead {{ font-size: 18px; font-weight: 700; }}
        QLabel#hint, QPushButton#link {{ color: {hint}; font-size: 13px; }}
        QFrame#banner {{ background: #132d42; border-radius: 18px; }}
        QFrame#banner QLabel {{ color: #d1e0ee; font-size: 13px; }}
        QFrame#banner QLabel#device {{ color: white; font-size: 20px; font-weight: 600; }}
        QFrame#banner QLabel#status {{ color: #84ecd9; font-weight: 650; font-size: 14px; }}
        QFrame#box {{ background: {card}; border: 1px solid {edge}; border-radius: 16px; }}
        QPushButton {{ background: {card}; border-radius: 9px; border: 1px solid {edge};
                       padding: 9px 15px; font-weight: 550; }}
        QPushButton#action {{ border-radius: 14px; padding: 0; }}
        QPushButton#action:disabled {{ background: {bg}; }}
        QPushButton#action:disabled QLabel {{ color: {hint}; }}
        QPushButton#action:enabled QLabel#subhead {{ color: {ink}; font-size: 16px; }}
        QPushButton#primary {{ background: #087867; color: white; border: 1px solid #087867; }}
        QPushButton#primary:disabled {{ background: {edge}; color: {hint}; border-color: {edge}; }}
        QPushButton#link {{ padding: 5px; background: transparent; border-color: transparent; }}
        QPushButton:hover:enabled {{ background: {hover}; border-color: {accent}; }}
        QPushButton#primary:hover:enabled {{ background: #075f55; }}
        QPushButton#link:hover {{ color: {accent}; text-decoration: underline; }}
        QPushButton:focus, QPushButton#primary:focus, QPushButton#link:focus {{
             border: 2px solid #23bfa3;
        }}
        QProgressBar {{ border: none; background: {edge}; border-radius: 3px; }}
        QProgressBar::chunk {{ background: #16aa94; border-radius: 3px; }}
    """


def label(text="", role=""):
    field = QLabel(text)
    field.setObjectName(role)
    field.setTextFormat(Qt.TextFormat.PlainText)
    field.setWordWrap(True)
    return field


def button(text, callback, role=""):
    item = QPushButton(text)
    item.setAutoDefault(False)
    item.setObjectName(role)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.clicked.connect(callback)
    return item


class KeyboardView(QWidget):
    """축척에 맞게 직접 그리는 키보드 및 USB 연결 안내."""

    def __init__(self, guide=False):
        super().__init__()
        self.guide = guide
        if guide:
            self.setFixedHeight(174)
        else:
            self.setFixedSize(280, 136)
        self.setAccessibleName("Fn 키와 빼기 키를 동시에 3초간 누르세요." if guide else "USB 케이블 연결")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / 347, self.height() / 165)
        p.translate((self.width() - 347 * scale) / 2, (self.height() - 165 * scale) / 2)
        p.scale(scale, scale)
        p.setPen(QPen(QColor("#8da8bc"), 4))
        p.drawLine(175, 26, 175, 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#9db6ca"))
        p.drawRoundedRect(QRectF(168, 9, 14, 20), 3, 3)
        p.drawRoundedRect(QRectF(2, 22, 343, 140), 14, 14)
        p.setBrush(QColor("#deebf3"))
        p.drawRoundedRect(QRectF(2, 22, 343, 136), 14, 14)
        rows = [
            [1] * 14,
            [1] * 13 + [2],
            [1.5] + [1] * 12 + [1.5],
            [1.75] + [1] * 11 + [2.25],
            [2.25] + [1] * 10 + [2.75],
            [1.25] * 3 + [6.25] + [1] * 6,
        ]
        for row, widths in enumerate(rows):
            unit = 320 / sum(widths)
            x = 11.5
            for column, width in enumerate(widths):
                key = {(1, 11): "−", (5, 5): "Fn"}.get((row, column)) if self.guide else None
                cap = QRectF(x, 31 + 20 * row + (3 if row else 0), width * unit - 3, 17)
                if key or (not self.guide and (row, column) == (0, 0)):
                    shade = "#087867"
                else:
                    shade = "#ffffff" if row and (width == 1 or width > 4) else "#bdd0df"
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#92acc1"))
                p.drawRoundedRect(cap.translated(0, 1.3), 3, 3)
                p.setBrush(QColor(shade))
                p.drawRoundedRect(cap, 3, 3)
                if key:
                    font = QFont()
                    font.setPixelSize(11 if key == "Fn" else 15)
                    font.setBold(True)
                    p.setFont(font)
                    p.setPen(QColor("white"))
                    p.drawText(cap, Qt.AlignmentFlag.AlignCenter, key)
                x += width * unit
        p.end()


class Action(QPushButton):
    def __init__(self, title, detail, kind, callback):
        super().__init__()
        self.setObjectName("action")
        self.setAccessibleName(title)
        self.setAccessibleDescription(detail)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(callback)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        line = QHBoxLayout(self)
        line.setContentsMargins(18, 14, 18, 14)
        line.setSpacing(15)
        icon = Glyph(kind)
        line.addWidget(icon)
        words = QVBoxLayout()
        words.setSpacing(3)
        words.addWidget(label(title, "subhead"))
        words.addWidget(label(detail, "hint"))
        line.addLayout(words, 1)
        line.addWidget(label("›", "subhead"))
        for widget in self.findChildren(QWidget):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class Glyph(QFrame):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.setFixedSize(43, 43)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ddf6f1" if self.isEnabled() else "#e2e9ef"))
        p.drawRoundedRect(QRectF(0, 0, 43, 43), 12, 12)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#067464" if self.isEnabled() else "#546b80"), 2,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self.kind == "restore":
            p.drawArc(QRectF(12, 12, 19, 19), 185 * 16, 309 * 16)
            p.drawPolyline([QPointF(10, 13), QPointF(10, 19), QPointF(16, 19)])
            p.drawPolyline([QPointF(22, 17), QPointF(22, 22), QPointF(25, 24)])
        else:
            if self.kind == "backup":
                p.drawRoundedRect(QRectF(11, 24, 21, 7), 2, 2)
                p.drawPoint(27, 27)
            else:
                p.drawPolyline([QPointF(11, 24), QPointF(11, 30), QPointF(32, 30), QPointF(32, 24)])
                p.translate(0, 34)
                p.scale(1, -1)
            p.drawLine(21, 11, 21, 21)
            p.drawPolyline([QPointF(16, 16), QPointF(21, 11), QPointF(26, 16)])
        p.end()
