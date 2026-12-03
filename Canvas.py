import sys
import pymupdf
import cv2
from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import  QWidget
from Design import *
import numpy as np




class BoardCanvas(QWidget):
    image_right_clicked = pyqtSignal(object)

    def __init__(self):
        super().__init__()

        self.setMinimumSize(500, 400)

        self.strokes = []
        self.color = PEN_COLORS[0]
        self.pen_width = 4

        self._current = None

        self.images = []  # Liste des images du Whiteboard
        self.selected_image_index = None
        self._moving_image_index = None

        self.eraser = False

        self.zoom_factor = 1.0
        self.move_mode = False
        self._moving = False
        self._last_position = None


        self._current = None

        self.images = []
        self.selected_image_index = None
        self._moving_image_index = None

        self.eraser = False

        self.zoom_factor = 1.0
        self.move_mode = False

        # Gestion des interactions sans clic maintenu
        self.interaction_active = False
        self._last_position = None

        # Recevoir les mouvements même sans bouton souris enfoncé
        self.setMouseTracking(True)

        self.setCursor(Qt.CursorShape.CrossCursor)

    def stop_interaction(self):

        self.interaction_active = False

        # Arrêter le dessin
        self._current = None

        # Arrêter le déplacement
        self._moving_image_index = None
        self._last_position = None

        # Restaurer le curseur selon le mode
        if self.move_mode:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

        elif self.eraser:
            self.setCursor(Qt.CursorShape.ForbiddenCursor)

        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

        self.update()


    def get_image_at(self, position):

        # Parcourir les images de la plus récente à la plus ancienne
        for index in reversed(range(len(self.images))):

            if self.get_image_rect(index).contains(position):
                return index

        return None
    
    def get_image_rect(self, index):

        if index < 0 or index >= len(self.images):
            return QRectF()

        pixmap = self.images[index]["pixmap"]

        if pixmap.isNull():
            return QRectF()

        scaled = pixmap.scaled(
            int(self.width() * self.zoom_factor),
            int(self.height() * self.zoom_factor),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        offset = self.images[index]["offset"]

        x = (self.width() - scaled.width()) / 2 + offset.x()
        y = (self.height() - scaled.height()) / 2 + offset.y()

        return QRectF(x, y, scaled.width(), scaled.height())

    def set_pen_color(self, color):

        self.stop_interaction()

        self.color = color
        self.eraser = False
        self.move_mode = False

        self.setCursor(Qt.CursorShape.CrossCursor)
        self.update()

    def set_pen_width(self, width):

        self.stop_interaction()

        self.pen_width = width
        self.eraser = False
        self.move_mode = False

        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_eraser(self):

        self.stop_interaction()

        self.eraser = True
        self.move_mode = False

        self.setCursor(Qt.CursorShape.ForbiddenCursor)

    def set_move_mode(self):

        self.stop_interaction()

        self.move_mode = True
        self.eraser = False

        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def undo(self):
        if self.strokes:
            self.strokes.pop()
            self.update()

    def show_image(self, pixmap, offset=None):
        if offset is None:
            offset = QPointF(0, 0)
        self.images.append({
            "pixmap": pixmap,
            "offset": QPointF(offset)
        })
        self.selected_image_index = len(self.images) - 1
        self.update()

    def clear_board(self):

        self.stop_interaction()

        self.strokes.clear()
        self.images.clear()

        self.selected_image_index = None
        self.zoom_factor = 1.0

        self.update()

    def zoom_in(self):
        self.zoom_factor = min(
            4.0, self.zoom_factor * 1.2
        )
        self.update()

    def zoom_out(self):
        self.zoom_factor = max(
            0.25, self.zoom_factor / 1.2
        )
        self.update()

    def original_view(self):

        self.zoom_factor = 1.0

        for image_data in self.images:
            image_data["offset"] = QPointF(0, 0)

        self.update()
    
    def keyPressEvent(self, event):

        if event.key() == Qt.Key.Key_Left:
            print("PREVIOUS DETECTED")

        elif event.key() == Qt.Key.Key_Right:
            print("NEXT DETECTED")

    """
    # le cas de pas de clic maintanue :
    def mousePressEvent(self, event):

        position = QPointF(event.position())

        # -----------------------------------------
        # CLIC DROIT : sélection d'une image
        # -----------------------------------------

        if event.button() == Qt.MouseButton.RightButton:

            print("RIGHT CLICK DETECTED")

            index = self.get_image_at(position)

            if index is not None:

                self.selected_image_index = index

                self.image_right_clicked.emit(
                    event.globalPosition().toPoint()
                )

            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        print("LEFT CLICK DETECTED")

        # -----------------------------------------
        # SI UNE INTERACTION EST DEJA ACTIVE
        # DEUXIEME CLIC = ARRETER L'ACTION
        # -----------------------------------------

        if self.interaction_active:

            self.stop_interaction()

            print("INTERACTION STOPPED")

            return

        # -----------------------------------------
        # MODE MOVE
        # -----------------------------------------

        if self.move_mode:

            index = self.get_image_at(position)

            if index is None:
                return

            self.selected_image_index = index
            self._moving_image_index = index
            self._last_position = position

            self.interaction_active = True

            self.setCursor(Qt.CursorShape.ClosedHandCursor)

            print("IMAGE SELECTED - MOVEMENT STARTED")

            return

        # -----------------------------------------
        # MODE PEN / ERASER
        # -----------------------------------------

        self._current = [position]

        color = "#FFFFFF" if self.eraser else self.color

        width = (
            max(18, self.pen_width * 4)
            if self.eraser
            else self.pen_width
        )

        self.strokes.append((color, width, self._current))

        self.interaction_active = True

        print("DRAWING STARTED")

        self.update()
    """
    def mousePressEvent(self, event):
        position = QPointF(event.position())

        # -----------------------------------------
        # CLIC DROIT : sélection d'une image
        # -----------------------------------------
        if event.button() == Qt.MouseButton.RightButton:

            index = self.get_image_at(position)

            if index is not None:
                self.selected_image_index = index
                self.image_right_clicked.emit(
                    event.globalPosition().toPoint()
                )

            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        print("LEFT CLICK DETECTED")

        # -----------------------------------------
        # DEUXIEME CLIC : ARRETER L'INTERACTION
        # -----------------------------------------
        if self.interaction_active:

            self.stop_interaction()

            print("INTERACTION STOPPED")

            return

        # -----------------------------------------
        # MODE DEPLACEMENT D'IMAGE
        # -----------------------------------------
        if self.move_mode:

            index = self.get_image_at(position)

            if index is None:
                return

            self.selected_image_index = index
            self._moving_image_index = index
            self._last_position = position
            self.interaction_active = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

            print("IMAGE MOVEMENT STARTED")

            return

        # -----------------------------------------
        # MODE DESSIN / GOMME
        # -----------------------------------------
        self._current = [position]

        color = "#FFFFFF" if self.eraser else self.color

        width = (
            max(18, self.pen_width * 4)
            if self.eraser
            else self.pen_width
        )

        self.strokes.append((color, width, self._current))

        self.interaction_active = True

        print("DRAWING STARTED")

        self.update()
        
    def mouseMoveEvent(self, event):

        position = QPointF(event.position())

        if not self.interaction_active:
            return

        # -----------------------------------------
        # DEPLACEMENT D'UNE IMAGE
        # -----------------------------------------
        if self._moving_image_index is not None:

            delta = position - self._last_position

            self.images[self._moving_image_index]["offset"] += delta

            self._last_position = position

            self.update()

            return

        # -----------------------------------------
        # DESSIN / GOMME
        # -----------------------------------------
        if self._current is not None:

            self._current.append(position)

            self.update()
            
    def mouseReleaseEvent(self, event):
        pass

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.fillRect(self.rect(), QColor("white"))

        # Dessiner toutes les images
        for image_data in self.images:

            pixmap = image_data["pixmap"]

            if pixmap.isNull():
                continue

            scaled = pixmap.scaled(
                int(self.width() * self.zoom_factor),
                int(self.height() * self.zoom_factor),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

            offset = image_data["offset"]

            x = (self.width() - scaled.width()) / 2 + offset.x()
            y = (self.height() - scaled.height()) / 2 + offset.y()

            painter.drawPixmap(int(x), int(y), scaled)

        # Dessiner les traits
        for color, width, points in self.strokes:

            if not points:
                continue

            painter.setPen(
                QPen(
                    QColor(color),
                    width,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin
                )
            )

            if len(points) == 1:
                painter.drawPoint(points[0])

            else:
                for first, second in zip(points, points[1:]):
                    painter.drawLine(first, second)

    def delete_selected_image(self):

        index = self.selected_image_index

        if index is None or not (0 <= index < len(self.images)):
            return

        self.images.pop(index)

        self.selected_image_index = None
        self._moving_image_index = None
        self._last_position = None

        self.update()

