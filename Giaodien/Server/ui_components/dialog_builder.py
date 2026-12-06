import json
import re
from copy import deepcopy
from pathlib import Path

from .styles import DIALOG_STYLE
from .templates import TEMPLATES


BASE_DIR = Path(__file__).resolve().parent


STYLE = DIALOG_STYLE


def load_component_spec(relative_path):
    path = BASE_DIR / relative_path
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy component: {path}")

    spec = json.loads(path.read_text(encoding="utf-8"))
    template = deepcopy(TEMPLATES.get(spec.get("template"), {}))
    merged = {**template, **spec}
    if "fields" not in spec and "fields" in template:
        merged["fields"] = template["fields"]
    if "tables" not in spec and "tables" in template:
        merged["tables"] = template["tables"]
    return merged


def _add_items(combo, values):
    for value in values:
        combo.addItem(str(value))


def _qt_enum(QtWidgets, container, nested_name, fallback_name):
    value = container
    try:
        for part in nested_name.split("."):
            value = getattr(value, part)
        return value
    except AttributeError:
        return getattr(container, fallback_name)


def _configure_table(QtWidgets, table):
    table.setAlternatingRowColors(True)
    table.setWordWrap(False)
    table.setShowGrid(True)

    view = QtWidgets.QAbstractItemView
    table.setSelectionBehavior(_qt_enum(QtWidgets, view, "SelectionBehavior.SelectRows", "SelectRows"))
    table.setSelectionMode(_qt_enum(QtWidgets, view, "SelectionMode.SingleSelection", "SingleSelection"))
    table.setEditTriggers(_qt_enum(QtWidgets, view, "EditTrigger.NoEditTriggers", "NoEditTriggers"))
    table.setHorizontalScrollMode(_qt_enum(QtWidgets, view, "ScrollMode.ScrollPerPixel", "ScrollPerPixel"))
    table.setVerticalScrollMode(_qt_enum(QtWidgets, view, "ScrollMode.ScrollPerPixel", "ScrollPerPixel"))

    vertical_header = table.verticalHeader()
    vertical_header.setVisible(False)
    vertical_header.setDefaultSectionSize(40)
    vertical_header.setMinimumSectionSize(34)

    horizontal_header = table.horizontalHeader()
    horizontal_header.setDefaultSectionSize(150)
    horizontal_header.setMinimumSectionSize(95)
    horizontal_header.setStretchLastSection(True)
    horizontal_header.setSectionResizeMode(
        _qt_enum(QtWidgets, QtWidgets.QHeaderView, "ResizeMode.Interactive", "Interactive")
    )


def _configure_form_control(QtWidgets, widget):
    if isinstance(widget, (QtWidgets.QLineEdit, QtWidgets.QComboBox)):
        widget.setMinimumHeight(max(widget.minimumHeight(), 42))

    date_classes = []
    for class_name in ("QDateEdit", "QDateTimeEdit"):
        date_class = getattr(QtWidgets, class_name, None)
        if date_class is not None:
            date_classes.append(date_class)
    if date_classes and isinstance(widget, tuple(date_classes)):
        widget.setMinimumHeight(max(widget.minimumHeight(), 42))

    if isinstance(widget, QtWidgets.QTextEdit):
        widget.setMinimumHeight(max(widget.minimumHeight(), 92))


def _make_input(QtCore, QtWidgets, field):
    kind = field.get("kind", "text")
    readonly = bool(field.get("readonly"))

    if kind == "combo":
        widget = QtWidgets.QComboBox()
        _add_items(widget, field.get("options", []))
    elif kind == "date":
        widget = QtWidgets.QDateEdit()
        widget.setCalendarPopup(True)
        widget.setDisplayFormat("dd/MM/yyyy")
        widget.setDate(QtCore.QDate.currentDate())
    elif kind == "datetime":
        widget = QtWidgets.QDateTimeEdit()
        widget.setCalendarPopup(True)
        widget.setDisplayFormat("dd/MM/yyyy HH:mm")
        widget.setDateTime(QtCore.QDateTime.currentDateTime())
    elif kind == "textarea":
        widget = QtWidgets.QTextEdit()
        widget.setMaximumHeight(92)
        widget.setPlaceholderText(field.get("placeholder", ""))
    else:
        widget = QtWidgets.QLineEdit()
        widget.setPlaceholderText(field.get("placeholder", ""))
        if kind == "password":
            password_mode = getattr(QtWidgets.QLineEdit, "Password", None)
            if password_mode is None:
                password_mode = QtWidgets.QLineEdit.EchoMode.Password
            widget.setEchoMode(password_mode)

    widget.setObjectName(f"input_{field.get('name', 'field')}")
    widget.setEnabled(not readonly)
    _configure_form_control(QtWidgets, widget)
    return widget


def _value(widget):
    if hasattr(widget, "currentText"):
        return widget.currentText().strip()
    if hasattr(widget, "text"):
        return widget.text().strip()
    if hasattr(widget, "toPlainText"):
        return widget.toPlainText().strip()
    return ""


def _looks_like_number(value):
    normalized = (
        value.upper()
        .replace("VNĐ", "")
        .replace("VND", "")
        .replace(".", "")
        .replace(",", "")
        .replace(" ", "")
    )
    return normalized.isdigit()


def show_component_dialog(parent, relative_path, QtCore, QtWidgets, on_success_callback=None):
    print(f"[DEBUG] show_component_dialog ENTRY: path={relative_path}, has_callback={on_success_callback is not None}")
    spec = load_component_spec(relative_path)
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(spec.get("title", "Thao tác"))
    dialog.setModal(True)
    dialog.resize(spec.get("width", 680), spec.get("height", 620))
    dialog.setMinimumSize(min(spec.get("width", 680), 620), min(spec.get("height", 620), 560))

    root = QtWidgets.QVBoxLayout(dialog)
    root.setSpacing(12)
    root.setContentsMargins(18, 18, 18, 18)

    title = QtWidgets.QLabel(spec.get("title", "Thao tác"))
    title.setObjectName("dialogTitle")
    root.addWidget(title)

    subtitle_text = spec.get("subtitle")
    if subtitle_text:
        subtitle = QtWidgets.QLabel(subtitle_text)
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

    status_label = QtWidgets.QLabel(spec.get("notice", "Dữ liệu sẽ được validate trước khi gửi API."))
    status_label.setProperty("class", "notice")
    status_label.setWordWrap(True)
    root.addWidget(status_label)

    content_area = QtWidgets.QScrollArea()
    content_area.setWidgetResizable(True)
    content_area.setMinimumHeight(220)
    content_widget = QtWidgets.QWidget()
    content = QtWidgets.QVBoxLayout(content_widget)
    content.setSpacing(12)
    content.setContentsMargins(0, 0, 0, 0)
    content_area.setWidget(content_widget)
    root.addWidget(content_area, 1)

    panel = QtWidgets.QFrame()
    form = QtWidgets.QFormLayout(panel)
    form.setVerticalSpacing(14)
    form.setHorizontalSpacing(10)
    form.setContentsMargins(16, 16, 16, 16)
    try:
        form.setRowWrapPolicy(QtWidgets.QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    except AttributeError:
        form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.ExpandingFieldsGrow)

    inputs = []
    for item in spec.get("fields", []):
        label_text = item.get("label", item.get("name", "Trường"))
        if item.get("required"):
            label_text += " *"
        widget = _make_input(QtCore, QtWidgets, item)
        inputs.append((item, widget))
        form.addRow(label_text, widget)

    content.addWidget(panel)

    preview_text = spec.get("preview")
    if preview_text:
        preview = QtWidgets.QTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText(preview_text)
        preview.setMinimumHeight(150)
        content.addWidget(preview)

    for table_spec in spec.get("tables", []):
        section = QtWidgets.QLabel(table_spec.get("title", "Bảng dữ liệu"))
        section.setProperty("class", "sectionTitle")
        content.addWidget(section)

        table = QtWidgets.QTableWidget()
        columns = table_spec.get("columns", [])
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        table.setRowCount(0)
        table.setMinimumHeight(150)
        _configure_table(QtWidgets, table)
        content.addWidget(table)

    button_row = QtWidgets.QHBoxLayout()
    button_row.setSpacing(10)
    button_row.setContentsMargins(0, 10, 0, 0)
    button_row.addStretch(1)
    cancel_button = QtWidgets.QPushButton("Đóng" if spec.get("mode") == "detail" else "Hủy")
    primary_button = QtWidgets.QPushButton(spec.get("primary", "Lưu thay đổi"))
    cancel_button.setMinimumHeight(42)
    primary_button.setMinimumHeight(42)
    primary_button.setProperty("class", "dangerButton" if spec.get("kind") == "confirm" else "primaryButton")
    button_row.addWidget(cancel_button)
    button_row.addWidget(primary_button)
    root.addLayout(button_row)

    def validate():
        errors = []
        for item, widget in inputs:
            value = _value(widget)
            if item.get("required") and not _value(widget):
                errors.append(f"{item.get('label', item.get('name'))} không được rỗng")
                continue

            if not value:
                continue

            kind = item.get("kind", "text")
            name = item.get("name", "")
            label = item.get("label", name)

            if kind in {"money", "number"} and not _looks_like_number(value):
                errors.append(f"{label} phải là số hợp lệ")

            if name == "EMAIL" and value and "@" not in value:
                errors.append("EMAIL không đúng định dạng")

            if name == "SODIENTHOAI":
                digits = re.sub(r'\D', '', value)
                if len(digits) != 10:
                    errors.append("Số điện thoại phải đủ 10 số")

            if name.startswith("GIO") and not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", value):
                errors.append(f"{label} phải có định dạng HH:mm")

        if spec.get("kind") == "confirm":
            confirm = next((widget for item, widget in inputs if item.get("name") == "CONFIRM"), None)
            if confirm is not None:
                value = _value(confirm).upper()
                if value not in {"XOA", "THANHTOAN", "BACKUP", "RESTORE", "HUY"}:
                    errors.append("Giá trị xác nhận chưa đúng")
        return errors

    def submit():
        print(f"[DEBUG] submit() called, has_callback={on_success_callback is not None}")
        errors = validate()
        if errors:
            status_label.setText("\n".join(errors))
            status_label.setProperty("class", "error")
            status_label.style().unpolish(status_label)
            status_label.style().polish(status_label)
        else:
            # Thu thập dữ liệu từ form
            form_data = {}
            for item, widget in inputs:
                form_data[item.get("name", "")] = _value(widget)

            # Gọi callback nếu có
            if on_success_callback:
                print(f"[DEBUG] Calling on_success_callback...")
                try:
                    success, message = on_success_callback(form_data)
                    print(f"[DEBUG] callback returned: success={success}, message={message}")
                    if success:
                        status_label.setText(message or "Thao tác thành công!")
                        status_label.setProperty("class", "success")
                        status_label.style().unpolish(status_label)
                        status_label.style().polish(status_label)
                        # Đóng dialog sau 1 giây
                        QtCore.QTimer.singleShot(800, dialog.accept)
                    else:
                        status_label.setText(message or "Thao tác thất bại!")
                        status_label.setProperty("class", "error")
                        status_label.style().unpolish(status_label)
                        status_label.style().polish(status_label)
                except Exception as e:
                    status_label.setText(f"Lỗi: {str(e)}")
                    status_label.setProperty("class", "error")
                    status_label.style().unpolish(status_label)
                    status_label.style().polish(status_label)
            else:
                status_label.setText("Dữ liệu hợp lệ. Khi nối backend, thao tác này sẽ gửi dữ liệu.")
                status_label.setProperty("class", "success")
                status_label.style().unpolish(status_label)
                status_label.style().polish(status_label)

    cancel_button.clicked.connect(dialog.reject)
    primary_button.clicked.connect(submit)
    print(f"[DEBUG] Buttons connected: cancel={cancel_button.objectName()}, primary={primary_button.objectName()}")

    # Apply stylesheet AFTER all widgets are created and properties are set
    # This fixes "Could not parse stylesheet" errors
    dialog.setStyleSheet(STYLE)

    exec_dialog = getattr(dialog, "exec", None) or dialog.exec_
    return exec_dialog()
