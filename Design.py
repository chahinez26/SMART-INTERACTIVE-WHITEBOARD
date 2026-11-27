from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QFont, QLinearGradient
)
from PyQt6.QtWidgets import (
    QPushButton, QFrame, QGraphicsDropShadowEffect
)

NAVY = "#0F172A"
NAVY_2 = "#1E293B"
ACCENT = "#6366F1"
ACCENT_DARK = "#4F46E5"
ACCENT_SOFT = "#EEF2FF"
BG = "#F1F5F9"
CARD = "#FFFFFF"
TEXT = NAVY
MUTED = "#64748B"
BORDER = "#E2E8F0"
DANGER = "#EF4444"

PEN_COLORS = [
    NAVY,
    DANGER,
    "#2563EB",
    "#16A34A"
]


def global_stylesheet():
    return f"""
    * {{
        font-family: 'Segoe UI', 'Inter', Arial;
    }}

    QMainWindow, QWidget#Root {{
        background: {BG};
    }}

    QLabel {{
        color: {TEXT};
        background: transparent;
    }}

    QToolTip {{
        background: {NAVY};
        color: white;
        border: none;
        padding: 6px 10px;
    }}

    QFrame#Sidebar {{
        background: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 {NAVY},
            stop:1 {NAVY_2}
        );
        border: 0;
    }}

    QFrame#Sidebar QLabel {{
        color: #E2E8F0;
    }}

    QLabel#Brand {{
        color: white;
        font-size: 19px;
        font-weight: 700;
    }}

    QLabel#BrandSub {{
        color: #94A3B8;
        font-size: 11px;
    }}

    QLabel#SideSection {{
        color: #64748B;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.5px;
    }}

    QFrame#StatusCard {{
        background: rgba(255,255,255,0.07);
        border-radius: 14px;
    }}

    QLabel#StatusTitle {{
        color: #94A3B8;
        font-size: 10px;
    }}

    QLabel#StatusValue {{
        color: white;
        font-size: 12px;
        font-weight: 600;
    }}

    QLabel#ModeLabel {{
        background: {ACCENT_SOFT};
        color: {ACCENT_DARK};
        font-weight: 700;
        font-size: 11px;
        padding: 7px 16px;
        border-radius: 15px;
    }}

    QLabel#PageTitle {{
        font-size: 22px;
        font-weight: 700;
        color: {TEXT};
    }}

    QLabel#Info {{
        color: {MUTED};
        font-size: 12px;
    }}

    QFrame#Card {{
        background: {CARD};
        border: 1px solid {BORDER};
        border-radius: 20px;
    }}

    QFrame#Toolbar {{
        background: {CARD};
        border: 1px solid {BORDER};
        border-radius: 13px;
    }}

    QScrollArea {{
        border: 0;
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 9px;
        margin: 3px;
    }}

    QScrollBar::handle:vertical {{
        background: #CBD5E1;
        border-radius: 4px;
        min-height: 25px;
    }}

    QScrollBar::add-line,
    QScrollBar::sub-line {{
        height: 0;
    }}

    QPushButton#SubButton {{
        color: #CBD5E1;
        background: transparent;
        border: 0;
        border-radius: 8px;
        text-align: left;
        padding: 8px 10px;
        font-size: 12px;
    }}

    QPushButton#SubButton:hover {{
        color: white;
        background: rgba(255,255,255,0.10);
    }}

    QPushButton#SubButton:checked {{
        color: white;
        background: rgba(99,102,241,0.35);
        font-weight: 600;
    }}

    QPushButton#ToolButton {{
        color: {TEXT};
        background: transparent;
        border: 0;
        border-radius: 9px;
        padding: 7px 10px;
        font-size: 17px;
    }}

    QPushButton#ToolButton:hover {{
        background: {ACCENT_SOFT};
        color: {ACCENT_DARK};
    }}

    QPushButton#ToolButton:checked {{
        background: {ACCENT_SOFT};
        color: {ACCENT_DARK};
        border: 1px solid #C7D2FE;
    }}

    QPushButton#ColorButton {{
        border: 2px solid #E2E8F0;
        border-radius: 11px;
        min-width: 22px;
        max-width: 22px;
        min-height: 22px;
        max-height: 22px;
        padding: 0;
    }}

    QPushButton#ColorButton:checked {{
        border: 3px solid {ACCENT};
    }}

    QMenu {{
        background: white;
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 5px;
    }}

    QMenu::item {{
        padding: 8px 22px;
        border-radius: 5px;
    }}

    QMenu::item:selected {{
        background: {ACCENT_SOFT};
        color: {ACCENT_DARK};
    }}
    """


def apply_theme(app):
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(global_stylesheet())


def card_style():
    return (
        f"QFrame{{background:{CARD};"
        f"border:1px solid {BORDER};"
        f"border-radius:14px;}}"
        "QLabel{border:0;background:transparent;}"
    )


def make_button(text, primary=False, compact=False, danger=False):
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setMinimumHeight(36 if compact else 44)

    padding = "6px 14px" if compact else "9px 20px"

    if primary or danger:
        c1, c2 = (
            (DANGER, "#DC2626")
            if danger else (ACCENT, ACCENT_DARK)
        )

        button.setStyleSheet(f"""
            QPushButton {{
                color: white;
                border: 0;
                border-radius: 11px;
                padding: {padding};
                font-weight: 600;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 {c1},
                    stop:1 {c2}
                );
            }}

            QPushButton:hover {{
                background: {c2};
            }}

            QPushButton:pressed {{
                background: {NAVY};
            }}
        """)
    else:
        button.setStyleSheet(f"""
            QPushButton {{
                color: {TEXT};
                background: white;
                border: 1px solid {BORDER};
                border-radius: 11px;
                padding: {padding};
                font-weight: 600;
            }}

            QPushButton:hover {{
                background: {ACCENT_SOFT};
                border-color: {ACCENT};
                color: {ACCENT_DARK};
            }}

            QPushButton:pressed {{
                background: #E0E7FF;
            }}
        """)

    return button


def add_shadow(widget, blur=30, dy=7, alpha=30):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(15, 23, 42, alpha))
    widget.setGraphicsEffect(effect)
    return widget


def make_card(object_name="Card", shadow=True):
    frame = QFrame()
    frame.setObjectName(object_name)

    if shadow:
        add_shadow(frame)

    return frame


def draw_icon(painter, name, rect, color):
    pen = QPen(QColor(color), 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    x = rect.x()
    y = rect.y()
    w = rect.width()
    h = rect.height()

    point = lambda a, b: QPointF(x + a * w, y + b * h)

    if name in ("board", "draw"):
        painter.drawRoundedRect(
            rect.adjusted(2, 3, -2, -3), 3, 3
        )
        painter.drawLine(point(.5, .75), point(.5, .95))
        painter.drawLine(point(.28, .95), point(.72, .95))

    elif name in ("vision", "images"):
        painter.drawEllipse(
            rect.adjusted(0, h * .22, 0, -h * .22)
        )
        painter.drawEllipse(
            rect.center(), w * .12, w * .12
        )

    elif name == "learn":
        painter.drawLine(point(.5, .12), point(.5, .9))
        painter.drawPolyline([
            point(.5, .2),
            point(.1, .12),
            point(.1, .82),
            point(.5, .9)
        ])
        painter.drawPolyline([
            point(.5, .2),
            point(.9, .12),
            point(.9, .82),
            point(.5, .9)
        ])

    elif name == "settings":
        for fy, fx in ((.22, .3), (.5, .7), (.78, .4)):
            painter.drawLine(point(.05, fy), point(.95, fy))
            painter.drawEllipse(
                point(fx, fy), w * .1, w * .1
            )


class SideButton(QPushButton):

    def __init__(self, text, icon):
        super().__init__(text)

        self.icon_name = icon
        self._hover = False

        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setFixedHeight(46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet(
            "QPushButton{border:0;background:transparent;text-align:left;}"
        )

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(6, 2, -6, -2)

        if self.isChecked():
            gradient = QLinearGradient(
                rect.topLeft(), rect.topRight()
            )
            gradient.setColorAt(0, QColor(ACCENT))
            gradient.setColorAt(1, QColor(ACCENT_DARK))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gradient)
            painter.drawRoundedRect(rect, 12, 12)

        elif self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 22))
            painter.drawRoundedRect(rect, 12, 12)

        color = (
            "#FFFFFF" if self.isChecked()
            else "#CBD5E1"
        )

        draw_icon(
            painter,
            self.icon_name,
            QRectF(
                rect.left() + 14,
                rect.center().y() - 10,
                20,
                20
            ),
            color
        )

        font = self.font()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)

        painter.setFont(font)
        painter.setPen(QColor(color))

        painter.drawText(
            QRectF(
                rect.left() + 48,
                rect.top(),
                rect.width() - 54,
                rect.height()
            ),
            int(
                Qt.AlignmentFlag.AlignVCenter
                | Qt.AlignmentFlag.AlignLeft
            ),
            self.text()
        )