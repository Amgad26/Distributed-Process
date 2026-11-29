from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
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
    "button_height": 40,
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

def make_navigation_panel():
    navigation_panels = ["Dashboard", "Algorithms", "Comparisons", "History"]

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
        button.setMaximumSize(SIZES["button_width"], SIZES["button_height"])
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