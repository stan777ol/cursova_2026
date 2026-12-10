import os
import sys
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QGradient,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplashScreen,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)
import pyqtgraph as pg

from app.api.currency_api import smart_sync
from app.core.math_core import CurrencyMathProcessor
from app.db.database import init_db, init_macro_db
from app.utils.logger import logger
from app.utils.strings import TRANSLATIONS


def resource_path(relative_path: str) -> str:
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class DateAxisItem(pg.AxisItem):
    """Кастомна вісь X для відображення реальних дат (ДД.ММ) замість індексів."""

    def __init__(self, dates_provider, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.dates_provider = dates_provider

    def tickStrings(self, values, scale, spacing):
        dates = self.dates_provider()
        labels = []
        for val in values:
            idx = int(round(val))
            if 0 <= idx < len(dates):
                parts = dates[idx].split("-")
                if len(parts) == 3:
                    labels.append(f"{parts[2]}.{parts[1]}")
                else:
                    labels.append(dates[idx])
            else:
                labels.append("")
        return labels


class CurrencyApp(QMainWindow):
    def __init__(self):
        super().__init__()
        logger.info("Запуск оновленого інтерфейсу Currency Forecast Pro")

        self.setWindowTitle("Currency Forecast Pro")
        self.setWindowIcon(QIcon(resource_path("assets/app_icon.ico")))
        self.setMinimumSize(1080, 720)
        self.resize(1320, 820)
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #070709;
                color: #F5F5F7;
                font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
            }
        """)

        self.current_exact = []
        self.current_trend = []
        self.current_dates = []
        self.current_lstm_preds = []
        self.current_lstm_dates = []
        self.synced_currencies = set()

        self.colors_palette = {
            "Emerald": "#00FF87", "Sky": "#00CCFF", "Violet": "#BF5AF2", "Gold": "#FFD700",
            "Ruby": "#FF2D55", "Orange": "#FF9F0A", "Mint": "#66FFCC", "Royal": "#5E5CE6",
            "Pink": "#FF375F", "Indigo": "#5856D6", "Cyan": "#54E1FF", "Lime": "#ADFF2F",
            "Crimson": "#DC143C", "Amber": "#FFBF00", "Lavender": "#E6E6FA", "White": "#FFFFFF",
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
        self.right_layout.setContentsMargins(28, 24, 28, 24)
        self.right_layout.setSpacing(18)

        self.setup_top_cards()
        self.setup_graph_header()
        self.setup_chart_area()

        self.main_layout.addWidget(self.right_content, stretch=5)

        self.retranslate_ui(self.lang_combo.currentText())
        self.update_time_buttons_style()
        self.update_currency_buttons_style()

    # --- Іконки ---
    def create_icon_type(self):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#A1A1AA"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(2, 3, 2, 17)
        painter.drawLine(2, 17, 18, 17)
        painter.drawLine(4, 14, 8, 8)
        painter.drawLine(8, 8, 12, 12)
        painter.drawLine(12, 12, 17, 5)
        painter.end()
        return QIcon(pixmap)

    def create_icon_grad(self):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#A1A1AA"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(2, 12, 7, 7)
        painter.drawLine(7, 7, 12, 11)
        painter.drawLine(12, 11, 17, 4)
        path = QPainterPath()
        path.moveTo(2, 17)
        path.lineTo(2, 12)
        path.lineTo(7, 7)
        path.lineTo(12, 11)
        path.lineTo(17, 4)
        path.lineTo(17, 17)
        painter.fillPath(path, QColor(161, 161, 170, 90))
        painter.end()
        return QIcon(pixmap)

    def create_icon_color(self):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self.current_color_hex))
        painter.drawEllipse(3, 3, 14, 14)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(3, 3, 14, 14)
        painter.end()
        return QIcon(pixmap)

    def create_zigzag_icon(self, color_hex):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color_hex), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(2, 15, 7, 6)
        painter.drawLine(7, 6, 12, 11)
        painter.drawLine(12, 11, 17, 4)
        painter.end()
        return QIcon(pixmap)

    def create_wave_icon(self, color_hex):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color_hex), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        path = QPainterPath()
        path.moveTo(2, 12)
        path.cubicTo(7, 2, 13, 18, 18, 8)
        painter.drawPath(path)
        painter.end()
        return QIcon(pixmap)

    def setup_sidebar(self):
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(235)
        self.sidebar.setMaximumWidth(280)
        self.sidebar.setStyleSheet("""
            #sidebar {
                background-color: #0C0C0F;
                border-right: 1px solid #1C1C22;
            }
            QLabel {
                border: none;
                background: transparent;
            }
        """)
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(20, 32, 20, 24)
        layout.setSpacing(12)

        self.app_title = QLabel("CURRENCY\nFORECAST PRO")
        self.app_title.setStyleSheet("font-size: 21px; font-weight: 800; letter-spacing: 1.2px; color: #FFFFFF;")
        layout.addWidget(self.app_title)

        self.app_subtitle = QLabel("Kalman + Multivariate LSTM")
        self.app_subtitle.setStyleSheet("font-size: 11px; font-weight: 500; color: #6E6E77; margin-top: -4px;")
        layout.addWidget(self.app_subtitle)

        layout.addSpacing(22)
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

        layout.addSpacing(8)
        self.status_badge = QLabel("● NBU API & LSTM Ready")
        self.status_badge.setStyleSheet("""
            background-color: #121417;
            color: #71717A;
            border: 1px solid #1E2025;
            border-radius: 6px;
            padding: 7px 10px;
            font-size: 11px;
            font-weight: 600;
        """)
        layout.addWidget(self.status_badge)

        self.main_layout.addWidget(self.sidebar, stretch=1)

    def create_side_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #52525B; font-size: 11px; font-weight: 700; letter-spacing: 1.8px;")
        return lbl

    def setup_top_cards(self):
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(14)

        self.card_curr, self.curr_title, self.curr_val, self.curr_badge = self.create_metric_card(
            "ПОТОЧНИЙ КУРС", "#FFFFFF", with_badge=True
        )
        self.card_avg, self.avg_title, self.avg_val, _ = self.create_metric_card("СЕРЕДНЄ ЗНАЧЕННЯ", "#FFFFFF")
        self.card_max, self.max_title, self.max_val, _ = self.create_metric_card("МАКСИМАЛЬНЕ ЗНАЧЕННЯ", "#FFFFFF")
        self.card_lstm, self.lstm_title, self.lstm_val, self.lstm_badge = self.create_metric_card(
            "ПРОГНОЗ LSTM (7Д)", "#FFD700", with_badge=True, accent_border=True
        )

        cards_layout.addWidget(self.card_curr)
        cards_layout.addWidget(self.card_avg)
        cards_layout.addWidget(self.card_max)
        cards_layout.addWidget(self.card_lstm)
        self.right_layout.addLayout(cards_layout)

    def create_metric_card(self, title_text, color, with_badge=False, accent_border=False):
        card = QFrame()
        border_color = "#2C2614" if accent_border else "#1C1C22"
        bg_color = "#11100C" if accent_border else "#0E0E12"
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {bg_color};
                border-radius: 12px;
                border: 1px solid {border_color};
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(6)

        title = QLabel(title_text)
        title.setStyleSheet(
            "color: #71717A; font-size: 11px; font-weight: 700; letter-spacing: 0.8px; border: none; background: transparent;"
        )
        layout.addWidget(title)

        val_row = QHBoxLayout()
        val_row.setSpacing(10)

        val = QLabel("-")
        val.setStyleSheet(f"color: {color}; font-size: 26px; font-weight: 700; border: none; background: transparent;")
        val_row.addWidget(val)

        badge = None
        if with_badge:
            badge = QLabel("")
            badge.setVisible(False)
            val_row.addWidget(badge)

        val_row.addStretch()
        layout.addLayout(val_row)
        return card, title, val, badge

    def setup_graph_header(self):
        header = QHBoxLayout()
        header.setSpacing(10)

        btn_pill_style = """
            QPushButton {
                background-color: #121216;
                color: #D4D4D8;
                border: 1px solid #22222A;
                border-radius: 8px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1A1A20;
                border-color: #383842;
                color: #FFFFFF;
            }
            QPushButton::menu-indicator { width: 0px; }
        """
        menu_style = """
            QMenu {
                background-color: #141418;
                color: #FFF;
                border: 1px solid #2E2E36;
                border-radius: 8px;
                padding: 6px;
            }
            QMenu::item {
                padding: 6px 14px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background-color: #27272F;
            }
        """

        self.type_btn = QPushButton(" Динаміка")
        self.type_btn.setIcon(self.create_icon_type())
        self.type_btn.setIconSize(QSize(16, 16))
        self.type_btn.setStyleSheet(btn_pill_style)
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

        self.grad_btn = QPushButton(" Градієнт")
        self.grad_btn.setIcon(self.create_icon_grad())
        self.grad_btn.setIconSize(QSize(16, 16))
        self.grad_btn.setStyleSheet(btn_pill_style)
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

        self.color_btn = QPushButton(" Колір")
        self.color_btn.setIcon(self.create_icon_color())
        self.color_btn.setIconSize(QSize(14, 14))
        self.color_btn.setStyleSheet(btn_pill_style)
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.settings_menu = QMenu(self)
        self.settings_menu.setStyleSheet(
            "QMenu { background-color: #141418; border: 1px solid #2E2E36; border-radius: 10px; padding: 10px; }"
        )

        palette_widget = QWidget()
        palette_widget.setStyleSheet("background: transparent;")
        palette_layout = QVBoxLayout(palette_widget)
        palette_layout.setContentsMargins(4, 4, 4, 4)

        grid = QGridLayout()
        grid.setSpacing(8)
        row, col = 0, 0
        for _, hex_code in self.colors_palette.items():
            btn = QPushButton()
            btn.setFixedSize(26, 26)
            btn.setStyleSheet(f"background-color: {hex_code}; border-radius: 13px; border: 2px solid #222;")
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

        # Контейнер перемикачів періоду (Segmented Control)
        period_box = QFrame()
        period_box.setStyleSheet("""
            QFrame {
                background-color: #121216;
                border: 1px solid #22222A;
                border-radius: 8px;
            }
        """)
        time_layout = QHBoxLayout(period_box)
        time_layout.setContentsMargins(3, 3, 3, 3)
        time_layout.setSpacing(2)
        self.time_buttons = []

        for text, days in [("1W", 7), ("1M", 30), ("3M", 90), ("1Y", 365)]:
            btn = QPushButton(text)
            btn.setProperty("days", days)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, d=days: self.set_period(d))
            self.time_buttons.append(btn)
            time_layout.addWidget(btn)

        header.addWidget(period_box)
        self.right_layout.addLayout(header)

    def setup_chart_area(self):
        self.chart_frame = QFrame()
        self.chart_frame.setStyleSheet("""
            QFrame {
                background-color: #0E0E12;
                border-radius: 12px;
                border: 1px solid #1C1C22;
            }
        """)
        layout = QVBoxLayout(self.chart_frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        # Верхня легенда всередині картки графіка
        legend_row = QHBoxLayout()
        legend_row.setSpacing(18)

        self.legend_hist = QLabel("● Історія (фільтр Калмана)")
        self.legend_hist.setStyleSheet(
            f"color: {self.current_color_hex}; font-size: 12px; font-weight: 600; border: none; background: transparent;"
        )
        self.legend_lstm = QLabel("┄ Прогноз нейромережі LSTM (7 днів)")
        self.legend_lstm.setStyleSheet(
            "color: #FFD700; font-size: 12px; font-weight: 600; border: none; background: transparent;"
        )

        legend_row.addWidget(self.legend_hist)
        legend_row.addWidget(self.legend_lstm)
        legend_row.addStretch()
        layout.addLayout(legend_row)

        date_axis = DateAxisItem(lambda: self.current_dates + self.current_lstm_dates, orientation="bottom")
        self.graph_widget = pg.PlotWidget(background=None, axisItems={"bottom": date_axis})
        self.graph_widget.showGrid(x=True, y=True, alpha=0.10)
        self.graph_widget.setMenuEnabled(False)
        self.graph_widget.getPlotItem().hideButtons()
        self.graph_widget.showAxis("right")
        self.graph_widget.hideAxis("left")

        axis_pen = pg.mkPen(color=(45, 45, 52))
        for ax in ["right", "bottom"]:
            self.graph_widget.getAxis(ax).setPen(axis_pen)
            self.graph_widget.getAxis(ax).setTextPen("#71717A")

        self.v_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#52525B", style=Qt.PenStyle.DashLine))
        self.h_line = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen("#52525B", style=Qt.PenStyle.DashLine))
        self.graph_widget.addItem(self.v_line, ignoreBounds=True)
        self.graph_widget.addItem(self.h_line, ignoreBounds=True)

        self.today_line = pg.InfiniteLine(
            angle=90,
            movable=False,
            pen=pg.mkPen("#FFD700", width=1.2, style=Qt.PenStyle.DashLine),
            label="Сьогодні",
            labelOpts={"position": 0.93, "color": "#FFD700", "fill": (28, 25, 16, 220)},
        )
        self.graph_widget.addItem(self.today_line, ignoreBounds=True)

        self.hover_dot = pg.ScatterPlotItem(
            size=10, brush=pg.mkBrush(self.current_color_hex), pen=pg.mkPen("#0E0E12", width=2)
        )
        self.hover_dot.setZValue(95)
        self.hover_dot.hide()
        self.graph_widget.addItem(self.hover_dot)

        self.price_box = pg.TextItem(fill=pg.mkBrush("#18181D"), border=pg.mkPen("#32323C"))
        self.date_box = pg.TextItem(fill=pg.mkBrush("#18181D"), border=pg.mkPen("#32323C"))
        self.price_box.setZValue(100)
        self.date_box.setZValue(100)
        self.graph_widget.addItem(self.price_box)
        self.graph_widget.addItem(self.date_box)

        self.proxy = pg.SignalProxy(self.graph_widget.scene().sigMouseMoved, rateLimit=60, slot=self.mouse_moved)
        layout.addWidget(self.graph_widget)
        self.right_layout.addWidget(self.chart_frame, stretch=1)

    def get_combo_style(self):
        return """
            QComboBox {
                background: #141418;
                border: 1px solid #22222A;
                border-radius: 8px;
                color: #F4F4F5;
                padding: 10px 14px;
                font-weight: 600;
                font-size: 13px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox:hover { border-color: #3F3F46; }
            QComboBox QAbstractItemView {
                background-color: #18181D;
                color: #FFF;
                selection-background-color: #27272F;
                border: 1px solid #32323C;
            }
        """

    def update_time_buttons_style(self):
        active_style = """
            QPushButton {
                background-color: #27272F;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-weight: 700;
                font-size: 12px;
            }
        """
        inactive_style = """
            QPushButton {
                background-color: transparent;
                color: #71717A;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover { color: #E4E4E7; }
        """
        for btn in self.time_buttons:
            btn.setStyleSheet(active_style if btn.property("days") == self.current_period_days else inactive_style)

    def update_currency_buttons_style(self):
        active_style = f"""
            QPushButton {{
                background-color: #17171D;
                color: #FFFFFF;
                border: 1px solid #2A2A34;
                border-left: 3px solid {self.current_color_hex};
                border-radius: 8px;
                padding: 10px 14px;
                font-weight: 700;
                font-size: 13px;
                text-align: left;
            }}
        """
        inactive_style = """
            QPushButton {
                background-color: transparent;
                color: #8E8E98;
                border: 1px solid transparent;
                border-radius: 8px;
                padding: 10px 14px;
                font-weight: 600;
                font-size: 13px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #121216;
                border: 1px solid #1E1E26;
                color: #FFFFFF;
            }
        """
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
        self.retranslate_ui(self.lang_combo.currentText())
        self.redraw_graph()

    def set_color(self, hex_code):
        self.current_color_hex = hex_code
        self.settings_menu.hide()
        self.color_btn.setIcon(self.create_icon_color())
        self.legend_hist.setStyleSheet(
            f"color: {self.current_color_hex}; font-size: 12px; font-weight: 600; border: none; background: transparent;"
        )
        self.update_currency_buttons_style()
        self.redraw_graph()

    def set_gradient(self, idx):
        self.current_grad_idx = idx
        self.redraw_graph()

    def _style_delta_badge(self, badge: QLabel, pct_diff: float):
        is_positive = pct_diff >= 0
        arrow = "▲" if is_positive else "▼"
        sign = "+" if is_positive else ""
        fg = "#00FF87" if is_positive else "#FF453A"
        bg = "rgba(0, 255, 135, 0.12)" if is_positive else "rgba(255, 69, 58, 0.14)"
        badge.setText(f"{arrow} {sign}{pct_diff:.2f}%")
        badge.setStyleSheet(f"""
            background-color: {bg};
            color: {fg};
            border: none;
            border-radius: 5px;
            padding: 3px 7px;
            font-size: 11px;
            font-weight: 700;
        """)
        badge.setVisible(True)

    # ----- ЛОГІКА ДВОФАЗНОЇ АНІМАЦІЇ -----
    def animate_graph(self):
        self.anim_idx = 0
        self.anim_phase = 1
        self.grad_anim_progress = 0.0
        self.animation_timer.start(25)

    def animate_step(self):
        if self.anim_phase == 1:
            step = max(1, len(self.current_exact) // 40)
            self.anim_idx += step
            if self.anim_idx >= len(self.current_exact):
                self.anim_idx = len(self.current_exact)
                self.anim_phase = 2
        elif self.anim_phase == 2:
            self.grad_anim_progress += 0.03
            if self.grad_anim_progress >= 1.0:
                self.grad_anim_progress = 1.0
                self.animation_timer.stop()

        self.redraw_graph(is_animated=True)

    def on_currency_changed(self):
        curr = self.current_currency
        req_days = self.current_period_days

        is_uk = self.lang_combo.currentText() == "Українська"
        self.curr_val.setText("Оновлення..." if is_uk else "Updating...")
        self.curr_val.setStyleSheet("color: #71717A; font-size: 18px; font-weight: 600; border: none; background: transparent;")
        self.curr_badge.setVisible(False)
        self.lstm_badge.setVisible(False)
        QApplication.processEvents()

        # Синхронізуємо через API один раз за сесію для кожної валюти
        if curr not in self.synced_currencies:
            try:
                smart_sync(curr)
                self.synced_currencies.add(curr)
            except Exception as e:
                logger.error(f"Збій автооновлення бази для {curr}: {e}")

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
            first_p = self.current_exact[0]
            avg_p = sum(self.current_exact) / len(self.current_exact)
            max_p = max(self.current_exact)

            pct_period = ((last_p - first_p) / first_p * 100) if first_p else 0.0
            self.curr_val.setStyleSheet("color: #FFFFFF; font-size: 26px; font-weight: 700; border: none; background: transparent;")
            self.curr_val.setText(f"₴{last_p:.2f}")
            self._style_delta_badge(self.curr_badge, pct_period)

            self.avg_val.setText(f"₴{avg_p:.2f}")
            self.max_val.setText(f"₴{max_p:.2f}")

            if self.current_lstm_preds:
                target_p = self.current_lstm_preds[-1]
                pct_lstm = ((target_p - last_p) / last_p * 100) if last_p else 0.0
                self.lstm_val.setText(f"₴{target_p:.2f}")
                self._style_delta_badge(self.lstm_badge, pct_lstm)
            else:
                self.lstm_val.setText("-")

            if self.current_dates:
                self.status_badge.setText(f"● Actual: {self.current_dates[-1]}")

            self.animate_graph()

    def redraw_graph(self, is_animated=False):
        self.graph_widget.clearPlots()
        if not self.current_exact:
            return

        limit = self.anim_idx if is_animated else len(self.current_exact)
        is_dynamic = self.current_type_idx == 0
        data = (self.current_exact if is_dynamic else self.current_trend)[:limit]

        all_y_vals = (self.current_exact if is_dynamic else self.current_trend) + self.current_lstm_preds
        y_min, y_max = min(all_y_vals), max(all_y_vals)
        y_padding = (y_max - y_min) * 0.16
        if y_padding == 0:
            y_padding = 0.5

        pen_hist = pg.mkPen(color=self.current_color_hex, width=2.5)
        x_hist = list(range(len(data)))

        brush_hist = None
        if self.current_grad_idx > 0 and len(data) > 1:
            if not is_animated or self.anim_phase == 2:
                target_opacity = [0, 35, 75, 135][self.current_grad_idx]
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

        # ПРОГНОЗ LSTM
        show_forecast = not is_animated or (self.anim_phase == 2 and self.grad_anim_progress >= 1.0)

        if show_forecast and self.current_lstm_preds:
            x_fut = list(
                range(len(self.current_exact) - 1, len(self.current_exact) - 1 + len(self.current_lstm_preds) + 1)
            )
            y_fut = [self.current_exact[-1]] + self.current_lstm_preds

            pen_fut = pg.mkPen(color="#FFD700", width=2.5, style=Qt.PenStyle.DashLine)

            brush_fut = None
            if self.current_grad_idx > 0:
                opacity_fut = [0, 25, 55, 90][self.current_grad_idx]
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

            history_data = self.current_exact if self.current_type_idx == 0 else self.current_trend
            history_len = len(history_data)

            all_values = history_data + self.current_lstm_preds
            all_dates = self.current_dates + self.current_lstm_dates

            if 0 <= idx < len(all_values):
                val = all_values[idx]
                date = all_dates[idx] if idx < len(all_dates) else ""

                is_forecast = idx >= history_len
                start_val = history_data[0]
                diff = ((val - start_val) / start_val) * 100

                is_uk = self.lang_combo.currentText() == "Українська"
                fc_text = "ПРОГНОЗ LSTM" if is_uk else "LSTM FORECAST"
                type_label = (
                    f"<br><span style='color: #FFD700; font-size: 10px; font-weight: bold;'>{fc_text}</span>"
                    if is_forecast
                    else ""
                )

                color = "#00FF87" if diff >= 0 else "#FF453A"
                sign = "+" if diff >= 0 else ""

                self.price_box.setHtml(
                    f"<div style='text-align: right; padding: 2px 4px;'>"
                    f"<span style='color: #FFF; font-size: 13px; font-weight: bold;'>₴{val:.4f}</span>{type_label}<br>"
                    f"<span style='color: {color}; font-size: 11px; font-weight: 600;'>{sign}{diff:.2f}%</span>"
                    f"</div>"
                )
                self.date_box.setHtml(
                    f"<div style='text-align: center; color: #E4E4E7; font-size: 11px; font-weight: 600; padding: 2px 6px;'>{date}</div>"
                )

                dot_color = "#FFD700" if is_forecast else self.current_color_hex
                self.hover_dot.setBrush(pg.mkBrush(dot_color))
                self.hover_dot.setData([idx], [val])
                self.hover_dot.show()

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
            self.hover_dot.hide()

    def retranslate_ui(self, lang):
        t = TRANSLATIONS.get(lang, TRANSLATIONS["English"])
        is_uk = lang == "Українська"

        self.app_title.setText(t["app_title"])
        self.lbl_curr.setText(t["currency_label"])
        self.lbl_lang.setText(t["lang_label"])
        self.curr_title.setText(t["curr_rate"])
        self.avg_title.setText(t["avg_label"])
        self.max_title.setText(t["max_label"])
        self.lstm_title.setText("ПРОГНОЗ LSTM (7Д)" if is_uk else "LSTM FORECAST (7D)")

        self.action_dyn.setText(t["dyn"])
        self.action_mac.setText(t["mac"])
        self.type_btn.setText(f" {t['dyn'] if self.current_type_idx == 0 else t['mac']}")
        self.grad_btn.setText(" Градієнт" if is_uk else " Gradient")
        self.color_btn.setText(" Колір" if is_uk else " Color")

        self.legend_hist.setText("● Історія (фільтр Калмана)" if is_uk else "● History (Kalman Filter)")
        self.legend_lstm.setText("┄ Прогноз нейромережі LSTM (7 днів)" if is_uk else "┄ LSTM Neural Forecast (7 Days)")
        self.today_line.label.setFormat("Сьогодні" if is_uk else "Today")

        for i, text_key in enumerate(["no_grad", "low_grad", "mid_grad", "high_grad"]):
            self.grad_actions[i].setText(t[text_key])


if __name__ == "__main__":
    init_db()
    init_macro_db()

    try:
        app = QApplication(sys.argv)

        try:
            pixmap = QPixmap(resource_path("assets/logo.jpg"))
            pixmap = pixmap.scaled(
                500, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            splash = QSplashScreen(pixmap, Qt.WindowType.WindowStaysOnTopHint)
            splash.show()
            app.processEvents()
        except Exception:
            splash = None

        win = CurrencyApp()

        def show_main_window():
            if splash:
                splash.finish(win)
            win.show()
            win.on_currency_changed()

        QTimer.singleShot(800, show_main_window)
        sys.exit(app.exec())
    except Exception as e:
        logger.critical(f"Критичний збій додатка: {e}", exc_info=True)