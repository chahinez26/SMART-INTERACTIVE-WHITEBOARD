import sys
import cv2 
import subprocess
from pathlib import Path
from PyQt6.QtCore import Qt, QEvent, QTimer , QPoint
from PyQt6.QtGui import ( QPainter, QPen, QColor, QPixmap, QImage , QPainterPath,QFont, QCursor )
from PyQt6.QtWidgets import ( QApplication, QMainWindow, QWidget, QFrame, QLabel, QHBoxLayout, QVBoxLayout, QStackedWidget, QPushButton, QFileDialog, QMessageBox, QButtonGroup, QMenu, QDockWidget, QSlider,QGroupBox ,QSpinBox, QLineEdit, QFormLayout )
from Design import *
import numpy as np
from Fonctionalite.color_conversion import *
from Fonctionalite.color_based_segmentation import *
from Fonctionalite.image_enhancement import *
from Fonctionalite.filtering_edge_detection import *
from pdf_page import PdfViewer
from Canvas import *
from Calibration.Config_mage import read_config, update_config
from Detection.detection_hand import HandDetector
from remote_controller import RemoteController
from pynput.mouse import Controller, Button


from Calibration.calibration import (
    load_calibration,
    camera_to_canvas
)

class HistogramWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.original_image = None
        self.current_image = None

        self.setMinimumSize(360, 260)

        self.setStyleSheet("""
            background-color: white;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
        """)

    def set_images(self, original, current):

        self.original_image = (
            original.copy() if original is not None else None
        )

        self.current_image = (
            current.copy() if current is not None else None
        )

        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.fillRect(self.rect(), QColor("#FFFFFF"))

        if self.original_image is None or self.current_image is None:
            painter.setPen(QColor("#64748B"))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "No histogram available"
            )
            painter.end()
            return

        # Dimensions du graphique
        left = 55
        right = 20
        top = 45
        bottom = 45

        graph_width = self.width() - left - right
        graph_height = self.height() - top - bottom

        if graph_width <= 0 or graph_height <= 0:
            painter.end()
            return

        # Conversion en niveaux de gris
        original_gray = cv2.cvtColor(
            self.original_image,
            cv2.COLOR_RGB2GRAY
        )

        current_gray = cv2.cvtColor(
            self.current_image,
            cv2.COLOR_RGB2GRAY
        )

        # Calcul des histogrammes
        hist_original = cv2.calcHist(
            [original_gray], [0], None, [256], [0, 256]
        ).flatten()

        hist_current = cv2.calcHist(
            [current_gray], [0], None, [256], [0, 256]
        ).flatten()

        max_value = max(
            hist_original.max(),
            hist_current.max(),
            1
        )

        # Légende
        painter.setFont(QFont("Segoe UI", 8))

        painter.setPen(
            QPen(QColor("#94A3B8"), 2, Qt.PenStyle.DashLine)
        )
        painter.drawLine(160, 23, 185, 23)

        painter.setPen(QColor("#475569"))
        painter.drawText(190, 27, "Original")

        painter.setPen(
            QPen(QColor("#6366F1"), 2)
        )
        painter.drawLine(255, 23, 280, 23)

        painter.setPen(QColor("#475569"))
        painter.drawText(285, 27, "Current")

        # Grille et graduations de l'axe Y
        painter.setFont(QFont("Segoe UI", 8))

        for i in range(5):

            ratio = i / 4

            y = top + graph_height - ratio * graph_height

            painter.setPen(QPen(QColor("#E2E8F0"), 1))

            painter.drawLine(
                left, int(y),
                left + graph_width, int(y)
            )

            value = int(max_value * ratio)

            painter.setPen(QColor("#64748B"))

            painter.drawText(
                3, int(y) + 4, str(value)
            )

        # Graduations de l'axe X
        for intensity in [0, 64, 128, 192, 255]:

            x = left + (intensity / 255) * graph_width

            painter.setPen(QPen(QColor("#CBD5E1"), 1))

            painter.drawLine(
                int(x), top,
                int(x), top + graph_height
            )

            painter.setPen(QColor("#475569"))

            painter.drawText(
                int(x) - 10,
                top + graph_height + 18,
                str(intensity)
            )

        # Tracé des courbes
        def draw_curve(histogram, color, style):

            path = QPainterPath()

            for i in range(256):

                x = left + (i / 255) * graph_width

                y = (
                    top + graph_height
                    - (histogram[i] / max_value) * graph_height
                )

                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            painter.setPen(QPen(color, 1.8, style))
            painter.drawPath(path)

        # Histogramme original
        #draw_curve(hist_original,QColor("#94A3B8"),Qt.PenStyle.DashLine)

        # Histogramme actuel
        draw_curve(hist_current,QColor("#6366F1"),Qt.PenStyle.SolidLine)

        # Titres des axes
        painter.setPen(QColor("#334155"))
        painter.setFont(QFont("Segoe UI", 8))

        painter.drawText(
            left + graph_width // 2 - 35,
            self.height() - 5,
            "Intensity (0-255)"
        )

        painter.end()

# dessiner un widget transparent qui couvre le centralWidget() 
# toute la zone de l'application contenant la sidebar, la toolbar et la page active.
class HandPointerOverlay(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.position = None

        # Transparent background
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True
        )

        # Do not block mouse events
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True
        )

        self.setStyleSheet("background: transparent;")

        self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def set_pointer_position(self, position):

        self.position = position
        self.update()

    def paintEvent(self, event):

        if self.position is None:
            return

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        x, y = self.position

        painter.setPen(
            QPen(QColor("#EF4444"), 3)
        )

        painter.setBrush(
            QColor(239, 68, 68, 80)
        )

        painter.drawEllipse(
            int(x - 10),
            int(y - 10),
            20,
            20
        )

        painter.end()

class CalibrationGridOverlay(QWidget):
    """Transparent nine-point reference grid over the full app surface."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("background: transparent;")
        self.setGeometry(parent.rect())
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fractions = (0.10, 0.50, 0.90)
        painter.setFont(QFont("Arial", 12, QFont.Weight.Bold))

        for row, fy in enumerate(fractions):
            for col, fx in enumerate(fractions):
                x = int(round(fx * (self.width() - 1)))
                y = int(round(fy * (self.height() - 1)))

                # White outline improves visibility on both light and dark pages.
                painter.setPen(QPen(QColor(255, 255, 255, 230), 7))
                painter.drawLine(x - 13, y, x + 13, y)
                painter.drawLine(x, y - 13, x, y + 13)
                painter.drawEllipse(x - 5, y - 5, 10, 10)

                painter.setPen(QPen(QColor("#E11D48"), 3))
                painter.drawLine(x - 13, y, x + 13, y)
                painter.drawLine(x, y - 13, x, y + 13)
                painter.drawEllipse(x - 5, y - 5, 10, 10)

                number = row * 3 + col + 1
                painter.setPen(QColor("#E11D48"))
                painter.drawText(x + 16, y - 10, str(number))

        painter.end()


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Smart Board")
        # self.resize(1360, 820)
        self.vision_open = False
        self.vision_buttons = {}

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        self.root_widget = root

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = self._build_sidebar()
        layout.addWidget(self.sidebar)

        self.workspace = self._build_workspace()
        layout.addWidget(self.workspace, 1)

        # PDF fullscreen state
        self._pdf_fullscreen = False
        self._fullscreen_was_maximized = False

        # Connect PDF fullscreen button
        self.pdf_viewer.fullscreen_requested.connect(
            self.toggle_pdf_fullscreen
        )

        self.active_vision_tool = None

        # COLOR SEGMENTATION PANEL
        self.segmentation_panel = self._build_segmentation_panel()
        self.addDockWidget(
            Qt.DockWidgetArea.RightDockWidgetArea,
            self.segmentation_panel
        )
        self.segmentation_panel.hide()

        # HISTOGRAM PANEL
        self.histogram_panel = self._build_histogram_panel()
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,self.histogram_panel)
        self.histogram_panel.hide()

        # IMAGE ENHANCEMENT PANEL
        self.enhancement_panel = self._build_enhancement_panel()
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,self.enhancement_panel)
        self.enhancement_panel.hide()

        # IMAGE ENHANCEMENT VARIABLES
        self.enhancement_source_index = None
        self.enhancement_original_image = None
        self.enhancement_current_image = None
        self.enhancement_method = None


        # ENHANCEMENT CONTROLS
        self.brightness_slider.valueChanged.connect(self.update_brightness_contrast)
        self.contrast_slider.valueChanged.connect(self.update_brightness_contrast)
        self.enhancement_reset_button.clicked.connect(self.reset_brightness_contrast)

        self.go("vision")

        # Global hand pointer overlay
        self.pointer_overlay = HandPointerOverlay(
        self.root_widget
        )
        self.pointer_overlay.raise_()

        # Calibration controls (the external scripts temporarily own the camera).
        self.calibration_grid = CalibrationGridOverlay(self.root_widget)
        self.root_widget.installEventFilter(self)
        self.calibration_process = None
        self.calibration_process_kind = None
        self.calibration_process_timer = QTimer(self)
        self.calibration_process_timer.setInterval(400)
        self.calibration_process_timer.timeout.connect(self.check_calibration_process)

        # HAND TRACKING
        self.hand_detector = None
        self.camera = None
        self.hand_timer = QTimer(self)

        self.hand_timer.timeout.connect(
            self.update_hand_pointer
        )

        QTimer.singleShot(2000, self.start_hand_tracking)


        self.go("vision")
        # REMOTE CONTROLLER
         # Gestion du déplacement logiciel des panneaux flottants
        self.panel_drag_active = False
        self.panel_drag_target = None
        self.panel_drag_offset = None

        self.panel_drag_timer = QTimer(self)
        self.panel_drag_timer.timeout.connect(self.move_floating_panel)

        self.go("vision")

        self.mouse_controller = Controller()
        self.remote_controller = RemoteController(self)
        self.remote_controller.next_pressed.connect(self.handle_next_pressed)
        self.remote_controller.next_released.connect(self.handle_next_released)
        self.remote_controller.previous_requested.connect(self.handle_previous)
        self.remote_controller.start()



    def start_panel_drag(self, dock, global_pos):

        self.panel_drag_active = True
        self.panel_drag_target = dock

        # Distance entre le pointeur et le coin supérieur gauche du panneau
        self.panel_drag_offset = global_pos - dock.frameGeometry().topLeft()

        self.panel_drag_timer.start(16)

        print("[PANEL] DRAG STARTED")


    def move_floating_panel(self):

        if not self.panel_drag_active:
            return

        if self.panel_drag_target is None:
            return

        global_pos = QCursor.pos()

        new_position = global_pos - self.panel_drag_offset

        self.panel_drag_target.move(new_position)


    def stop_panel_drag(self):

        self.panel_drag_timer.stop()

        self.panel_drag_active = False
        self.panel_drag_target = None
        self.panel_drag_offset = None

        print("[PANEL] DRAG STOPPED")

    def handle_next_pressed(self):

        # Si un déplacement est déjà actif, le deuxième NEXT l'arrête
        if self.panel_drag_active:
            self.stop_panel_drag()
            return

        # Vérifier si le pointeur se trouve sur un panneau flottant
        global_pos = QCursor.pos()
        widget = QApplication.widgetAt(global_pos)

        dock = None
        current = widget

        while current is not None:

            if isinstance(current, QDockWidget):
                dock = current
                break

            current = current.parentWidget()

        # Si le pointeur est sur la barre de titre du panneau
        if dock is not None:

            local_pos = dock.mapFromGlobal(global_pos)

            # Zone de titre : les 35 premiers pixels
            # On exclut la zone du bouton X à droite
            if 0 <= local_pos.y() <= 35 and local_pos.x() < dock.width() - 45:

                self.start_panel_drag(dock, global_pos)
                return

        # Sinon, effectuer un clic gauche normal
        print("[MAIN] NEXT CLICK")
        self.mouse_controller.click(Button.left)

    def handle_next_released(self):
        pass


    def handle_previous(self):
        self.mouse_controller.click(Button.right)
        print("[MAIN] RIGHT CLICK")

    # CALIBRATION WORKFLOW

    def eventFilter(self, watched, event):
        if watched is self.root_widget and event.type() == QEvent.Type.Resize:
            if hasattr(self, "calibration_grid"):
                self.calibration_grid.setGeometry(self.root_widget.rect())
        return super().eventFilter(watched, event)

    def show_calibration_grid(self, visible):
        self.calibration_grid.setGeometry(self.root_widget.rect())
        self.calibration_grid.setVisible(visible)
        if visible:
            self.calibration_grid.raise_()

    def release_hand_tracking_camera(self):
        """Stop MediaPipe and release the webcam before launching a test script."""
        self.hand_timer.stop()
        self.pointer_overlay.set_pointer_position(None)

        if self.camera is not None:
            self.camera.release()
            self.camera = None

        if self.hand_detector is not None:
            self.hand_detector.close()
            self.hand_detector = None

    def launch_calibration_script(self, script_name, process_kind):
        if self.calibration_process is not None and self.calibration_process.poll() is None:
            QMessageBox.warning(
                self, "Calibration already running",
                "A calibration process is already running. Finish it before starting another one."
            )
            return

        project_dir = Path(__file__).resolve().parent
        script_path = project_dir / "Calibration" / script_name
        if not script_path.is_file():
            QMessageBox.critical(
                self, "Missing script",
                f"Cannot find the calibration script:\n{script_path}"
            )
            return

        # The main application uses the webcam for hand tracking. Release it first.
        self.release_hand_tracking_camera()

        try:
            self.calibration_process = subprocess.Popen(
                [sys.executable, str(script_path)],
                cwd=str(project_dir)
            )
            self.calibration_process_kind = process_kind
            self.calibration_process_timer.start()
            self.start_calibration_button.setEnabled(False)
            self.accuracy_test_button.setEnabled(False)
            self.status_value.setText(f"● {process_kind} running")

        except Exception as error:
            self.show_calibration_grid(False)
            self.calibration_process = None
            self.calibration_process_kind = None
            self.start_calibration_button.setEnabled(True)
            self.accuracy_test_button.setEnabled(True)
            QMessageBox.critical(self, "Unable to start calibration", str(error))
            self.start_hand_tracking()

    def start_four_point_calibration(self):
        self.show_calibration_grid(False)
        self.launch_calibration_script(
            "04-calibrate_four_points.py", "Four-point calibration"
        )

    def start_accuracy_test(self):
        self.show_calibration_grid(True)
        self.launch_calibration_script(
            "05-accuracy_test.py", "Calibration accuracy test"
        )

    def check_calibration_process(self):
        if self.calibration_process is None:
            self.calibration_process_timer.stop()
            return

        return_code = self.calibration_process.poll()
        if return_code is None:
            return

        self.calibration_process_timer.stop()
        process_kind = self.calibration_process_kind or "Calibration process"
        self.calibration_process = None
        self.calibration_process_kind = None

        self.show_calibration_grid(False)
        self.start_calibration_button.setEnabled(True)
        self.accuracy_test_button.setEnabled(True)

        if return_code == 0:
            self.status_value.setText(f"● {process_kind} finished")
            if process_kind == "Four-point calibration":
                QMessageBox.information(
                    self, "Calibration saved",
                    "The four-point calibration script finished. The new homography "
                    "has been saved to the calibration file."
                )
            elif process_kind == "Calibration accuracy test":
                QMessageBox.information(
                    self, "Accuracy test finished",
                    "The accuracy test is finished. Check its terminal output for "
                    "the mean and maximum errors."
                )
        else:
            self.status_value.setText(f"● {process_kind} ended with an error")
            QMessageBox.warning(
                self, "Calibration process",
                f"{process_kind} finished with exit code {return_code}.\n"
                "Check the terminal for details."
            )

        # Reload the newly saved homography and restart hand tracking.
        self.start_hand_tracking()

    # hand
    def start_hand_tracking(self):

        try:
            # Read project configuration
            config = read_config()

            # Load saved homography
            project_dir = Path(__file__).resolve().parent

            calibration_path = (
                project_dir / config["calibration_file"]
            )

            self.calibration = load_calibration(
                calibration_path
            )

            # Open camera
        
            self.camera = cv2.VideoCapture(
                config["camera_index"],
                cv2.CAP_DSHOW
            )
            """   
            self.camera.set(
                cv2.CAP_PROP_FRAME_WIDTH,
                config["camera_width"]
            )

            self.camera.set(
                cv2.CAP_PROP_FRAME_HEIGHT,
                config["camera_height"]
            )
            """
            if not self.camera.isOpened():
                raise RuntimeError(
                    "Unable to open the camera."
                )

            # ==========================================
            # WAIT FOR A VALID CAMO FRAME
            # ==========================================

            import time

            valid_frame = False

            print("[CAMERA] Waiting for Camo stream initialization...")

            # Laisser Camo initialiser son flux vidéo
            time.sleep(3)

            print("[CAMERA] Checking video frames...")

            for attempt in range(30):

                success, frame = self.camera.read()

                if success and frame is not None:

                    mean_value = frame.mean()
                    max_value = frame.max()

                    print(
                        f"[CAMERA] Attempt {attempt + 1} | "
                        f"Mean={mean_value:.2f} | Max={max_value}"
                    )

                    if mean_value > 1:

                        valid_frame = True

                        print("[CAMERA] Valid frame received!")
                        break

                time.sleep(0.1)

            if not valid_frame:

                raise RuntimeError(
                    "Camo camera opened, but no valid video frame was received."
                )

            # Initialize MediaPipe
            self.hand_detector = HandDetector(
                alpha=0.5,
                min_detection_confidence=0.6,
                min_tracking_confidence=0.5,
                require_pointing=False
            )

            print("Calibration canvas:",
                  self.calibration["canvas_width"],
                  "x",
                  self.calibration["canvas_height"])

            print("Actual BoardCanvas:",
                  self.canvas.width(),
                  "x",
                  self.canvas.height())
            
            # Start processing frames
            self.hand_timer.start(30)

            self.status_value.setText(
                "● Hand tracking active"
            )

        except Exception as error:

            if self.camera is not None:
                self.camera.release()
                self.camera = None

            QMessageBox.critical(
                self,
                "Hand Tracking Error",
                str(error)
            )

        # détecter l'index et transformer ses coordonnées
 
    def update_hand_pointer(self):

        if self.camera is None or self.hand_detector is None:
            return

        success, frame = self.camera.read()

        if not success or frame is None:
            print("[CAMERA ERROR] Unable to read frame")
            self.pointer_overlay.set_pointer_position(None)
            return
        if success and frame is not None:
            print(
                f"[APP CAMERA] Mean={frame.mean():.2f} | "
                f"Max={frame.max()} | Shape={frame.shape}"
            )
        else:
            print("[APP CAMERA] Frame unavailable")
        # ==========================================
        # 1. CAMERA DIAGNOSTIC
        # ==========================================

        frame_mean = frame.mean()
        frame_max = frame.max()

        print(
            f"[CAMERA] Mean={frame_mean:.2f} | "
            f"Max={frame_max}"
        )

        # Save one frame for visual inspection
        if not hasattr(self, "_debug_frame_saved"):

            project_dir = Path(__file__).resolve().parent
            debug_path = project_dir / "debug_frame_app.png"

            cv2.imwrite(str(debug_path), frame)

            print("[DEBUG] Frame saved:", debug_path)

            self._debug_frame_saved = True

        # ==========================================
        # 2. HAND DETECTION
        # ==========================================

        camera_position = self.hand_detector.detect(frame)

        print(
            f"[DETECTION] "
            f"State={self.hand_detector.state} | "
            f"Found={self.hand_detector.found} | "
            f"Position={camera_position}"
        )

        if camera_position is None:

            self.pointer_overlay.set_pointer_position(None)
            return

        # ==========================================
        # 3. HOMOGRAPHY
        # ==========================================

        x_camera, y_camera = camera_position

        canvas_position = camera_to_canvas(
            x_camera,
            y_camera,
            self.calibration
        )

        if canvas_position is None:

            self.pointer_overlay.set_pointer_position(None)
            return

        x_calibrated, y_calibrated = canvas_position

        # ==========================================
        # 4. MAP TO APPLICATION SURFACE
        # ==========================================

        calibrated_width = self.calibration["canvas_width"]
        calibrated_height = self.calibration["canvas_height"]

        surface_width = self.root_widget.width()
        surface_height = self.root_widget.height()

        x_surface = (
            x_calibrated * surface_width / calibrated_width
        )

        y_surface = (
            y_calibrated * surface_height / calibrated_height
        )

        # ==========================================
        # 5. DISPLAY POINTER
        # ==========================================

        self.pointer_overlay.set_pointer_position(
            (x_surface, y_surface)
        )
        global_pos = self.root_widget.mapToGlobal(
        QPoint(int(x_surface), int(y_surface))
        )

        QCursor.setPos(global_pos)
    

    # SIDEBAR
    def _build_sidebar(self):

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(210)

        v = QVBoxLayout(sidebar)
        v.setContentsMargins(14, 25, 14, 18)
        v.setSpacing(4)

        brand = QLabel("Smart Board")
        brand.setObjectName("Brand")

        subtitle = QLabel("Interactive teaching surface")
        subtitle.setObjectName("BrandSub")

        v.addWidget(brand)
        v.addWidget(subtitle)
        v.addSpacing(25)

        section = QLabel("WORKSPACE")
        section.setObjectName("SideSection")

        v.addWidget(section)
        v.addSpacing(7)

        self.nav = {}

        navigation = [
            ("image", "Image", "image"),
            ("vision", "Vision Lab", "vision"),
            ("learn", "Learn", "learn"),
            ("settings", "Settings", "settings")
        ]

        for key, label, icon in navigation:

            button = SideButton(label, icon)

            if key == "image":
                button.clicked.connect(
                    self.toggle_image
                )

            elif key == "vision":
                button.clicked.connect(
                    self.toggle_vision
                )

            else:
                button.clicked.connect(
                    lambda checked=False, k=key: self.go(k)
                )

            self.nav[key] = button
            v.addWidget(button)

            # IMAGE SUBMENU
            if key == "image":

                self.image_submenu = self._make_submenu([
                    ("IMAGE", [
                        (
                            "Add Image",
                            self.add_image
                        ),
                        (
                            "Delete Image",
                            self.delete_current_image
                        ),
                        (
                            "Zoom In",
                            self.canvas_zoom_in
                        ),
                        (
                            "Zoom Out",
                            self.canvas_zoom_out
                        )
                    ])
                ])

                v.addWidget(self.image_submenu)

            # VISION LAB SUBMENU
            if key == "vision":

                self.vision_submenu = self._make_submenu([
                    ("VISION LAB", [
                        (
                            "Conversion de couleur",
                            self.vision_color_conversion
                        ),
                        (
                            "Object detection",
                            self.vision_object_detection
                        ),
                        (
                            "Image enhancement",
                            self.vision_image_enhancement
                        ),
                        (
                        "Filtering & Edge Detection",
                        self.vision_filtering
                        )
                    ])
                ])

                v.addWidget(self.vision_submenu)
            if key == "learn":
                self.learn_submenu = self._make_submenu([
                    ("PDF TOOLS", [
                        ("Open PDF", self.open_pdf_dialog),
                        ("Save PDF", self.save_pdf),
                        ("Zoom In", self.pdf_zoom_in),
                        ("Zoom Out", self.pdf_zoom_out)
                    ])
                ])

                v.addWidget(self.learn_submenu)

        v.addStretch(1)

        status = QFrame()
        status.setObjectName("StatusCard")

        sv = QVBoxLayout(status)
        sv.setContentsMargins(14, 11, 14, 11)

        title = QLabel("POINTER TRACKING")
        title.setObjectName("StatusTitle")

        self.status_value = QLabel("●  Ready")
        self.status_value.setObjectName("StatusValue")

        sv.addWidget(title)
        sv.addWidget(self.status_value)

        v.addWidget(status)

        self.image_submenu.hide()
        self.vision_submenu.hide()

        return sidebar

    def _make_submenu(self, groups):

        container = QWidget()

        layout = QVBoxLayout(container)
        layout.setContentsMargins(17, 1, 3, 8)
        layout.setSpacing(1)

        for group_title, actions in groups:

            heading = QLabel(group_title)
            heading.setObjectName("SideSection")

            heading.setStyleSheet(
                "color:#64748B;font-size:9px;padding:5px 8px 2px;"
            )

            layout.addWidget(heading)

            for label, callback in actions:

                button = QPushButton("›   " + label)
                button.setObjectName("SubButton")

                button.setCursor(
                    Qt.CursorShape.PointingHandCursor
                )

                button.setMinimumHeight(31)

                button.clicked.connect(callback)

                layout.addWidget(button)

        return container

    def _build_shared_toolbar(self):

        toolbar = QFrame()
        toolbar.setObjectName("Toolbar")
        toolbar.setMinimumHeight(95)
        toolbar.setMaximumHeight(105)

        h = QHBoxLayout(toolbar)
        h.setContentsMargins(15, 12, 15, 12)
        h.setSpacing(10)

        # =================================================
        # PEN SIZE
        # =================================================

        pen_group = QFrame()

        pen_layout = QVBoxLayout(pen_group)
        pen_layout.setContentsMargins(3, 0, 3, 0)
        pen_layout.setSpacing(5)

        size_buttons_layout = QHBoxLayout()
        size_buttons_layout.setSpacing(5)

        self.pen_size_group = QButtonGroup(self)
        self.pen_size_group.setExclusive(True)
        self.pen_size_buttons = {}

        for label, width in [
            ("Thin", 2),
            ("Medium", 4),
            ("Thick", 8)
        ]:

            button = QPushButton(label)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCheckable(True)
            button.setFixedSize(65, 34)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.setStyleSheet("""
                QPushButton {
                    background: white;
                    color: #334155;
                    border: 1px solid #CBD5E1;
                    border-radius: 7px;
                    font-weight: 600;
                }

                QPushButton:checked {
                    background: #6366F1;
                    color: white;
                    border: 1px solid #6366F1;
                }

                QPushButton:hover {
                    border: 1px solid #6366F1;
                }
            """)

            button.clicked.connect(
                lambda checked=False, w=width, name=label:
                self.select_pen_size(w, name)
            )

            self.pen_size_group.addButton(button)
            self.pen_size_buttons[label] = button

            size_buttons_layout.addWidget(button)

        pen_layout.addLayout(size_buttons_layout)

        self.pen_size_buttons["Medium"].setChecked(True)

        h.addWidget(pen_group)

        self._add_separator(h)

        # =================================================
        # COLORS
        # =================================================

        color_group_widget = QFrame()

        color_layout = QVBoxLayout(color_group_widget)
        color_layout.setContentsMargins(3, 0, 3, 0)
        color_layout.setSpacing(5)

        colors_layout = QHBoxLayout()
        colors_layout.setSpacing(5)

        self.color_group = QButtonGroup(self)
        self.color_group.setExclusive(True)

        self.color_buttons = []

        color_names = ["Black", "Red", "Blue", "Green"]

        for index, color in enumerate(PEN_COLORS):

            name = color_names[index]

            color_button = QPushButton(name)
            color_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            color_button.setCheckable(True)
            color_button.setFixedSize(65, 34)

            color_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            color_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    border: 2px solid #CBD5E1;
                    border-radius: 7px;
                    font-weight: 600;
                }}

                QPushButton:checked {{
                    border: 3px solid #6366F1;
                }}

                QPushButton:hover {{
                    border: 3px solid #6366F1;
                }}
            """)

            color_button.clicked.connect(
                lambda checked=False, c=color:
                self.select_color(c)
            )

            self.color_group.addButton(color_button)
            self.color_buttons.append(color_button)

            colors_layout.addWidget(color_button)

        color_layout.addLayout(colors_layout)

        self.color_buttons[0].setChecked(True)

        h.addWidget(color_group_widget)

        h.addStretch(1)

        self._add_separator(h)

        # =================================================
        # ACTION BUTTONS
        # =================================================

        self.move_button = QPushButton("Move")
        self.move_button.setCheckable(True)

        self.eraser_button = QPushButton("Erase")
        self.undo_button = QPushButton("Undo")
        self.clear_button = QPushButton("Clear")

        action_buttons = [
            self.move_button,
            self.eraser_button,
            self.undo_button,
            self.clear_button
        ]

        for button in action_buttons:
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setFixedHeight(36)
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            button.setStyleSheet("""
                QPushButton {
                    background: white;
                    color: #334155;
                    border: 1px solid #CBD5E1;
                    border-radius: 7px;
                    padding: 0 10px;
                    font-weight: 600;
                }

                QPushButton:hover {
                    background: #EEF2FF;
                    border: 1px solid #6366F1;
                }

                QPushButton:checked {
                    background: #6366F1;
                    color: white;
                    border: 1px solid #6366F1;
                }
            """)

            h.addWidget(button)

        # Connections
        self.move_button.clicked.connect(self.canvas_move)
        self.eraser_button.clicked.connect(self.canvas_set_eraser)
        self.undo_button.clicked.connect(self.canvas_undo)
        self.clear_button.clicked.connect(self.canvas_clear)

        return toolbar
    
    def _build_workspace(self):

        workspace = QWidget()

        v = QVBoxLayout(workspace)
        self.workspace_layout = v
        v.setContentsMargins(26, 22, 26, 22)
        v.setSpacing(14)
        

        # =================================================
        # SHARED TOOLBAR
        # =================================================

        self.shared_toolbar = self._build_shared_toolbar()
        v.addWidget(self.shared_toolbar)

        # =================================================
        # WORKSPACE PAGES
        # =================================================

        self.workspace_stack = QStackedWidget()

        self.whiteboard_page = self._build_whiteboard_page()
        self.learn_page = self._build_learn_page()
        self.settings_page = self._build_settings_page()

        self.workspace_stack.addWidget(self.whiteboard_page)
        self.workspace_stack.addWidget(self.learn_page)
        self.workspace_stack.addWidget(self.settings_page)

        v.addWidget(self.workspace_stack, 1)

        # Whiteboard is the default tool target
        self.active_tool_target = "whiteboard"

        return workspace

    # WHITEBOARD PAGE
    def _build_whiteboard_page(self):

        page = QWidget()

        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)

        canvas_card = make_card()

        cl = QVBoxLayout(canvas_card)
        cl.setContentsMargins(6, 6, 6, 6)

        self.canvas = BoardCanvas()

        self.canvas.image_right_clicked.connect(
            self.show_image_context_menu
        )

        cl.addWidget(self.canvas, 1)

        v.addWidget(canvas_card, 1)

        return page
    
    def _tool_button(self, text, tooltip):

        button = QPushButton(text)

        button.setObjectName("ToolButton")
        button.setFixedSize(38, 36)

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setToolTip(tooltip)

        return button

    def _add_separator(self, layout):

        separator = QFrame()
        separator.setFixedSize(1, 23)

        separator.setStyleSheet(
            f"background:{BORDER};"
        )

        layout.addSpacing(4)
        layout.addWidget(separator)
        layout.addSpacing(4)

    def select_pen_size(self, width, name):

        if self.active_tool_target == "whiteboard":

            self.canvas.set_pen_width(width)

        elif self.active_tool_target == "learn":

            self.pdf_viewer.change_width(width)

        self.move_button.setChecked(False)

        self.status_value.setText(
            f"●  {name} pen selected"
        )


    def select_color(self, color):

        if self.active_tool_target == "whiteboard":

            self.canvas.set_pen_color(color)

        elif self.active_tool_target == "learn":

            self.pdf_viewer.change_color(color)

        self.move_button.setChecked(False)

        self.status_value.setText(
            "●  Pen color changed"
        )

    def canvas_set_eraser(self):

        if self.active_tool_target == "whiteboard":

            self.canvas.set_eraser()

        elif self.active_tool_target == "learn":

            self.pdf_viewer.activate_eraser()

        self.move_button.setChecked(False)

        self.status_value.setText(
            "●  Eraser selected"
        )


    def canvas_undo(self):

        if self.active_tool_target == "whiteboard":

            self.canvas.undo()

        elif self.active_tool_target == "learn":

            self.pdf_viewer.undo()

        self.status_value.setText(
            "●  Last action undone"
        )


    def canvas_clear(self):

        if self.active_tool_target == "whiteboard":

            message = "Are you sure you want to clear the whiteboard?"

        else:

            message = "Are you sure you want to clear annotations on this PDF page?"

        reply = QMessageBox.question(
            self,
            "Clear",
            message,
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:

            if self.active_tool_target == "whiteboard":

                self.canvas.clear_board()

            elif self.active_tool_target == "learn":

                self.pdf_viewer.clear_annotations()

            self.status_value.setText("●  Content cleared")


    def canvas_move(self):

        if self.active_tool_target != "whiteboard":

            self.move_button.setChecked(False)
            return

        if self.move_button.isChecked():

            self.canvas.set_move_mode()

            self.status_value.setText(
                "●  Move mode selected"
            )

        else:

            self.canvas.set_pen_color(self.canvas.color)

            self.status_value.setText(
                "●  Pen mode selected"
            )


    # IMAGE ACTIONS
    def add_image(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose an image",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )

        if not path:
            return

        pixmap = QPixmap(path)

        if pixmap.isNull():

            QMessageBox.warning(
                self,
                "Image error",
                "Unable to load this image."
            )

            return

        self.canvas.show_image(pixmap)

        self.status_value.setText(
            f"●  Image loaded: {Path(path).name}"
        )

    def canvas_zoom_in(self):

        self.canvas.zoom_in()

        self.status_value.setText(
            "●  Zoom in"
        )

    def canvas_zoom_out(self):

        self.canvas.zoom_out()

        self.status_value.setText(
            "●  Zoom out"
        )

    def canvas_original_view(self):

        self.canvas.original_view()

        self.status_value.setText(
            "●  Original view"
        )

    def delete_current_image(self):

        self.canvas.delete_selected_image()

        self.status_value.setText(
            "●  Selected image deleted"
        )

    def toggle_image(self):

        if self.image_submenu.isVisible():
            self.image_submenu.hide()
        else:
            self.image_submenu.show()

    # VISION LAB MENU
    def toggle_vision(self):

        self.go("vision")

        self.vision_open = not self.vision_open

        self.vision_submenu.setVisible(
            self.vision_open
        )

    def show_image_context_menu(self, global_position):

        if self.active_vision_tool is None:
            self.status_value.setText(
                "● Select a Vision Lab tool first"
            )
            return

        # Récupérer l'indice de l'image sélectionnée
        image_index = self.canvas.selected_image_index

        if image_index is None:
            return

        menu = QMenu(self)

        if self.active_vision_tool == "Color Conversion":

            hsv_action = menu.addAction("RGB to HSV")
            bgr_action = menu.addAction("RGB to BGR")
            gray_action = menu.addAction("RGB to Grayscale")
            ycrcb_action = menu.addAction("RGB to YCrCb")

            selected = menu.exec(global_position)

            if selected == hsv_action:
                self.apply_color_conversion("HSV", image_index)

            elif selected == bgr_action:
                self.apply_color_conversion("BGR", image_index)

            elif selected == gray_action:
                self.apply_color_conversion("Grayscale", image_index)

            elif selected == ycrcb_action:
                self.apply_color_conversion("YCrCb", image_index)
        
        elif self.active_vision_tool == "Object Detection by Color":

                green_action = menu.addAction("Select Green")
                red_action = menu.addAction("Select Red")
                blue_action = menu.addAction("Select Blue")
                yellow_action = menu.addAction("Select Yellow")

                menu.addSeparator()

                apply_action = menu.addAction("Apply Mask")

                selected = menu.exec(global_position)

                if selected == green_action:
                    self.prepare_color_segmentation("Green", image_index)

                elif selected == red_action:
                    self.prepare_color_segmentation("Red", image_index)

                elif selected == blue_action:
                    self.prepare_color_segmentation("Blue", image_index)

                elif selected == yellow_action:
                    self.prepare_color_segmentation("Yellow", image_index)

                elif selected == apply_action:
                    self.apply_color_segmentation(image_index)
        elif self.active_vision_tool == "Image Enhancement":

            histogram_action = menu.addAction("Show Histogram")
            enhancement_action = menu.addAction("Enhancement")

            menu.addSeparator()

            normalization_action = menu.addAction("Normalization")
            equalization_action = menu.addAction("Equalization")
            clahe_action = menu.addAction("CLAHE")

            selected_action = menu.exec(global_position)

            if selected_action == histogram_action:

                self.show_image_histogram(image_index)

            elif selected_action == enhancement_action:

                self.prepare_image_enhancement(image_index)

            elif selected_action == normalization_action:

                self.apply_image_enhancement(
                    "normalization", image_index
                )

            elif selected_action == equalization_action:

                self.apply_image_enhancement(
                    "equalization", image_index
                )

            elif selected_action == clahe_action:

                self.apply_image_enhancement(
                    "clahe", image_index
                )
        elif self.active_vision_tool == "Filtering & Edge Detection":
            mean_action = menu.addAction("Mean Filter")
            median_action = menu.addAction("Median Filter")
            gaussian_action = menu.addAction("Gaussian Filter")

            menu.addSeparator()

            # EDGE DETECTION
            gradient_action = menu.addAction("Gradient")
            sobel_action = menu.addAction("Sobel")

            menu.addSeparator()

            # SHARPENING
            laplacian_action = menu.addAction("Laplacian Sharpening")
            sharpening_action = menu.addAction("Sharpening Filter")

            selected_action = menu.exec(global_position)

            if selected_action == mean_action:
                self.apply_filtering_operation("mean", image_index)

            elif selected_action == median_action:
                self.apply_filtering_operation("median", image_index)

            elif selected_action == gaussian_action:
                self.apply_filtering_operation("gaussian", image_index)

            elif selected_action == gradient_action:
                self.apply_filtering_operation("gradient", image_index)

            elif selected_action == sobel_action:
                self.apply_filtering_operation("sobel", image_index)

            elif selected_action == laplacian_action:
                self.apply_filtering_operation("laplacian_sharpening", image_index)

            elif selected_action == sharpening_action:
                self.apply_filtering_operation("sharpening", image_index)
    
    def _vision_placeholder(self, title):

        self.status_value.setText(
            f"●  {title} selected"
        )

        QMessageBox.information(
            self,
            title,
            f"{title} is present in the interface. "
            "Its processing function will be connected later."
        )

    def vision_color_conversion(self):
        self.select_vision_tool("Color Conversion")

    def vision_object_detection(self):
        self.select_vision_tool("Object Detection by Color")

    def vision_image_enhancement(self):
        self.select_vision_tool("Image Enhancement")

    def vision_filtering(self):
        self.select_vision_tool("Filtering & Edge Detection")
    
    def select_vision_tool(self, tool):

        self.segmentation_panel.hide()
        self.enhancement_panel.hide()
        self.histogram_panel.hide()

        if tool == "Object Detection by Color":

            self.segmentation_panel.show()
            self.segmentation_panel.raise_()

        self.active_vision_tool = tool

        self.status_value.setText(f"● {tool} selected")

    def resizeEvent(self, event):

     super().resizeEvent(event)
     if hasattr(self, "pointer_overlay"):
        self.pointer_overlay.setGeometry(self.root_widget.rect())
        self.pointer_overlay.raise_()
     if hasattr(self, "root_widget"):
        print("Root widget:",self.root_widget.width(),"x",self.root_widget.height())

    def showEvent(self, event):

     super().showEvent(event)

     screen = self.windowHandle().screen()

     if screen:
        print(
            "Écran actif:",
            screen.name(),
            screen.geometry()
        )    
# Fonctionalite :
    #fonctionali 1
    def apply_color_conversion(self, conversion, image_index):

        # Vérifier que l'indice de l'image est valide
        if image_index < 0 or image_index >= len(self.canvas.images):
            return
        # Récupérer l'image sélectionnée
        source_pixmap = self.canvas.images[image_index]["pixmap"]
        image_rgb = self._pixmap_to_rgb(source_pixmap)
        height, width = image_rgb.shape[:2]

        # Dictionnaire des fonctions de conversion
        conversions = {
            "HSV": rgb_to_hsv,
            "BGR": rgb_to_bgr,
            "Grayscale": rgb_to_grayscale,
            "YCrCb": rgb_to_YCRCb
        }

        # Exécuter la conversion
        result = conversions[conversion](image_rgb)

        # Préparer l'image pour l'affichage
        if conversion == "Grayscale":

            output_image = QImage(
                result.data,
                width,
                height,
                width,
                QImage.Format.Format_Grayscale8
            ).copy()

        else:
            import cv2

            if conversion == "HSV":
                preview = cv2.cvtColor(
                    result, cv2.COLOR_HSV2RGB
                )

            elif conversion == "YCrCb":
                preview = cv2.cvtColor(
                    result, cv2.COLOR_YCrCb2RGB
                )

            else:
                preview = result

            output_image = QImage(
                preview.data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()

        # Ajouter le résultat comme une nouvelle image au centre
        self.canvas.show_image(
            QPixmap.fromImage(output_image)
        )

        # Mettre à jour le statut
        self.status_value.setText(
            f"● RGB to {conversion} applied"
        )

    # fonctionalte 2
    def prepare_color_segmentation(self, color, image_index):

        if not (0 <= image_index < len(self.canvas.images)):
            return

        # Récupérer l'image originale
        source_pixmap = self.canvas.images[image_index]["pixmap"]
        image_rgb = self._pixmap_to_rgb(source_pixmap)
        height, width = image_rgb.shape[:2]

        # Sélectionner les seuils de la couleur
        lower, upper = select_color(color)

        #reenintilise le slider 
        values = {
            "h_min": lower[0],
            "s_min": lower[1],
            "v_min": lower[2],
            "h_max": upper[0],
            "s_max": upper[1],
            "v_max": upper[2]
        }

        for key, value in values.items():
            self.hsv_sliders[key].setValue(int(value))
        # Générer le masque
        mask = generate_mask(
            image_rgb,
            lower,
            upper,
            color_space="RGB"
        )

        # Conserver les informations pour Apply Mask
        self.segmentation_state = {
            "source_index": image_index,
            "source_image": image_rgb,
            "mask": mask,
            "color": color
        }

        # Convertir le masque en QImage
        mask_image = QImage(
            mask.data,
            width,
            height,
            width,
            QImage.Format.Format_Grayscale8
        ).copy()

        # Afficher le masque comme une nouvelle image
        self.canvas.show_image(
            QPixmap.fromImage(mask_image)
        )
        self.segmentation_state["mask_image_index"] = (
            len(self.canvas.images) - 1
        )
        self.status_value.setText(
            f"● {color} mask generated"
        )
    
    def apply_color_segmentation(self, image_index):

        # Vérifier qu'un masque existe
        if not hasattr(self, "segmentation_state"):
            QMessageBox.warning(
                self,
                "Segmentation",
                "Generate a mask first."
            )
            return

        state = self.segmentation_state

        # Vérifier que le masque correspond à cette image
        if state["source_index"] != image_index:
            QMessageBox.warning(
                self,
                "Segmentation",
                "The selected image is not the source image."
            )
            return

        # Appliquer le masque à l'image originale
        result = apply_mask(
            state["source_image"],
            state["mask"]
        )

        height, width, _ = result.shape

        # Convertir le résultat RGB en QImage
        output_image = QImage(
            result.data,
            width,
            height,
            width * 3,
            QImage.Format.Format_RGB888
        ).copy()

        # Afficher le résultat comme une nouvelle image
        self.canvas.show_image(
            QPixmap.fromImage(output_image)
        )

        self.status_value.setText(
            f"● {state['color']} segmentation applied"
        )

        # Libérer l'état de segmentation
        del self.segmentation_state

    def _build_segmentation_panel(self):

        dock = QDockWidget("Color Segmentation", self)

        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea
        )

        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )

        panel = QWidget()
        panel.setMinimumSize(320, 450)

        panel.setStyleSheet("""
            QWidget {
                background-color: #F8FAFC;
                color: #0F172A;
                font-family: 'Segoe UI';
                font-size: 13px;
            }

            QLabel#title {
                font-size: 21px;
                font-weight: bold;
                color: #0F172A;
            }

            QLabel#subtitle {
                color: #64748B;
                font-size: 12px;
            }

            QGroupBox {
                background-color: white;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                margin-top: 18px;
                padding: 15px;
                font-weight: bold;
            }

            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 5px;
                color: #6366F1;
            }

            QSlider::groove:horizontal {
                height: 7px;
                background: #E2E8F0;
                border-radius: 4px;
            }

            QSlider::handle:horizontal {
                background: #6366F1;
                width: 17px;
                height: 17px;
                margin: -5px 0;
                border-radius: 8px;
            }

            QSlider::handle:horizontal:hover {
                background: #4F46E5;
            }

            QPushButton {
                background-color: #6366F1;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 11px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #4F46E5;
            }

            QPushButton#resetButton {
                background-color: #E2E8F0;
                color: #334155;
            }

            QPushButton#resetButton:hover {
                background-color: #CBD5E1;
            }
        """)

        main_layout = QVBoxLayout(panel)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)


        # Sliders
        self.hsv_sliders = {}

        def create_slider_group(group_title, parameters):

            group = QGroupBox(group_title)
            group_layout = QVBoxLayout(group)
            group_layout.setSpacing(13)

            for label, key, maximum in parameters:

                row = QVBoxLayout()

                header = QHBoxLayout()

                name_label = QLabel(label)
                value_label = QLabel("0")
                value_label.setStyleSheet("""
                    color: #6366F1;
                    font-weight: bold;
                """)

                header.addWidget(name_label)
                header.addStretch()
                header.addWidget(value_label)

                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setRange(0, maximum)

                slider.valueChanged.connect(
                    lambda value, lbl=value_label:
                    lbl.setText(str(value))
                )

                slider.valueChanged.connect(
                    self.update_segmentation_mask
                )

                self.hsv_sliders[key] = slider

                row.addLayout(header)
                row.addWidget(slider)

                group_layout.addLayout(row)

            main_layout.addWidget(group)

        create_slider_group(
            "Hue (H)",
            [
                ("Minimum Hue", "h_min", 179),
                ("Maximum Hue", "h_max", 179)
            ]
        )

        create_slider_group(
            "Saturation (S)",
            [
                ("Minimum Saturation", "s_min", 255),
                ("Maximum Saturation", "s_max", 255)
            ]
        )

        create_slider_group(
            "Value (V)",
            [
                ("Minimum Value", "v_min", 255),
                ("Maximum Value", "v_max", 255)
            ]
        )

        main_layout.addStretch()

        # Buttons
        buttons_layout = QHBoxLayout()

        reset_button = QPushButton("Reset")
        reset_button.setObjectName("resetButton")

        apply_button = QPushButton("Apply Mask")

        reset_button.clicked.connect(self.reset_segmentation_sliders)

        apply_button.clicked.connect(
            lambda: self.apply_color_segmentation(
                self.segmentation_state["source_index"]
            ) if hasattr(self, "segmentation_state") else None
        )

        buttons_layout.addWidget(reset_button)
        buttons_layout.addWidget(apply_button)

        main_layout.addLayout(buttons_layout)

        dock.setWidget(panel)

        # Floating window dimensions
        dock.setFloating(True)
        dock.resize(350, 590)
        dock.setMinimumSize(330, 500)

        return dock

    def reset_segmentation_sliders(self):

        if not hasattr(self, "segmentation_state"):
            return

        color = self.segmentation_state["color"]
        lower, upper = select_color(color)

        values = {
            "h_min": lower[0],
            "s_min": lower[1],
            "v_min": lower[2],
            "h_max": upper[0],
            "s_max": upper[1],
            "v_max": upper[2]
        }

        for key, value in values.items():
            self.hsv_sliders[key].setValue(int(value))
            
    def update_segmentation_mask(self):

        if not hasattr(self, "segmentation_state"):
            return

        state = self.segmentation_state

        # Récupération des seuils HSV
        lower = np.array([
            self.hsv_sliders["h_min"].value(),
            self.hsv_sliders["s_min"].value(),
            self.hsv_sliders["v_min"].value()
        ], dtype=np.uint8)

        upper = np.array([
            self.hsv_sliders["h_max"].value(),
            self.hsv_sliders["s_max"].value(),
            self.hsv_sliders["v_max"].value()
        ], dtype=np.uint8)

        # Génération du nouveau masque
        mask = generate_mask(
            state["source_image"],
            lower,
            upper,
            color_space="RGB"
        )

        state["mask"] = mask

        # Conversion du masque en QImage
        height, width = mask.shape

        mask_image = QImage(
            mask.data,
            width,
            height,
            width,
            QImage.Format.Format_Grayscale8
        ).copy()

        # Actualisation de l'image du masque existante
        mask_index = state["mask_image_index"]

        self.canvas.images[mask_index]["pixmap"] = (
            QPixmap.fromImage(mask_image)
        )

        self.canvas.update()

    # fonctionalite3:

    def _pixmap_to_rgb(self, pixmap):

        qimage = pixmap.toImage().convertToFormat(
            QImage.Format.Format_RGB888
        )

        width = qimage.width()
        height = qimage.height()

        buffer = qimage.constBits()
        buffer.setsize(qimage.sizeInBytes())

        array = np.frombuffer(
            buffer,
            dtype=np.uint8
        ).reshape(height, qimage.bytesPerLine())

        return array[:, :width * 3].reshape(
            height, width, 3
        ).copy()

    def prepare_image_enhancement(self, image_index):

        if self.enhancement_source_index != image_index:

            if not self._load_enhancement_source(image_index):
                return

        self.update_enhancement_display()

        # Open only the enhancement panel
        self.enhancement_panel.show()
        self.enhancement_panel.raise_()

        self.status_value.setText(
            "● Brightness and Contrast ready"
        )

    def update_enhancement_display(self):

        if self.enhancement_current_image is None:
            return

        index = self.enhancement_source_index

        if index is None or not (0 <= index < len(self.canvas.images)):
            return

        image = self.enhancement_current_image

        height, width, _ = image.shape

        qimage = QImage(
            image.data,
            width,
            height,
            width * 3,
            QImage.Format.Format_RGB888
        ).copy()

        pixmap = QPixmap.fromImage(qimage)

        # Replace the existing image, do not add another one
        self.canvas.images[index]["pixmap"] = pixmap

        self.canvas.update()

        # Update histogram if visible
        self.enhancement_histogram.set_images(
            self.enhancement_original_image,
            self.enhancement_current_image
        )

    def _load_enhancement_source(self, image_index):

        if not (0 <= image_index < len(self.canvas.images)):
            return False

        self.enhancement_source_index = image_index

        source_pixmap = self.canvas.images[image_index]["pixmap"]

        self.enhancement_original_pixmap = source_pixmap.copy()

        self.enhancement_original_image = self._pixmap_to_rgb(
            source_pixmap
        )

        self.enhancement_current_image = (
            self.enhancement_original_image.copy()
        )

        # Reset slider values
        self.brightness_slider.blockSignals(True)
        self.contrast_slider.blockSignals(True)

        self.brightness_slider.setValue(0)
        self.contrast_slider.setValue(100)

        self.brightness_slider.blockSignals(False)
        self.contrast_slider.blockSignals(False)

        self.enhancement_method = None

        return True

    def _build_enhancement_panel(self):

        dock = QDockWidget("Image Enhancement", self)

        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea
        )

        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )

        panel = QWidget()
        panel.setMinimumSize(300, 0)
        panel.setMaximumWidth(350)

        panel.setStyleSheet("""
            QWidget {
                background-color: #F8FAFC;
                color: #0F172A;
                font-family: 'Segoe UI';
                font-size: 13px;
            }

            QSlider::groove:horizontal {
                height: 7px;
                background: #E2E8F0;
                border-radius: 4px;
            }

            QSlider::handle:horizontal {
                background: #6366F1;
                width: 17px;
                margin: -5px 0;
                border-radius: 8px;
            }

            QPushButton {
                background-color: #E2E8F0;
                color: #334155;
                border: none;
                border-radius: 8px;
                padding: 10px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #CBD5E1;
            }
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)


        # BRIGHTNESS
        brightness_label = QLabel("Brightness")
        self.brightness_slider = QSlider(
            Qt.Orientation.Horizontal
        )
        self.brightness_slider.setRange(-100, 100)
        self.brightness_slider.setValue(0)
        self.brightness_value_label = QLabel("0")
        brightness_row = QHBoxLayout()
        brightness_row.addWidget(self.brightness_slider)
        brightness_row.addWidget(self.brightness_value_label)
        layout.addWidget(brightness_label)
        layout.addLayout(brightness_row)

        # CONTRAST
        contrast_label = QLabel("Contrast")
        self.contrast_slider = QSlider(
            Qt.Orientation.Horizontal
        )
        self.contrast_slider.setRange(0, 300)
        self.contrast_slider.setValue(100)
        self.contrast_value_label = QLabel("1.00")
        contrast_row = QHBoxLayout()
        contrast_row.addWidget(self.contrast_slider)
        contrast_row.addWidget(self.contrast_value_label)
        layout.addWidget(contrast_label)
        layout.addLayout(contrast_row)

        # RESET
        self.enhancement_reset_button = QPushButton("Reset")
        layout.addWidget(
            self.enhancement_reset_button
        )
        layout.addStretch()

        dock.setWidget(panel)

        dock.setFloating(True)
        dock.resize(330, 220)

        panel.adjustSize()
        dock.adjustSize()

        return dock

    def _build_histogram_panel(self):

        dock = QDockWidget("Image Histogram", self)

        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea
        )

        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )

        panel = QWidget()
        panel.setMinimumSize(320, 250)

        panel.setStyleSheet("""
            QWidget {
                background-color: #F8FAFC;
                color: #0F172A;
                font-family: 'Segoe UI';
                font-size: 13px;
            }
        """)

        layout = QVBoxLayout(panel)

        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        # Histogram title
        title = QLabel("Grayscale Histogram")

        title.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #0F172A;
        """)

        layout.addWidget(title)

        # Histogram widget
        self.enhancement_histogram = HistogramWidget()

        layout.addWidget(
            self.enhancement_histogram
        )

        dock.setWidget(panel)

        dock.setFloating(True)
        dock.resize(450, 360)
        dock.setMinimumSize(420, 340)

        return dock

    def show_image_histogram(self, image_index):

        if not (0 <= image_index < len(self.canvas.images)):
            return

        if self.enhancement_source_index != image_index:

            if not self._load_enhancement_source(image_index):
                return

        # Update histogram data
        self.enhancement_histogram.set_images(
            self.enhancement_original_image,
            self.enhancement_current_image
        )

        # Open only the histogram panel
        self.histogram_panel.show()
        self.histogram_panel.raise_()

        self.status_value.setText(
            "● Histogram displayed"
        )


    def update_brightness_contrast(self):

        if self.enhancement_original_image is None:
            return

        brightness = self.brightness_slider.value()

        contrast = self.contrast_slider.value() / 100.0

        self.brightness_value_label.setText(
            str(brightness)
        )

        self.contrast_value_label.setText(
            f"{contrast:.2f}"
        )

        # Always start from original image
        result = adjust_brightness_contrast(
            self.enhancement_original_image,
            brightness=brightness,
            contrast=contrast
        )

        self.enhancement_current_image = result

        self.update_enhancement_display()

    def reset_brightness_contrast(self):

        if self.enhancement_original_image is None:
            return

        self.brightness_slider.blockSignals(True)
        self.contrast_slider.blockSignals(True)

        self.brightness_slider.setValue(0)
        self.contrast_slider.setValue(100)

        self.brightness_slider.blockSignals(False)
        self.contrast_slider.blockSignals(False)

        self.enhancement_current_image = (
            self.enhancement_original_image.copy()
        )

        self.update_enhancement_display()

        self.status_value.setText(
            "●  Original image restored"
        )
    
    def apply_image_enhancement(self, method, image_index):

        if not (0 <= image_index < len(self.canvas.images)):
            return

        # Load image silently if a different image is selected
        if self.enhancement_source_index != image_index:

            if not self._load_enhancement_source(image_index):
                return

        source = self.enhancement_current_image.copy()

        if method == "normalization":

            result = normalize_image(source)
            method_name = "Normalization"

        elif method == "equalization":

            result = equalize_histogram(source)
            method_name = "Histogram Equalization"

        elif method == "clahe":

            result = apply_clahe(source)
            method_name = "CLAHE"

        else:
            return

        self.enhancement_current_image = result

        self.enhancement_method = method

        # Update the existing image directly
        self.update_enhancement_display()

        self.status_value.setText(
            f"● {method_name} applied"
        )

    #fonctionalite4
    def apply_filtering_operation(self, operation, image_index):

        # Récupérer l'image sélectionnée
        pixmap = self.canvas.images[image_index]["pixmap"]

        # Convertir QPixmap en tableau NumPy RGB
        img = self._pixmap_to_rgb(pixmap)

        # Appliquer l'opération sélectionnée
        if operation == "mean":
            result = mean_filter(img)

        elif operation == "median":
            result = median_filter(img)

        elif operation == "gaussian":
            result = gaussian_filter(img)

        elif operation == "gradient":
            result = gradient(img)

        elif operation == "sobel":
            result = sobel(img)

        elif operation == "laplacian_sharpening":
            original, result = laplacian_sharpening(img)

            # Afficher l'image originale (float32 convertie en uint8)
            height, width = original.shape[:2]

            qimage_original = QImage(
                original.data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()

            self.canvas.show_image(QPixmap.fromImage(qimage_original))

            # Afficher le résultat du Laplacian Sharpening
            qimage_result = QImage(
                result.data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()

            self.canvas.show_image(QPixmap.fromImage(qimage_result))

            self.canvas.update()

            self.status_value.setText("● Laplacian Sharpening applied")

            return


        elif operation == "sharpening":
            result = sharpening_filter(img)

        else:
            return

        # Convertir le résultat NumPy en QImage
        height, width = result.shape[:2]

        if result.ndim == 2:
            qimage = QImage(
                result.data,
                width,
                height,
                width,
                QImage.Format.Format_Grayscale8
            ).copy()

        else:
            qimage = QImage(
                result.data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()


        self.canvas.show_image(QPixmap.fromImage(qimage))

        # Actualiser le tableau
        self.canvas.update()

        # Afficher le nom de l'opération
        operation_names = {
            "mean": "Mean Filter",
            "median": "Median Filter",
            "gaussian": "Gaussian Filter",
            "gradient": "Gradient",
            "sobel": "Sobel",
            "laplacian_sharpening": "Laplacian Sharpening",
            "sharpening": "Sharpening Filter"
        }

        self.status_value.setText(
            f"● {operation_names.get(operation, operation)} applied"
        )

    def _build_learn_page(self):

        self.pdf_viewer = PdfViewer()

        return self.pdf_viewer


    # SETTINGS PAGE

    def _build_settings_page(self):

        page = QWidget()

        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(15)

        card = make_card()

        cl = QVBoxLayout(card)
        cl.setContentsMargins(30, 26, 30, 26)
        cl.setSpacing(18)

        # TITLE
        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        cl.addWidget(title)

        # TOW COLS
        columns_layout = QHBoxLayout()
        columns_layout.setSpacing(35)

        left_column = QVBoxLayout()
        right_column = QVBoxLayout()

        left_column.setSpacing(15)
        right_column.setSpacing(15)

        # INPUT STYLE
        input_style = """
            QLineEdit {
                background-color: #F8FAFC;
                border: 1px solid #CBD5E1;
                border-radius: 7px;
                padding: 8px 12px;
                min-width: 200px;
                min-height: 22px;
                color: #0F172A;
                font-size: 13px;
            }

            QLineEdit:focus {
                border: 1px solid #6366F1;
                background-color: white;
            }
        """

        # PARAMETER ROW
        def add_parameter(name, widget):

            row = QHBoxLayout()
            row.setSpacing(12)

            label = QLabel(name)
            label.setStyleSheet("""
                color: #334155;
                font-size: 14px;
                font-weight: 600;
            """)
            label.setFixedWidth(125)

            widget.setStyleSheet(input_style)
            widget.setMaximumWidth(180)

            row.addWidget(label)
            row.addWidget(widget, 1)

            cl.addLayout(row)


        general_title = QLabel("General Settings")
        general_title.setStyleSheet("""
            color: #0F172A;
            font-size: 16px;
            font-weight: 700;
        """)

        left_column.addWidget(general_title)

        # CAMERA PARAMETERS
        self.camera_index_input = QLineEdit()
        self.camera_width_input = QLineEdit()
        self.camera_height_input = QLineEdit()

        add_parameter(left_column, "Camera Index", self.camera_index_input)
        add_parameter(left_column, "Camera Width", self.camera_width_input)
        add_parameter(left_column, "Camera Height", self.camera_height_input)


        # WHITEBOARD PARAMETERS
        self.canvas_width_input = QLineEdit()
        self.canvas_height_input = QLineEdit()

        add_parameter(left_column, "Canvas Width", self.canvas_width_input)
        add_parameter(left_column, "Canvas Height", self.canvas_height_input)
        
        # OTHER PARAMETERS
        self.calibration_file_input = QLineEdit()
        self.window_name_input = QLineEdit()

        add_parameter("Calibration File", self.calibration_file_input)
        add_parameter("Window Name", self.window_name_input)

        left_column.addStretch()

        remote_title = QLabel("Remote Control")
        remote_title.setStyleSheet("""
            color: #0F172A;
            font-size: 16px;
            font-weight: 700;
        """)

        right_column.addWidget(remote_title)

        remote_description = QLabel(
            "Configure the buttons of your remote control."
        )

        remote_description.setWordWrap(True)
        remote_description.setStyleSheet("""
            color: #64748B;
            font-size: 12px;
        """)

        right_column.addWidget(remote_description)


        # NEXT CODE
        self.remote_next_input = QLineEdit()
        self.remote_next_input.setPlaceholderText("Example: 34")

        add_parameter(
            right_column,
            "NEXT Code",
            self.remote_next_input
        )

        # PREVIOUS CODE
        self.remote_previous_input = QLineEdit()
        self.remote_previous_input.setPlaceholderText("Example: 33")

        add_parameter(
            right_column,
            "PREVIOUS Code",
            self.remote_previous_input
        )

        right_column.addStretch()

        columns_layout.addLayout(left_column, 1)
        columns_layout.addLayout(right_column, 1)

        cl.addLayout(columns_layout)


        # ACTION BUTTONS
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(12)

        self.start_calibration_button = QPushButton("Start Calibration")
        self.accuracy_test_button = QPushButton("Accuracy Test")
        self.reload_config_button = QPushButton("Reload")
        self.save_config_button = QPushButton("Update")

        # Dimensions
        for button in (
            self.start_calibration_button,
            self.accuracy_test_button,
            self.reload_config_button,
            self.save_config_button
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(40)

        self.start_calibration_button.setFixedWidth(190)
        self.accuracy_test_button.setFixedWidth(190)
        self.reload_config_button.setFixedWidth(115)
        self.save_config_button.setFixedWidth(125)

        # Styles calibration
        self.start_calibration_button.setStyleSheet("""
            QPushButton {
                background:#6366F1; color:white; border:0;
                border-radius:8px; font-size:13px; font-weight:600;
            }
            QPushButton:hover { background:#4F46E5; }
            QPushButton:disabled { background:#94A3B8; }
        """)

        self.accuracy_test_button.setStyleSheet("""
            QPushButton {
                background:#0F766E; color:white; border:0;
                border-radius:8px; font-size:13px; font-weight:600;
            }
            QPushButton:hover { background:#115E59; }
            QPushButton:disabled { background:#94A3B8; }
        """)

        # Styles Reload
        self.reload_config_button.setStyleSheet("""
            QPushButton {
                background-color:#F1F5F9; color:#334155;
                border:1px solid #CBD5E1; border-radius:8px;
                font-size:13px; font-weight:600;
            }
            QPushButton:hover { background-color:#E2E8F0; }
        """)

        # Styles Update
        self.save_config_button.setStyleSheet("""
            QPushButton {
                background-color:#6366F1; color:white;
                border:none; border-radius:8px;
                font-size:13px; font-weight:600;
            }
            QPushButton:hover { background-color:#4F46E5; }
        """)


        # Add all buttons to the same line
        actions_layout.addWidget(self.start_calibration_button)
        actions_layout.addWidget(self.accuracy_test_button)
        actions_layout.addStretch()
        actions_layout.addWidget(self.reload_config_button)
        actions_layout.addWidget(self.save_config_button)

        cl.addSpacing(12)
        cl.addLayout(actions_layout)

        v.addWidget(card)
        v.addStretch()

        # CONNECTIONS
        self.start_calibration_button.clicked.connect(self.start_four_point_calibration)
        self.accuracy_test_button.clicked.connect(self.start_accuracy_test)
        self.reload_config_button.clicked.connect(
            self.load_settings_config
        )

        self.save_config_button.clicked.connect(
            self.save_settings_config
        )

        self.load_settings_config()

        return page


    def load_settings_config(self):

        try:
            config = read_config()

            # Camera
            self.camera_index_input.setText(str(config["camera_index"]))
            self.camera_width_input.setText(str(config["camera_width"]) )
            self.camera_height_input.setText(str(config["camera_height"]))

            # Canvas
            self.canvas_width_input.setText(str(config["canvas_width"]))
            self.canvas_height_input.setText(str(config["canvas_height"] ))

            # Other parameters
            self.calibration_file_input.setText(str(config["calibration_file"]))
            self.window_name_input.setText(str(config["window_name"]))
            self.status_value.setText(
                "● Configuration loaded"
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Configuration Error",
                f"Unable to load config.json:\n{error}"
            )
    
    def save_settings_config(self):

        updates = {
            "camera_index": int(self.camera_index_input.text()),
            "camera_width": int(self.camera_width_input.text()),
            "camera_height": int(self.camera_height_input.text()),
            "canvas_width": int(self.canvas_width_input.text()),
            "canvas_height": int(self.canvas_height_input.text()),
            "calibration_file": self.calibration_file_input.text(),
            "window_name": self.window_name_input.text()
        }

        try:

            update_config(updates)

            QMessageBox.information(
                self,
                "Settings",
                "Configuration successfully updated!"
            )

            self.status_value.setText(
                "● Configuration saved"
            )

            # Apply updated camera/calibration settings immediately.
            self.release_hand_tracking_camera()
            self.start_hand_tracking()

        except Exception as error:

            QMessageBox.critical(
                self,
                "Save Error",
                f"Unable to save configuration:\n{error}"
            )
    
    # NAVIGATION
    def go(self, key):
        if key != "vision":
            self.vision_open = False
            self.vision_submenu.hide()

        if key != "learn":
            self.learn_submenu.hide()

        for nav_key, button in self.nav.items():
            button.setChecked(nav_key == key)

        if key == "vision":

            self.workspace_stack.setCurrentWidget(
                self.whiteboard_page
            )

            self.active_tool_target = "whiteboard"

        elif key == "learn":

            self.workspace_stack.setCurrentWidget(
                self.learn_page
            )

            self.active_tool_target = "learn"

            self.learn_submenu.show()

        elif key == "settings":

            self.workspace_stack.setCurrentWidget(
                self.settings_page
            )

        self.move_button.setVisible(
            self.active_tool_target == "whiteboard"
        )

    # PDF FULLSCREEN
    def toggle_pdf_fullscreen(self):

        if not self._pdf_fullscreen:

            # Save the current window state
            self._fullscreen_was_maximized = self.isMaximized()

            self._fullscreen_sidebar_visible = (
                self.sidebar.isVisible()
            )

            self._fullscreen_toolbar_visible = (
                self.shared_toolbar.isVisible()
            )

            self._fullscreen_margins = (
                self.workspace_layout.contentsMargins()
            )

            # Hide application navigation and toolbar
            self.sidebar.hide()
            self.shared_toolbar.hide()

            # Remove workspace margins
            self.workspace_layout.setContentsMargins(
                0, 0, 0, 0
            )

            # Activate fullscreen
            self._pdf_fullscreen = True

            self.pdf_viewer.set_fullscreen_mode(True)

            self.showFullScreen()

        else:

            # Exit fullscreen
            self._pdf_fullscreen = False

            self.showNormal()

            # Restore previous window state
            if self._fullscreen_was_maximized:
                self.showMaximized()

            # Restore interface
            self.sidebar.setVisible(
                self._fullscreen_sidebar_visible
            )

            self.shared_toolbar.setVisible(
                self._fullscreen_toolbar_visible
            )

            self.workspace_layout.setContentsMargins(
                self._fullscreen_margins
            )

            self.pdf_viewer.set_fullscreen_mode(False)


    
    # libérer les ressources lorsque l'application se ferme
    def closeEvent(self, event):
        self.remote_controller.stop()
        self.hand_timer.stop()
        if hasattr(self, "calibration_process_timer"):
            self.calibration_process_timer.stop()

        if self.calibration_process is not None and self.calibration_process.poll() is None:
            self.calibration_process.terminate()
            try:
                self.calibration_process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.calibration_process.kill()

        if self.camera is not None:
            self.camera.release()

        if self.hand_detector is not None:
            self.hand_detector.close()

        event.accept()     
    
    # PDF ACTIONS
    def open_pdf_dialog(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open course PDF",
            "",
            "PDF files (*.pdf)"
        )

        if not path:
            return

        self.pdf_viewer.open_pdf(path)

        if self.pdf_viewer.document is None:
            return

        self.status_value.setText(
            "● PDF opened"
        )


    def save_pdf(self):
        self.pdf_viewer.save_pdf()

    def pdf_zoom_in(self):
        self.pdf_viewer.zoom_in()

    def pdf_zoom_out(self):
        self.pdf_viewer.zoom_out()




if __name__ == "__main__":
    app = QApplication(sys.argv)
    apply_theme(app)

    window = MainWindow()
    window.showMaximized()


    def print_surface_dimensions():

     print("\n--- INTERACTIVE SURFACE ---")
     print("Root widget:",window.root_widget.width(),"x",window.root_widget.height())
     print("BoardCanvas:",window.canvas.width(), "x",window.canvas.height())


    QTimer.singleShot(1000, print_surface_dimensions)

    # Laisser Qt calculer les dimensions réelles des widgets
    app.processEvents()

    print("Résolution de l'écran :", window.screen().size().width(),
        "x", window.screen().size().height())

    print("Dimensions réelles du tableau blanc :",
        window.canvas.width(), "x", window.canvas.height())
    sys.exit(app.exec())