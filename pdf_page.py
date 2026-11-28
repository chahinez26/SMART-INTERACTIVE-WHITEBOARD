import sys
import pymupdf
import cv2
from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, QTimer, QPoint, pyqtSignal
from PyQt6.QtGui import ( QPainter, QPen, QColor ,QImage )
from Design import * 
from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QScrollArea
)

class PdfPageWidget(QWidget):

    def __init__(self, page_number, parent=None):
        super().__init__(parent)

        self.page_number = page_number

        self.page_image = None

        # Traits enregistrés sous forme de coordonnées normalisées
        self.strokes = []
        self.current_stroke = None

        self.color = "#000000"
        self.pen_width = 4
        self.eraser = False

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self.setMinimumSize(100, 100)

    def set_page_image(self, image):

        self.page_image = image

        self.setFixedSize(
            image.width(),
            image.height()
        )

        self.update()

    def set_pen_color(self, color):

        self.color = color
        self.eraser = False

        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_pen_width(self, width):

        self.pen_width = width
        self.eraser = False

    def set_eraser(self):

        self.eraser = True

        self.setCursor(
            Qt.CursorShape.ForbiddenCursor
        )

    def set_pen(self):

        self.eraser = False

        self.setCursor(
            Qt.CursorShape.CrossCursor
        )

    def undo(self):

        if self.strokes:

            self.strokes.pop()
            self.update()

    def clear(self):

        self.strokes.clear()
        self.current_stroke = None

        self.update()

    def erase_at(self, point):

        radius = max(
            0.012,
            self.pen_width * 0.0015
        )

        remaining = []

        for stroke in self.strokes:

            points = stroke["points"]

            should_delete = any(
                (p.x() - point.x()) ** 2
                + (p.y() - point.y()) ** 2
                < radius ** 2
                for p in points
            )

            if not should_delete:
                remaining.append(stroke)

        self.strokes = remaining

        self.update()

    def get_normalized_position(self, position):

        return QPointF(
            position.x() / max(1, self.width()),
            position.y() / max(1, self.height())
        )

    def mousePressEvent(self, event):

        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self.page_image is None:
            return

        point = self.get_normalized_position(
            event.position()
        )

        if self.eraser:

            self.erase_at(point)
            return

        self.current_stroke = {
            "color": self.color,
            "width": self.pen_width,
            "points": [point]
        }

        self.strokes.append(
            self.current_stroke
        )

        self.update()

    def mouseMoveEvent(self, event):

        point = self.get_normalized_position(
            event.position()
        )

        if self.eraser:

            if event.buttons() & Qt.MouseButton.LeftButton:
                self.erase_at(point)

            return

        if self.current_stroke is None:
            return

        self.current_stroke["points"].append(
            point
        )

        self.update()

    def mouseReleaseEvent(self, event):

        self.current_stroke = None

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        # PDF background
        if self.page_image is not None:

            painter.drawImage(
                self.rect(),
                self.page_image
            )

        # Draw annotations
        for stroke in self.strokes:

            points = stroke["points"]

            if not points:
                continue

            painter.setPen(
                QPen(
                    QColor(stroke["color"]),
                    stroke["width"],
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin
                )
            )

            converted = [
                QPointF(
                    p.x() * self.width(),
                    p.y() * self.height()
                )
                for p in points
            ]

            if len(converted) == 1:

                painter.drawPoint(converted[0])

            else:

                for first, second in zip(
                    converted,
                    converted[1:]
                ):

                    painter.drawLine(
                        first,
                        second
                    )

        painter.end()


class PdfViewer(QWidget):

    fullscreen_requested = pyqtSignal()
    def __init__(self, parent=None):
        super().__init__(parent)

        self.document = None
        self.current_path = None
        self.page_count = 0

        self.page_widgets = []
        self.page_strokes = {}
        self.zoom_factor = 1.0

        # Zone de défilement des pages PDF
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.scroll_area.setAlignment(
            Qt.AlignmentFlag.AlignHCenter
        )

        # Conteneur de toutes les pages
        self.pages_container = QWidget()

        self.pages_layout = QVBoxLayout(
            self.pages_container
        )

        self.pages_layout.setContentsMargins(15, 15, 15, 15)
        self.pages_layout.setSpacing(18)

        self.pages_layout.setAlignment(
            Qt.AlignmentFlag.AlignHCenter
        )

        self.scroll_area.setWidget(self.pages_container)
        self.page_label = QLabel("Page 0 / 0")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

                # Layout principal
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # PDF controls
        header = QHBoxLayout()
        header.setContentsMargins(10, 5, 10, 5)

        header.addStretch()

        self.fullscreen_button = QPushButton("Plein écran")
        self.fullscreen_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.fullscreen_button.setStyleSheet("""
            QPushButton {
                background-color: #6366F1;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 9px 16px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #4F46E5;
            }
        """)

        self.fullscreen_button.clicked.connect(
            self.fullscreen_requested.emit
        )

        header.addWidget(self.fullscreen_button)

        layout.addLayout(header)
        layout.addWidget(self.scroll_area)

    def set_fullscreen_mode(self, enabled):

        if enabled:
            self.fullscreen_button.setText(
                "Quitter le plein écran"
            )
        else:
            self.fullscreen_button.setText(
                "Plein écran"
            )

    def open_pdf(self, path):

        try:

            if self.document is not None:
                self.document.close()

            self.document = pymupdf.open(path)

            self.current_path = path

            self.page_count = len(self.document)

            self.zoom_factor = 1.0

            self.page_widgets = []
            self.page_strokes = {}

            self.clear_pages()

            QTimer.singleShot(
                0,
                self.render_all_pages
            )

        except Exception as error:

            self.document = None
            self.current_path = None
            self.page_count = 0

            QMessageBox.warning(
                self,
                "PDF Error",
                f"Unable to open this PDF:\n{error}"
            )

    def clear_pages(self):

        while self.pages_layout.count():

            item = self.pages_layout.takeAt(0)

            widget = item.widget()

            if widget:
                widget.deleteLater()

        self.page_widgets.clear()

    def render_all_pages(self):

        if self.document is None:
            return
        # Sauvegarder les annotations des anciennes pages
        for widget in self.page_widgets:
            self.page_strokes[widget.page_number] = widget.strokes.copy()

        self.clear_pages()
        self.clear_pages()

        viewport_width = max(
            100,
            self.scroll_area.viewport().width() - 45
        )

        for page_number in range(self.page_count):

            page = self.document.load_page(
                page_number
            )

            zoom = (
                viewport_width / page.rect.width
            ) * self.zoom_factor

            matrix = pymupdf.Matrix(
                zoom,
                zoom
            )

            pix = page.get_pixmap(
                matrix=matrix,
                alpha=False
            )

            image = QImage(
                pix.samples,
                pix.width,
                pix.height,
                pix.stride,
                QImage.Format.Format_RGB888
            ).copy()

            # Create page widget
            page_widget = PdfPageWidget(
                page_number
            )

            page_widget.set_page_image(image)
            page_widget.strokes = self.page_strokes.get( page_number, [])

            # White border around each page
            page_widget.setStyleSheet(""" border: 1px solid #CBD5E1; background-color: white;""")

            self.page_widgets.append(page_widget)

            self.pages_layout.addWidget( page_widget, alignment=Qt.AlignmentFlag.AlignHCenter )

        self.update_current_page()

    def get_current_page_widget(self):

        if not self.page_widgets:
            return None

        viewport_center = (
            self.scroll_area.viewport().height() // 2
        )

        center_position = (
            self.scroll_area.verticalScrollBar().value()
            + viewport_center
        )

        closest_widget = None
        smallest_distance = float("inf")

        for widget in self.page_widgets:

            widget_center = (
                widget.mapTo(
                    self.pages_container,
                    QPoint(0, 0)
                ).y()
                + widget.height() // 2
            )

            distance = abs(
                widget_center - center_position
            )

            if distance < smallest_distance:

                smallest_distance = distance
                closest_widget = widget

        return closest_widget

    def update_current_page(self):

        widget = self.get_current_page_widget()

        if widget is None:
            return

        self.page_label.setText(
            f"Page {widget.page_number + 1} / {self.page_count}"
        )


    def change_color(self, color):

        widget = self.get_current_page_widget()

        if widget:
            widget.set_pen_color(color)

    def change_width(self, width):

        widget = self.get_current_page_widget()

        if widget:
            widget.set_pen_width(width)

    def activate_eraser(self):

        widget = self.get_current_page_widget()

        if widget:
            widget.set_eraser()

    def activate_pen(self):

        widget = self.get_current_page_widget()

        if widget:
            widget.set_pen()

    def undo(self):

        widget = self.get_current_page_widget()

        if widget:
            widget.undo()

    def clear_annotations(self):

        widget = self.get_current_page_widget()

        if widget:
            widget.clear()

    def zoom_in(self):

        self.zoom_factor = min(
            3.0,
            self.zoom_factor * 1.2
        )

        self.render_all_pages()

    def zoom_out(self):

        self.zoom_factor = max(
            0.4,
            self.zoom_factor / 1.2
        )

        self.render_all_pages()

    def save_pdf(self):

        if self.document is None:
            return

        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save annotated PDF",
            str(
                Path(self.current_path).with_name(
                    Path(self.current_path).stem
                    + "_annotated.pdf"
                )
            ),
            "PDF files (*.pdf)"
        )

        if not output_path:
            return

        if not output_path.lower().endswith(".pdf"):
            output_path += ".pdf"

        try:

            output_document = pymupdf.open(
                self.current_path
            )

            for page_number, widget in enumerate(
                self.page_widgets
            ):

                page = output_document.load_page(
                    page_number
                )

                page_width = page.rect.width
                page_height = page.rect.height

                for stroke in widget.strokes:

                    points = stroke["points"]

                    if not points:
                        continue

                    pdf_points = []

                    for point in points:

                        x = point.x() * page_width
                        y = point.y() * page_height

                        pdf_points.append(
                            pymupdf.Point(x, y)
                        )

                    # Convert screen pen width to PDF units
                    pdf_width = (
                        stroke["width"]
                        * page_width
                        / widget.width()
                    )

                    annotation = page.add_ink_annot(
                        [pdf_points]
                    )

                    color = QColor(
                        stroke["color"]
                    )

                    annotation.set_colors(
                        stroke={
                            color.redF(),
                            color.greenF(),
                            color.blueF()
                        }
                    )

                    annotation.set_border(
                        width=max(0.5, pdf_width)
                    )

                    annotation.update()

            output_document.save(
                output_path,
                garbage=4,
                deflate=True
            )

            output_document.close()

            QMessageBox.information(
                self,
                "PDF Saved",
                f"Annotated PDF saved successfully:\n{output_path}"
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Save Error",
                f"Unable to save the PDF:\n{error}"
            )

