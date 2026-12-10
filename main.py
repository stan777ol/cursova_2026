import sys
import os
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QFrame, QComboBox, QSplashScreen,
                             QMenu, QGridLayout, QPushButton, QMessageBox)
from PyQt6.QtGui import QColor, QFont, QPixmap, QIcon, QPainter, QPen, QLinearGradient, QGradient, QBrush, QAction, \
    QPainterPath
from PyQt6.QtCore import Qt, QTimer, QSize
import pyqtgraph as pg
from PyQt6.QtWidgets import QWidgetAction

from app.db.database import init_db, init_macro_db
from app.core.math_core import CurrencyMathProcessor
from app.api.currency_api import smart_sync
from app.utils.strings import TRANSLATIONS
from app.utils.logger import logger


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class CurrencyApp(QMainWindow):
    def __init__(self):
        super().__init__()
        logger.info("Запуск фінального інтерфейсу (Auto-Sync, No Button)")

        self.setWindowTitle("Currency Forecast Pro")
        self.setWindowIcon(QIcon(resource_path("assets/app_icon.ico")))
        self.setMinimumSize(1000, 700)
        self.resize(1280, 800)
        self.setStyleSheet("background-color: #050505; color: #FFFFFF;")

        self.current_exact = []
        self.current_trend = []
        self.current_dates = []
        self.current_lstm_preds = []
        self.current_lstm_dates = []

        self.colors_palette = {
            "Emerald": "#00FF87", "Sky": "#00CCFF", "Violet": "#BF5AF2", "Gold": "#FFD700",
            "Ruby": "#FF2D55", "Orange": "#FF9F0A", "Mint": "#66FFCC", "Royal": "#5E5CE6",
            "Pink": "#FF375F", "Indigo": "#5856D6", "Cyan": "#54E1FF", "Lime": "#ADFF2F",
            "Crimson": "#DC143C", "Amber": "#FFBF00", "Lavender": "#E6E6FA", "White": "#FFFFFF"
        }

        self.current_color_hex = "#00FF87"
        self.current_period_days = 30
        self.current_type_idx = 0
        self.current_grad_idx = 2
        self.current_currency = "USD"

        self.math_processor = CurrencyMathProcessor()

        # Двофазна анімація
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.animate_step)
        self.anim_idx = 0
        self.anim_phase = 1
        self.grad_anim_progress = 0.0

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QHBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.setup_sidebar()

        self.right_content = QWidget()
        self.right_layout = QVBoxLayout(self.right_content)
        self.right_layout.setContentsMargins(30, 30, 30, 30)
        self.right_layout.setSpacing(20)

        self.setup_top_cards()
        self.setup_graph_header()
        self.setup_chart_area()

        self.main_layout.addWidget(self.right_content, stretch=5)

        self.retranslate_ui(self.lang_combo.currentText())
        self.update_time_buttons_style()
        self.update_currency_buttons_style()

    # --- Іконки ---
    def create_icon_type(self):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#8E8E93"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(3, 4, 3, 20)
        painter.drawLine(3, 20, 21, 20)
        painter.drawLine(5, 16, 9, 9)
        painter.drawLine(9, 9, 13, 14)
        painter.drawLine(13, 14, 19, 6)
        painter.end()
        return QIcon(pixmap)

    def create_icon_grad(self):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#8E8E93"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(3, 14, 9, 8)
        painter.drawLine(9, 8, 14, 13)
        painter.drawLine(14, 13, 20, 5)
        path = QPainterPath()
        path.moveTo(3, 20)
        path.lineTo(3, 14)
        path.lineTo(9, 8)
        path.lineTo(14, 13)
        path.lineTo(20, 5)
        path.lineTo(20, 20)
        painter.fillPath(path, QColor(142, 142, 147, 100))
        painter.end()
        return QIcon(pixmap)

    def create_icon_color(self):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#8E8E93"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(4, 8, 20, 8)
        painter.drawLine(4, 16, 20, 16)
        painter.setBrush(QColor("#8E8E93"))
        painter.drawEllipse(13, 5, 6, 6)
        painter.drawEllipse(5, 13, 6, 6)
        painter.end()
        return QIcon(pixmap)

    def create_zigzag_icon(self, color_hex):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color_hex), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(3, 17, 9, 7)
        painter.drawLine(9, 7, 14, 13)
        painter.drawLine(14, 13, 20, 5)
        painter.end()
        return QIcon(pixmap)

    def create_wave_icon(self, color_hex):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color_hex), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        path = QPainterPath()
        path.moveTo(3, 14)
        path.cubicTo(8, 2, 16, 22, 21, 10)
        painter.drawPath(path)
        painter.end()
        return QIcon(pixmap)

    def setup_sidebar(self):
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(220)
        self.sidebar.setMaximumWidth(300)
        self.sidebar.setStyleSheet(
            "#sidebar { background-color: #0D0D0F; border-right: 1px solid #1A1A1D; } QLabel { border: none; background: transparent; }")
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(20, 40, 20, 40)
        layout.setSpacing(15)

        self.app_title = QLabel("CURRENCY\nFORECAST PRO")
        self.app_title.setStyleSheet("font-size: 22px; font-weight: 800; letter-spacing: 1px; color: #FFF;")
        layout.addWidget(self.app_title)

        layout.addSpacing(30)
        self.lbl_curr = self.create_side_label("ВАЛЮТА")
        layout.addWidget(self.lbl_curr)

        self.curr_buttons = []
        currencies = [
            ("USD", "assets/flags/us.png"),
            ("EUR", "assets/flags/eu.png"),
            ("GBP", "assets/flags/gb.png"),
            ("PLN", "assets/flags/pl.png"),
            ("CZK", "assets/flags/cz.png"),
        ]

        for code, icon_file in currencies:
            btn = QPushButton(f"  {code} / UAH")
            btn.setIcon(QIcon(resource_path(icon_file)))
            btn.setIconSize(QSize(20, 20))
            btn.setProperty("curr", code)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, c=code: self.set_currency(c))
            self.curr_buttons.append(btn)
            layout.addWidget(btn)

        self.update_currency_buttons_style()
        layout.addStretch()

        self.lbl_lang = self.create_side_label("МОВА")
        layout.addWidget(self.lbl_lang)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem(QIcon(resource_path("assets/flags/en.png")), "English")
        self.lang_combo.addItem(QIcon(resource_path("assets/flags/ua.png")), "Українська")
        self.lang_combo.setCurrentIndex(1)
        self.lang_combo.setStyleSheet(self.get_combo_style())
        self.lang_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_combo.currentTextChanged.connect(self.retranslate_ui)
        layout.addWidget(self.lang_combo)

        # Кнопку оновлення видалено, оновлення тепер повністю автоматичне!

        self.main_layout.addWidget(self.sidebar, stretch=1)

    def create_side_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #444; font-size: 11px; font-weight: bold; letter-spacing: 2px;")
        return lbl

    def setup_top_cards(self):
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(15)
        self.card_curr, self.curr_title, self.curr_val = self.create_metric_card("ПОТОЧНИЙ КУРС",
                                                                                 self.current_color_hex)
        self.card_avg, self.avg_title, self.avg_val = self.create_metric_card("СЕРЕДНЄ ЗНАЧЕННЯ", "#FFF")
        self.card_max, self.max_title, self.max_val = self.create_metric_card("МАКСИМАЛЬНЕ ЗНАЧЕННЯ", "#FFF")
        cards_layout.addWidget(self.card_curr)
        cards_layout.addWidget(self.card_avg)
        cards_layout.addWidget(self.card_max)
        self.right_layout.addLayout(cards_layout)

    def create_metric_card(self, title_text, color):
        card = QFrame()
        card.setStyleSheet("background-color: #0D0D0F; border-radius: 10px; border: 1px solid #1A1A1D;")
        layout = QVBoxLayout(card)
        title = QLabel(title_text)
        title.setStyleSheet("color: #666; font-size: 12px; font-weight: 600; text-transform: uppercase; border: none;")
        val = QLabel("-")
        val.setStyleSheet(f"color: {color}; font-size: 28px; font-weight: 700; border: none;")
        layout.addWidget(title)
        layout.addWidget(val)
        return card, title, val

    def setup_graph_header(self):
        header = QHBoxLayout()
        header.setSpacing(15)

        btn_icon_style = """
            QPushButton { background-color: transparent; border: none; border-radius: 6px; padding: 5px; }
            QPushButton:hover { background-color: #1A1A1D; } QPushButton::menu-indicator { width: 0px; }
        """
        menu_style = "QMenu { background-color: #151518; color: #FFF; border: 1px solid #333; padding: 5px; } QMenu::item:selected { background-color: #333; border-radius: 4px; }"

        self.type_btn = QPushButton()
        self.type_btn.setIcon(self.create_icon_type())
        self.type_btn.setIconSize(QSize(24, 24))
        self.type_btn.setStyleSheet(btn_icon_style)
        self.type_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.type_menu = QMenu(self)
        self.type_menu.setStyleSheet(menu_style)
        self.action_dyn = QAction(self.create_zigzag_icon("#FFF"), "Dynamics", self)
        self.action_mac = QAction(self.create_wave_icon("#FFF"), "Macrotrend", self)
        self.action_dyn.triggered.connect(lambda: self.set_graph_type(0))
        self.action_mac.triggered.connect(lambda: self.set_graph_type(1))
        self.type_menu.addActions([self.action_dyn, self.action_mac])
        self.type_btn.setMenu(self.type_menu)
        header.addWidget(self.type_btn)

        self.grad_btn = QPushButton()
        self.grad_btn.setIcon(self.create_icon_grad())
        self.grad_btn.setIconSize(QSize(24, 24))
        self.grad_btn.setStyleSheet(btn_icon_style)
        self.grad_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.grad_menu = QMenu(self)
        self.grad_menu.setStyleSheet(menu_style)
        self.grad_actions = []
        for i, text in enumerate(["No Gradient", "Low Gradient", "Medium Gradient", "High Gradient"]):
            act = QAction(text, self)
            act.triggered.connect(lambda checked, idx=i: self.set_gradient(idx))
            self.grad_menu.addAction(act)
            self.grad_actions.append(act)
        self.grad_btn.setMenu(self.grad_menu)
        header.addWidget(self.grad_btn)

        self.color_btn = QPushButton()
        self.color_btn.setIcon(self.create_icon_color())
        self.color_btn.setIconSize(QSize(24, 24))
        self.color_btn.setStyleSheet(btn_icon_style)
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.settings_menu = QMenu(self)
        self.settings_menu.setStyleSheet(
            "QMenu { background-color: #151518; border: 1px solid #333; border-radius: 8px; padding: 10px; }")

        palette_widget = QWidget()
        palette_layout = QVBoxLayout(palette_widget)
        palette_layout.setContentsMargins(5, 5, 5, 5)

        grid = QGridLayout()
        grid.setSpacing(8)
        row, col = 0, 0
        for name, hex_code in self.colors_palette.items():
            btn = QPushButton()
            btn.setFixedSize(28, 28)
            btn.setStyleSheet(f"background-color: {hex_code}; border-radius: 14px; border: 2px solid #222;")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, h=hex_code: self.set_color(h))
            grid.addWidget(btn, row, col)
            col += 1
            if col > 3:
                col = 0
                row += 1

        palette_layout.addLayout(grid)
        action = QWidgetAction(self.settings_menu)
        action.setDefaultWidget(palette_widget)
        self.settings_menu.addAction(action)
        self.color_btn.setMenu(self.settings_menu)
        header.addWidget(self.color_btn)
        header.addStretch()

        time_layout = QHBoxLayout()
        time_layout.setSpacing(5)
        self.time_buttons = []

        time_intervals = [("1W", 7), ("1M", 30), ("3M", 90), ("1Y", 365)]
        for text, days in time_intervals:
            btn = QPushButton(text)
            btn.setProperty("days", days)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, d=days: self.set_period(d))
            self.time_buttons.append(btn)
            time_layout.addWidget(btn)

        header.addLayout(time_layout)
        self.right_layout.addLayout(header)

    def setup_chart_area(self):
        self.chart_frame = QFrame()
        self.chart_frame.setStyleSheet("background-color: #0D0D0F; border-radius: 5px; border: 1px solid #1A1A1D;")
        layout = QVBoxLayout(self.chart_frame)
        layout.setContentsMargins(0, 0, 0, 0)

        self.graph_widget = pg.PlotWidget(background=None)
        self.graph_widget.showGrid(x=False, y=True, alpha=0.15)
        self.graph_widget.setMenuEnabled(False)
        self.graph_widget.getPlotItem().hideButtons()
        self.graph_widget.showAxis('right')
        self.graph_widget.hideAxis('left')

        axis_pen = pg.mkPen(color=(50, 50, 55))
        for ax in ['right', 'bottom']:
            self.graph_widget.getAxis(ax).setPen(axis_pen)
            self.graph_widget.getAxis(ax).setTextPen('#555')

        self.v_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('#555', style=Qt.PenStyle.DashLine))
        self.h_line = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen('#555', style=Qt.PenStyle.DashLine))
        self.graph_widget.addItem(self.v_line, ignoreBounds=True)
        self.graph_widget.addItem(self.h_line, ignoreBounds=True)

        self.today_line = pg.InfiniteLine(angle=90, movable=False,
                                          pen=pg.mkPen('#FFD700', width=1, style=Qt.PenStyle.DashLine))
        self.graph_widget.addItem(self.today_line, ignoreBounds=True)

        self.price_box = pg.TextItem(fill=pg.mkBrush('#1A1A1D'), border=pg.mkPen('#333'))
        self.date_box = pg.TextItem(fill=pg.mkBrush('#1A1A1D'), border=pg.mkPen('#333'))
        self.price_box.setZValue(100)
        self.date_box.setZValue(100)
        self.graph_widget.addItem(self.price_box)
        self.graph_widget.addItem(self.date_box)

        self.proxy = pg.SignalProxy(self.graph_widget.scene().sigMouseMoved, rateLimit=60, slot=self.mouse_moved)
        layout.addWidget(self.graph_widget)
        self.right_layout.addWidget(self.chart_frame, stretch=1)

    def get_combo_style(self):
        return """
            QComboBox { background: #151518; border: 1px solid #222; border-radius: 6px; color: #EEE; padding: 12px 15px; font-weight: 600; font-size: 13px; }
            QComboBox::drop-down { border: none; } QComboBox:hover { border-color: #444; }
            QComboBox QAbstractItemView { background-color: #1A1A1D; color: #FFF; selection-background-color: #333; border: 1px solid #333; }
        """

    def update_time_buttons_style(self):
        active_style = "QPushButton { background-color: #2A2A2D; color: #FFF; border: none; border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 13px; }"
        inactive_style = "QPushButton { background-color: transparent; color: #8E8E93; border: none; border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 13px; } QPushButton:hover { color: #FFF; }"
        for btn in self.time_buttons:
            btn.setStyleSheet(active_style if btn.property("days") == self.current_period_days else inactive_style)

    def update_currency_buttons_style(self):
        active_style = "QPushButton { background-color: #1A1A1D; color: #FFF; border: 1px solid #333; border-radius: 8px; padding: 10px 15px; font-weight: 600; font-size: 13px; text-align: left; }"
        inactive_style = "QPushButton { background-color: transparent; color: #8E8E93; border: 1px solid transparent; border-radius: 8px; padding: 10px 15px; font-weight: 600; font-size: 13px; text-align: left; } QPushButton:hover { background-color: #121214; border: 1px solid #222; color: #FFF; }"
        for btn in self.curr_buttons:
            btn.setStyleSheet(active_style if btn.property("curr") == self.current_currency else inactive_style)

    def set_currency(self, curr_code):
        self.current_currency = curr_code
        self.update_currency_buttons_style()
        self.on_currency_changed()

    def set_period(self, days):
        self.current_period_days = days
        self.update_time_buttons_style()
        self.on_currency_changed()

    def set_graph_type(self, idx):
        self.current_type_idx = idx
        self.redraw_graph()

    def set_color(self, hex_code):
        self.current_color_hex = hex_code
        self.settings_menu.hide()

        # Оновлюємо колір поточного курсу відповідно до вибраного кольору (якщо тренд додатній)
        if self.current_exact:
            last_p = self.current_exact[-1]
            diff = last_p - self.current_exact[0]
            curr_color = self.current_color_hex if diff >= 0 else "#FF3B30"
            self.curr_val.setStyleSheet(f"color: {curr_color}; font-size: 28px; font-weight: 700; border: none;")

        self.redraw_graph()

    def set_gradient(self, idx):
        self.current_grad_idx = idx
        self.redraw_graph()

    # ----- ЛОГІКА ДВОФАЗНОЇ АНІМАЦІЇ -----
    def animate_graph(self):
        self.anim_idx = 0
        self.anim_phase = 1
        self.grad_anim_progress = 0.0
        self.animation_timer.start(30)

    def animate_step(self):
        if self.anim_phase == 1:
            step = max(1, len(self.current_exact) // 40)
            self.anim_idx += step
            if self.anim_idx >= len(self.current_exact):
                self.anim_idx = len(self.current_exact)
                self.anim_phase = 2
        elif self.anim_phase == 2:
            self.grad_anim_progress += 0.02
            if self.grad_anim_progress >= 1.0:
                self.grad_anim_progress = 1.0
                self.animation_timer.stop()

        self.redraw_graph(is_animated=True)

    # -------------------------------------

    def on_currency_changed(self):
        curr = self.current_currency
        req_days = self.current_period_days

        # Показуємо статус оновлення (замість кнопки)
        self.curr_val.setText("Оновлення...")
        self.curr_val.setStyleSheet("color: #8E8E93; font-size: 20px; font-weight: 700; border: none;")
        QApplication.processEvents()  # Змушуємо вікно відмалювати напис

        # 1. АВТОМАТИЧНЕ ОНОВЛЕННЯ ДАНИХ ПРИ ЗАПУСКУ/ЗМІНІ
        try:
            smart_sync(curr)
        except Exception as e:
            logger.error(f"Збій автооновлення бази для {curr}: {e}")

        # 2. РОЗРАХУНКИ
        try:
            fetch_days = max(req_days, 30)
            result = self.math_processor.process(currency_code=curr, days=fetch_days)
        except Exception as e:
            result = {"error": str(e)}

        if "error" in result:
            logger.error(f"Не вдалося виконати розрахунки: {result['error']}")
            QMessageBox.warning(self, "Помилка", f"Не вдалося завантажити або обробити дані для {curr}.")
            self.curr_val.setText("Н/Д")
            return

        raw_exact = result.get("exact_line", [])
        raw_trend = result.get("trend_line", [])
        raw_dates = result.get("dates", [])

        self.current_exact = raw_exact[-req_days:] if raw_exact else []
        self.current_trend = raw_trend[-req_days:] if raw_trend else []
        self.current_dates = raw_dates[-req_days:] if raw_dates else []

        self.current_lstm_preds = result.get("lstm_predictions", [])
        self.current_lstm_dates = result.get("lstm_future_dates", [])

        if self.current_exact:
            last_p = self.current_exact[-1]
            avg_p = sum(self.current_exact) / len(self.current_exact)
            max_p = max(self.current_exact)

            diff = last_p - self.current_exact[0]
            curr_color = self.current_color_hex if diff >= 0 else "#FF3B30"
            self.curr_val.setStyleSheet(f"color: {curr_color}; font-size: 28px; font-weight: 700; border: none;")

            self.curr_val.setText(f"₴{last_p:.2f}")
            self.avg_val.setText(f"₴{avg_p:.2f}")
            self.max_val.setText(f"₴{max_p:.2f}")
            self.animate_graph()

    def redraw_graph(self, is_animated=False):
        self.graph_widget.clearPlots()
        if not self.current_exact: return

        limit = self.anim_idx if is_animated else len(self.current_exact)
        is_dynamic = self.current_type_idx == 0
        data = (self.current_exact if is_dynamic else self.current_trend)[:limit]

        all_y_vals = (self.current_exact if is_dynamic else self.current_trend) + self.current_lstm_preds
        y_min, y_max = min(all_y_vals), max(all_y_vals)
        y_padding = (y_max - y_min) * 0.15
        if y_padding == 0: y_padding = 0.5

        pen_hist = pg.mkPen(color=self.current_color_hex, width=2.5)
        x_hist = list(range(len(data)))

        brush_hist = None

        if self.current_grad_idx > 0 and len(data) > 1:
            if not is_animated or self.anim_phase == 2:
                target_opacity = [0, 40, 80, 150][self.current_grad_idx]

                if is_animated and self.anim_phase == 2:
                    current_opacity = int(target_opacity * self.grad_anim_progress)
                    start_y = y_min + (y_max - y_min) * self.grad_anim_progress
                else:
                    current_opacity = target_opacity
                    start_y = y_max

                c = QColor(self.current_color_hex)
                grad = QLinearGradient()
                grad.setCoordinateMode(QGradient.CoordinateMode.LogicalMode)
                grad.setStart(0, start_y)
                grad.setFinalStop(0, y_min)
                grad.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), current_opacity))
                grad.setColorAt(1.0, QColor(0, 0, 0, 0))
                brush_hist = QBrush(grad)

        if brush_hist:
            self.graph_widget.plot(x_hist, data, pen=pen_hist, fillLevel=y_min - y_padding, fillBrush=brush_hist)
        else:
            self.graph_widget.plot(x_hist, data, pen=pen_hist)

        # ПРОГНОЗ
        show_forecast = not is_animated or (self.anim_phase == 2 and self.grad_anim_progress >= 1.0)

        if show_forecast and self.current_lstm_preds:
            x_fut = list(
                range(len(self.current_exact) - 1, len(self.current_exact) - 1 + len(self.current_lstm_preds) + 1))
            y_fut = [self.current_exact[-1]] + self.current_lstm_preds

            pen_fut = pg.mkPen(color="#FFD700", width=2.5, style=Qt.PenStyle.DashLine)

            brush_fut = None
            if self.current_grad_idx > 0:
                opacity_fut = [0, 30, 60, 100][self.current_grad_idx]
                grad_fut = QLinearGradient()
                grad_fut.setCoordinateMode(QGradient.CoordinateMode.LogicalMode)
                grad_fut.setStart(0, y_max)
                grad_fut.setFinalStop(0, y_min)
                grad_fut.setColorAt(0.0, QColor(255, 215, 0, opacity_fut))
                grad_fut.setColorAt(1.0, QColor(0, 0, 0, 0))
                brush_fut = QBrush(grad_fut)

            if brush_fut:
                self.graph_widget.plot(x_fut, y_fut, pen=pen_fut, fillLevel=y_min - y_padding, fillBrush=brush_fut)
            else:
                self.graph_widget.plot(x_fut, y_fut, pen=pen_fut)

            self.today_line.setPos(len(self.current_exact) - 1)
            self.today_line.show()
        else:
            self.today_line.hide()

        total_len = len(self.current_exact) + len(self.current_lstm_preds)

        if self.current_period_days == 365:
            self.graph_widget.setMouseEnabled(x=True, y=False)
            self.graph_widget.setLimits(xMin=0, xMax=total_len - 1, yMin=y_min - y_padding, yMax=y_max + y_padding)
        else:
            self.graph_widget.setMouseEnabled(x=False, y=False)
            self.graph_widget.setLimits(xMin=None, xMax=None, yMin=None, yMax=None)

        self.graph_widget.setYRange(y_min - y_padding, y_max + y_padding, padding=0)
        self.graph_widget.setXRange(0, total_len - 1, padding=0)

    def mouse_moved(self, evt):
        pos = evt[0]
        if self.graph_widget.sceneBoundingRect().contains(pos) and self.current_exact:
            mouse_point = self.graph_widget.plotItem.vb.mapSceneToView(pos)
            idx = int(round(mouse_point.x()))

            history_data = (self.current_exact if self.current_type_idx == 0 else self.current_trend)
            history_len = len(history_data)

            all_values = history_data + self.current_lstm_preds
            all_dates = self.current_dates + self.current_lstm_dates

            if 0 <= idx < len(all_values):
                val = all_values[idx]
                date = all_dates[idx] if idx < len(all_dates) else ""

                is_forecast = idx >= history_len
                start_val = history_data[0]
                diff = ((val - start_val) / start_val) * 100

                type_label = "<br><span style='color: #FFD700; font-size: 10px; font-weight: bold;'>ПРОГНОЗ LSTM</span>" if is_forecast else ""

                # Статичні кольори для тексту в курсорі
                color = "#00FF87" if diff >= 0 else "#FF3B30"
                sign = "+" if diff >= 0 else ""

                self.price_box.setHtml(
                    f"<div style='text-align: right;'>"
                    f"<span style='color: #FFF; font-size: 13px; font-weight: bold;'>{val:.4f}</span>{type_label}<br>"
                    f"<span style='color: {color}; font-size: 11px;'>{sign}{diff:.2f}%</span>"
                    f"</div>"
                )

                self.date_box.setHtml(
                    f"<div style='text-align: center; color: #FFF; font-size: 12px; font-weight: bold;'>{date}</div>")

                view_rect = self.graph_widget.viewRect()
                self.v_line.setPos(idx)
                self.h_line.setPos(val)
                self.price_box.setPos(view_rect.right(), val)
                self.price_box.setAnchor((1, 0.5))
                self.date_box.setPos(idx, view_rect.bottom())
                self.date_box.setAnchor((0.5, 1))

                self.v_line.show()
                self.h_line.show()
                self.price_box.show()
                self.date_box.show()
        else:
            self.v_line.hide()
            self.h_line.hide()
            self.price_box.hide()
            self.date_box.hide()

    def retranslate_ui(self, lang):
        t = TRANSLATIONS.get(lang, TRANSLATIONS["English"])
        self.app_title.setText(t["app_title"])
        self.lbl_curr.setText(t["currency_label"])
        self.lbl_lang.setText(t["lang_label"])
        self.curr_title.setText(t["curr_rate"])
        self.avg_title.setText(t["avg_label"])
        self.max_title.setText(t["max_label"])
        self.action_dyn.setText(t["dyn"])
        self.action_mac.setText(t["mac"])
        for i, text_key in enumerate(["no_grad", "low_grad", "mid_grad", "high_grad"]):
            self.grad_actions[i].setText(t[text_key])


if __name__ == "__main__":
    init_db()
    init_macro_db()

    try:
        app = QApplication(sys.argv)
        app.setFont(QFont("Segoe UI", 10))

        try:
            pixmap = QPixmap(resource_path("assets/logo.jpg"))
            pixmap = pixmap.scaled(500, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            splash = QSplashScreen(pixmap, Qt.WindowType.WindowStaysOnTopHint)
            splash.show()
            app.processEvents()
        except Exception:
            splash = None

        win = CurrencyApp()


        def show_main_window():
            if splash: splash.finish(win)
            win.show()
            win.on_currency_changed()


        QTimer.singleShot(1000, show_main_window)
        sys.exit(app.exec())
    except Exception as e:
        logger.critical(f"Критичний збій додатка: {e}", exc_info=True)