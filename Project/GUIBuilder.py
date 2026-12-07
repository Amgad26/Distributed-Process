from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
)

ALGORITHMS = [
            "K-Means Clustering",
            "Graph Processing",
            "Monte Carlo Simulation",
            ]

EXECUTION_MODES = ["Sequential", "Multi-Core", "Distributed"]

SIZES = {
    "button_width": 150,
    "button_width_title": 190,
    "button_height": 40,
    "big_title_font_size": 29,  # the big title on the dashboard
    "title_font_size": 24,      # screen titles ("Execution monitoring")
    "subtitle_font_size": 14,   # the grey line under the title
    "label_font_size": 13,      # normal text, form labels, table cells
    "heading_font_size": 15,    # card titles (semi-bold)
    "stat_font_size": 26,       # big numbers on stat cards (bold)
}

COLORS = {
    # Main window and surfaces
    "background": "#F3F6FB",       # soft blue-gray canvas
    "surface": "#FFFFFF",          # cards and table surface
    "border": "#E1E7F0",           # subtle neutral border

    # Text
    "label_text": "#182338",       # main headings and important text
    "subtitle_text": "#69778D",    # secondary text
    "muted_text": "#91A0B5",       # hints / less important labels

    # Navigation
    "sidebar": "#17243A",          # deep navy
    "sidebar_button": "#22334D",   # navigation button
    "sidebar_button_hover": "#2D4564",
    "sidebar_text": "#EAF0F8",
    "sidebar_muted": "#AAB8CC",

    # Actions and highlights
    "primary": "#5865E8",          # indigo primary action
    "primary_hover": "#4653D3",
    "primary_pressed": "#3945B8",
    "accent": "#14A99A",           # teal for secondary highlights
    "accent_soft": "#E5F6F3",

    # Status colors for future screens
    "success": "#16865D",
    "success_soft": "#E7F5EE",
    "warning": "#B7791F",
    "warning_soft": "#FFF5E3",
    "danger": "#C44747",
    "danger_soft": "#FCECEC",

    # Default button colors
    "button_background": "#5865E8",
    "button_hover": "#4653D3",
    "button_pressed": "#3945B8",
    "button_text": "#FFFFFF",

    # Card / table colors
    "card_background": "#FFFFFF",
    "card_border": "#E1E7F0",
    "table_header": "#F6F8FC",
    "table_alternate": "#F8FAFD",
    "table_selected": "#E9EDFF",
}

INPUT_STYLE = f"""
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {COLORS['surface']};
        color: {COLORS['label_text']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 8px 12px;
        min-height: 22px;
        font-size: {SIZES['label_font_size']}px;
        selection-background-color: {COLORS['table_selected']};
        selection-color: {COLORS['label_text']};
    }}
    QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
        border: 1px solid {COLORS['muted_text']};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1px solid {COLORS['primary']};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        background-color: {COLORS['background']};
        color: {COLORS['muted_text']};
        border: 1px solid {COLORS['border']};
    }}

    /* ---------- Spin box buttons ---------- */
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 24px;
        border: none;
        border-top-right-radius: 7px;
        background-color: transparent;
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 24px;
        border: none;
        border-bottom-right-radius: 7px;
        background-color: transparent;
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {COLORS['table_header']};
    }}
    QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
    QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {{
        background-color: {COLORS['table_selected']};
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-bottom: 5px solid {COLORS['subtitle_text']};
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {COLORS['subtitle_text']};
    }}

    /* ---------- Combo box ---------- */
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        width: 28px;
        border: none;
    }}
    QComboBox::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {COLORS['subtitle_text']};
    }}
    QComboBox QAbstractItemView {{
        background-color: {COLORS['surface']};
        color: {COLORS['label_text']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 4px;
        outline: 0px;
        selection-background-color: {COLORS['table_selected']};
        selection-color: {COLORS['label_text']};
    }}
    QComboBox QAbstractItemView::item {{
        min-height: 28px;
        padding: 4px 8px;
        border-radius: 6px;
    }}
"""

CHECKBOX_STYLE = f"""
    QCheckBox {{
        spacing: 8px;
        color: {COLORS['label_text']};
        font-size: {SIZES['label_font_size']}px;
        background: transparent;
    }}
    QCheckBox::indicator {{
        width: 20px;
        height: 20px;
        border: 1.5px solid {COLORS['muted_text']};
        border-radius: 6px;
        background-color: {COLORS['surface']};
    }}
    QCheckBox::indicator:hover {{
        border: 1.5px solid {COLORS['primary']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {COLORS['primary']};
        border: 1.5px solid {COLORS['primary']};
    }}
    QCheckBox::indicator:checked:hover {{
        background-color: {COLORS['primary_hover']};
        border: 1.5px solid {COLORS['primary_hover']};
    }}
    QCheckBox::indicator:disabled {{
        background-color: {COLORS['border']};
        border: 1.5px solid {COLORS['border']};
    }}
"""

def make_navigation_panel():
    # navigation_panels = ["Dashboard", "Algorithms", "Comparisons", "History"]
    navigation_panels = ["Algorithms", "Results"]

    vertical_panel = QWidget()
    vertical_layout = QVBoxLayout()
    
    vertical_layout.addWidget(make_label("Navigation", SIZES["title_font_size"], COLORS["sidebar_text"], bold_type = "bold"))

    buttons = {}

    for panel in navigation_panels:
        button = make_button(
            panel,
            background_color = COLORS["sidebar_button"],
            text_color = COLORS["sidebar_text"],
            hover_color = COLORS["sidebar_button_hover"],
            fill_the_space = True
        )

        vertical_layout.addWidget(button)
        buttons[panel] = button

    vertical_layout.addStretch()  # push buttons to the top
    vertical_panel.setLayout(vertical_layout)

    return vertical_panel, buttons

def make_label(text, font_size , color, bold_type = "normal", alignment = Qt.AlignmentFlag.AlignCenter):
    # bold_type can be "normal" or "bold" or "semi-bold"
    # alignment can be Qt.AlignmentFlag.AlignCenter, Qt.AlignmentFlag.AlignLeft, or Qt.AlignmentFlag.AlignRight
    
    label = QLabel(text)
    label.setAlignment(alignment)
    label.setStyleSheet(f"font-size: {font_size}px; color: {color}; font-weight: {bold_type};")
    return label

def make_button(
    text,
    background_color = COLORS["button_background"],
    text_color = COLORS["button_text"],
    hover_color = None,
    fill_the_space = False,
):
    """Create a reusable button. Colors can be overridden for navigation buttons."""
    if hover_color is None:
        hover_color = COLORS["button_hover"]

    button = QPushButton(text)
    button.setMinimumSize(SIZES["button_width"], SIZES["button_height"])
    if not fill_the_space:
        button.setMaximumSize(SIZES["button_width_title"], SIZES["button_height"])
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setStyleSheet(f"""
        QPushButton {{
            background-color: {background_color};
            color: {text_color};
            border: none;
            border-radius: 8px;
            padding: 8px 14px;
            font-size: {SIZES['heading_font_size']}px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {hover_color};
        }}
        QPushButton:pressed {{
            background-color: {COLORS['primary_pressed']};
        }}
        QPushButton:disabled {{
            background-color: {COLORS['border']};
            color: {COLORS['muted_text']};
        }}
    """)
    return button

def make_card(
    title,
    description,
    title_font_size,
    description_font_size,
    title_color,
    description_color,
    title_alignment = Qt.AlignmentFlag.AlignCenter,
    description_alignment = Qt.AlignmentFlag.AlignCenter,
    widget = None,
    title_widget = None
):
    """Create a white dashboard card with a subtle border."""
    card = QFrame()
    card.setObjectName("card")
    card.setFrameShape(QFrame.Shape.NoFrame)
    card.setStyleSheet(f"""
        QFrame#card {{
            background-color: {COLORS['card_background']};
            border: 1px solid {COLORS['card_border']};
            border-radius: 12px;
        }}
    """)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.setSpacing(8)

    title_label = make_label(
        title, title_font_size, title_color, bold_type = "bold" , alignment = title_alignment
    )
    description_label = make_label(
        description, description_font_size, description_color, bold_type = "bold", alignment = description_alignment
    )
    description_label.setWordWrap(True)

    if title_widget is not None:
        title_panel = QWidget()
        title_layout = QHBoxLayout(title_panel)

        title_description_panel = QWidget()
        title_description_layout = QVBoxLayout(title_description_panel)
        
        title_description_layout.addWidget(title_label)
        title_description_layout.addWidget(description_label)
        
        title_layout.addWidget(title_description_panel)
        title_layout.addWidget(title_widget)
            
        layout.addWidget(title_panel)
        
    else:
        layout.addWidget(title_label)
        layout.addWidget(description_label)
        
    if widget is not None:
        layout.addWidget(widget)
    return card

def make_table(data, headers):
    """Create a styled table for experiment history and results."""
    table = QTableWidget()
    table.setObjectName("experimentTable")
    table.setRowCount(len(data))
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)

    table.setStyleSheet(f"""
        QTableWidget#experimentTable {{
            background-color: {COLORS['surface']};
            alternate-background-color: {COLORS['table_alternate']};
            color: {COLORS['label_text']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            selection-background-color: {COLORS['table_selected']};
            selection-color: {COLORS['label_text']};
            gridline-color: {COLORS['border']};
        }}
        QHeaderView::section {{
            background-color: {COLORS['table_header']};
            color: {COLORS['subtitle_text']};
            border: none;
            border-bottom: 1px solid {COLORS['border']};
            padding: 10px;
            font-weight: 600;
        }}
        QTableWidget::item {{
            padding: 8px;
            border: none;
        }}
    """)
    
    for row_idx, row_data in enumerate(data):
        for col_idx, cell_data in enumerate(row_data):
            table.setItem(row_idx, col_idx, QTableWidgetItem(str(cell_data)))
    
    return table


def make_line_edit(text="", placeholder=""):
    line_edit = QLineEdit()

    line_edit.setText(str(text))
    line_edit.setPlaceholderText(placeholder)
    line_edit.setStyleSheet(INPUT_STYLE)

    # placeholder color can't be set reliably through a stylesheet, so use the palette
    palette = line_edit.palette()
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(COLORS["muted_text"]))
    line_edit.setPalette(palette)

    return line_edit

def make_spin_box(value=0, minimum=0, maximum=1000000, width=None, height=None):
    spin_box = QSpinBox()

    spin_box.setRange(minimum, maximum)
    spin_box.setValue(value)
    spin_box.setStyleSheet(INPUT_STYLE)

    if width is not None:
        spin_box.setFixedWidth(width)
    if height is not None:
        spin_box.setFixedHeight(height)

    return spin_box

def make_double_spin_box(
    value = 0.0,
    minimum = 0.0,
    maximum = 1000000.0,
    decimals = 6
):
    spin_box = QDoubleSpinBox()

    spin_box.setRange(minimum, maximum)
    spin_box.setDecimals(decimals)
    spin_box.setValue(value)
    spin_box.setStyleSheet(INPUT_STYLE)

    return spin_box

def make_combo_box(options, current_value=None):
    combo_box = QComboBox()

    combo_box.addItems(options)

    if current_value is not None:
        combo_box.setCurrentText(str(current_value))

    combo_box.setCursor(Qt.CursorShape.PointingHandCursor)
    combo_box.setStyleSheet(INPUT_STYLE)

    return combo_box

def make_check_box(checked=False, text=""):
    check_box = QCheckBox(text)

    check_box.setChecked(checked)
    check_box.setCursor(Qt.CursorShape.PointingHandCursor)
    check_box.setStyleSheet(CHECKBOX_STYLE)

    return check_box
    
def make_parameter_input(parameter):

    widget_type = parameter["type"]
    default = parameter.get("default", None)

    if widget_type == "text":
        return make_line_edit(
            text = default or "",
            placeholder = parameter.get("placeholder", "")
        )

    elif widget_type == "integer":
        return make_spin_box(
            value = default if default is not None else 0,
            minimum = parameter.get("minimum", 0),
            maximum = parameter.get("maximum", 1000000)
        )

    elif widget_type == "float":
        return make_double_spin_box(
            value = default if default is not None else 0.0,
            minimum = parameter.get("minimum", 0.0),
            maximum = parameter.get("maximum", 1000000.0),
            decimals = parameter.get("decimals", 6)
        )

    elif widget_type == "combo":
        return make_combo_box(
            options = parameter["options"],
            current_value = default
        )

    elif widget_type == "checkbox":
        return make_check_box(
            checked = default if default is not None else False
        )

    return make_line_edit()

def make_parameter_field(parameter):
    """A label stacked over its input. Returns (container, input_widget)."""
    field = QWidget()
    field_layout = QVBoxLayout(field)
    field_layout.setContentsMargins(0, 0, 0, 0)
    field_layout.setSpacing(6)

    label = make_label(
        parameter["name"],
        SIZES["label_font_size"],
        COLORS["label_text"],
        bold_type="600",
        alignment=Qt.AlignmentFlag.AlignLeft,
    )
    input_field = make_parameter_input(parameter)

    field_layout.addWidget(label)
    field_layout.addWidget(input_field)
    return field, input_field


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget() if item is not None else None
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


def fill_parameter_grid(grid, parameters, store, columns=3):
    """Place each parameter in the grid and save its input widget in `store` by name."""
    for i, parameter in enumerate(parameters):
        field, input_field = make_parameter_field(parameter)
        grid.addWidget(field, i // columns, i % columns, Qt.AlignmentFlag.AlignTop)
        store[parameter["name"]] = input_field


def read_input_value(widget):
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        return widget.value()
    if isinstance(widget, QComboBox):
        return widget.currentText()
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, QLineEdit):
        return widget.text()
    return None

def show_message(parent, title, message, icon=QMessageBox.Icon.Warning, cancel_button=False):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(icon)

    box.setStyleSheet(f"""
        QMessageBox {{
            background-color: {COLORS['background']};
        }}
        QLabel {{
            color: {COLORS['label_text']};
            font-size: {SIZES['label_font_size']}px;
        }}
    """)

    ok_button = make_button("OK")
    box.addButton(ok_button, QMessageBox.ButtonRole.AcceptRole)

    if cancel_button:
        cancel = make_button("Cancel")
        box.addButton(cancel, QMessageBox.ButtonRole.RejectRole)

    box.exec()
    return box.clickedButton() is ok_button

class SpinnerDialog(QDialog):
    def __init__(self, title, rows, message=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {COLORS['background']};
            }}
        """)

        layout = QVBoxLayout(self)

        if message:
            layout.addWidget(make_label(
                message,
                SIZES["label_font_size"],
                COLORS["label_text"],
                bold_type="normal",
                alignment=Qt.AlignmentFlag.AlignCenter,
            ))

        self.spin_boxes = []
        for label_text, default, low, high in rows:
            layout.addWidget(make_label(
                label_text,
                SIZES["label_font_size"],
                COLORS["label_text"],
                bold_type="normal",
                alignment=Qt.AlignmentFlag.AlignLeft,
            ))
            box = make_spin_box(default, low, high)
            self.spin_boxes.append(box)
            layout.addWidget(box)

        ok_button = make_button("OK", fill_the_space=True)
        ok_button.clicked.connect(self.accept)
        ok_button.setDefault(True)
        layout.addWidget(ok_button)

def ask_values(title, rows, message=None, parent=None):
    """Returns a list of spinner values, or None if the dialog was closed."""
    dialog = SpinnerDialog(title, rows, message, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return [box.value() for box in dialog.spin_boxes]

class ChartCanvas(FigureCanvasQTAgg):
    """A matplotlib canvas that lets the page scroll when the mouse wheel is over it."""

    def wheelEvent(self, event):
        event.ignore()   # not handled here, so Qt passes it to the parent (the scroll area)
