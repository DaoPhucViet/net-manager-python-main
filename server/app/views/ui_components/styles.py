# -*- coding: utf-8 -*-
"""Shared Qt styles used by admin dialogs and the client UI."""

BASE_APP_STYLE = """
QWidget, QDialog {
    background-color: #F5F8FC;
    color: #1F2937;
    font-family: Segoe UI, Arial;
    font-size: 13px;
}
QFrame {
    background-color: #FFFFFF;
    border: 1px solid #D8E2EF;
    border-radius: 12px;
}
QLabel#dialogTitle, QLabel#clientTitle {
    font-size: 22px;
    font-weight: 800;
    color: #1F2937;
}
QLabel#dialogSubtitle, QLabel[class="muted"] {
    color: #64748B;
    font-weight: 600;
}
QLabel[class="sectionTitle"] {
    color: #003B73;
    font-size: 16px;
    font-weight: 800;
}
QLabel[class="metricTitle"] {
    color: #64748B;
    font-size: 12px;
    font-weight: 700;
}
QLabel[class="metricValue"] {
    color: #003B73;
    font-size: 18px;
    font-weight: 800;
}
QLabel[class="notice"] {
    background-color: #F8FBFF;
    border: 1px solid #D8E2EF;
    border-radius: 8px;
    padding: 8px 10px;
    color: #475569;
    font-weight: 600;
}
QLabel[class="error"] {
    background-color: #FFF1F2;
    border: 1px solid #FECDD3;
    border-radius: 8px;
    padding: 8px 10px;
    color: #BE123C;
    font-weight: 700;
}
QLabel[class="success"] {
    background-color: #DCFCE7;
    border: 1px solid #86EFAC;
    border-radius: 8px;
    padding: 8px 10px;
    color: #15803D;
    font-weight: 700;
}
QLabel[class="badge"] {
    background-color: #EAF3FF;
    color: #003B73;
    border-radius: 8px;
    padding: 5px 9px;
    font-weight: 800;
}
QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QTextEdit, QSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #C8D7E8;
    border-radius: 8px;
    padding: 9px 12px;
    min-height: 26px;
    selection-background-color: #D7EAFF;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QTextEdit:focus, QSpinBox:focus {
    border: 1px solid #0066CC;
}
QLineEdit:disabled, QComboBox:disabled, QTextEdit:disabled, QSpinBox:disabled {
    background-color: #F1F5F9;
    color: #64748B;
}
QTextEdit {
    min-height: 78px;
    padding-top: 10px;
}
QComboBox {
    padding-right: 34px;
}
QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {
    width: 30px;
    border-left: 1px solid #D8E2EF;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #C8D7E8;
    padding: 6px;
    selection-background-color: #EAF3FF;
    outline: 0;
}
QPushButton {
    border-radius: 8px;
    padding: 9px 14px;
    min-height: 24px;
    background-color: #FFFFFF;
    border: 1px solid #C8D7E8;
    color: #0066CC;
    font-weight: 700;
}
QPushButton:hover {
    background-color: #EAF3FF;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    border-color: #E2E8F0;
    color: #94A3B8;
}
QPushButton[class="primaryButton"] {
    background-color: #0066CC;
    color: #FFFFFF;
    border: 1px solid #0066CC;
}
QPushButton[class="primaryButton"]:hover {
    background-color: #0057AD;
}
QPushButton[class="secondaryButton"] {
    background-color: #FFFFFF;
    color: #0066CC;
    border: 1px solid #C8D7E8;
}
QPushButton[class="successButton"] {
    background-color: #16A34A;
    color: #FFFFFF;
    border: 1px solid #16A34A;
}
QPushButton[class="warningButton"] {
    background-color: #F59E0B;
    color: #FFFFFF;
    border: 1px solid #F59E0B;
}
QPushButton[class="dangerButton"] {
    background-color: #FFF1F2;
    color: #BE123C;
    border: 1px solid #FECDD3;
}
QPushButton[class="outlineButton"] {
    background-color: #FFFFFF;
    color: #003B73;
    border: 1px solid #C8D7E8;
}
QPushButton[class="ghostButton"] {
    background-color: transparent;
    color: #003B73;
    border: 1px solid transparent;
}
QToolButton {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    color: #003B73;
    font-weight: 800;
    padding: 6px 8px;
}
QToolButton:hover {
    background-color: #EAF3FF;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #D8E2EF;
    border-radius: 12px;
    gridline-color: #EEF3F8;
    selection-background-color: #EAF3FF;
    alternate-background-color: #F8FBFF;
    padding: 4px;
}
QTableWidget::item {
    padding: 8px 10px;
    min-height: 24px;
}
QTableWidget::item:selected {
    color: #003B73;
}
QHeaderView::section {
    background-color: #EAF3FF;
    color: #003B73;
    padding: 10px 12px;
    border: none;
    font-weight: 700;
}
QProgressBar {
    background-color: #EAF3FF;
    border: 1px solid #C8D7E8;
    border-radius: 8px;
    color: #003B73;
    font-weight: 800;
    min-height: 16px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #0066CC;
    border-radius: 7px;
}
QTabWidget::pane {
    border: 1px solid #D8E2EF;
    border-radius: 8px;
    background-color: #FFFFFF;
}
QTabBar::tab {
    background-color: #F8FBFF;
    border: 1px solid #D8E2EF;
    border-bottom: none;
    padding: 9px 14px;
    color: #003B73;
    font-weight: 700;
}
QTabBar::tab:selected {
    background-color: #0066CC;
    color: #FFFFFF;
}
"""


DIALOG_STYLE = BASE_APP_STYLE


CLIENT_STYLE = BASE_APP_STYLE + """
QWidget#ClientWindow {
    background-color: #F5F8FC;
}
QFrame#clientTitleBar {
    background-color: #003B73;
    border: none;
    border-radius: 12px;
}
QLabel#clientMachineName {
    background-color: transparent;
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 900;
}
QLabel#clientStatusText {
    background-color: transparent;
    color: #D7EAFF;
    font-weight: 700;
}
QComboBox#comboLanguage {
    min-height: 22px;
    padding: 5px 28px 5px 9px;
}
QFrame#clientPanel {
    background-color: #FFFFFF;
    border: 1px solid #D8E2EF;
    border-radius: 12px;
}
QFrame[class="metricBox"] {
    background-color: #F8FBFF;
    border: 1px solid #D8E2EF;
    border-radius: 8px;
}
QLabel[class="chatClient"] {
    background-color: #EAF3FF;
    color: #003B73;
    border-radius: 8px;
    padding: 8px 10px;
    font-weight: 600;
}
QLabel[class="chatAdmin"] {
    background-color: #F8FBFF;
    color: #334155;
    border: 1px solid #D8E2EF;
    border-radius: 8px;
    padding: 8px 10px;
    font-weight: 600;
}
"""
