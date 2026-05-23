from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)
import threading
from PyQt6.QtGui import QColor, QFont

from config import AppConfig
from capture_worker import CaptureWorker
from tts_worker import TTSWorker


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = AppConfig()
        self.capture_worker: CaptureWorker | None = None
        self.tts_worker: TTSWorker | None = None
        self._init_ui()
        self._init_tts()

    # ── UI construction ────────────────────────────────────────────

    def _init_ui(self):
        self.setWindowTitle("直播文字监控")
        self.setMinimumSize(800, 600)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # --- top bar ---
        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("URL:"))

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("输入直播页面 URL...")
        self.url_input.returnPressed.connect(self._on_start)
        top_bar.addWidget(self.url_input, stretch=1)

        self.btn_start = QPushButton("确定")
        self.btn_start.clicked.connect(self._on_start)
        top_bar.addWidget(self.btn_start)

        self.btn_stop = QPushButton("停止")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop)
        top_bar.addWidget(self.btn_stop)

        self.btn_clear = QPushButton("清除")
        self.btn_clear.clicked.connect(self._on_clear)
        top_bar.addWidget(self.btn_clear)

        self.btn_settings = QPushButton("设置")
        self.btn_settings.clicked.connect(self._on_settings)
        top_bar.addWidget(self.btn_settings)

        layout.addLayout(top_bar)

        # --- info label ---
        self.info_label = QLabel("就绪 - 请输入 URL 并点击确定开始监控")
        layout.addWidget(self.info_label)

        # --- message list ---
        self.message_list = QListWidget()
        self.message_list.setFont(QFont("Microsoft YaHei", 10))
        self.message_list.setAlternatingRowColors(True)
        layout.addWidget(self.message_list, stretch=1)

        # --- status bar ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self._update_status()

        self._apply_stylesheet()

    def _apply_stylesheet(self):
        self.setStyleSheet("""
            QListWidget {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                font-family: "Microsoft YaHei", "SimHei", sans-serif;
            }
            QListWidget::item:alternate {
                background-color: #252525;
            }
            QLineEdit {
                padding: 4px 8px;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                font-size: 13px;
            }
            QPushButton {
                padding: 5px 18px;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                background-color: #0e639c;
                color: white;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1177bb;
            }
            QPushButton:disabled {
                background-color: #3c3c3c;
                color: #888;
            }
        """)

    # ── TTS ────────────────────────────────────────────────────────

    def _init_tts(self):
        self.tts_worker = TTSWorker(
            speed=self.config.tts_speed, volume=self.config.tts_volume
        )
        self.tts_thread = threading.Thread(
            target=self.tts_worker.run, daemon=True
        )
        self.tts_thread.start()

    # ── Start / Stop ───────────────────────────────────────────────

    def _on_start(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "提示", "请输入有效的 URL")
            return

        # Stop previous session
        if self.capture_worker is not None:
            self._on_stop()

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.url_input.setEnabled(False)

        self.capture_worker = CaptureWorker(
            url=url, poll_interval_ms=self.config.refresh_interval_ms
        )
        self.capture_worker.data_captured.connect(self._on_data)
        self.capture_worker.status_changed.connect(self._on_status)
        self.capture_worker.error_occurred.connect(self._on_error)
        self.capture_worker.finished.connect(self._on_capture_finished)
        self.capture_worker.start()

    def _on_stop(self):
        if self.capture_worker is not None:
            self.capture_worker.stop()
        self.btn_stop.setEnabled(False)

    def _on_clear(self):
        self.message_list.clear()
        self._update_status()

    # ── Data handling ──────────────────────────────────────────────

    def _on_data(self, items: list):
        new_msgs = 0
        for item in items:
            msg_text = item.get("msgText", item.get("text", ""))
            match_ms = item.get("time", "")
            home = item.get("homeScore")
            guest = item.get("guestScore")

            # Convert match time from ms to M:SS
            match_time = ""
            if match_ms and str(match_ms).isdigit():
                total_sec = int(match_ms) // 1000
                minutes = total_sec // 60
                seconds = total_sec % 60
                match_time = f"{minutes}:{seconds:02d}"

            score_part = ""
            if home is not None and guest is not None:
                score_part = f" [{home}-{guest}]"

            display = f"[{match_time}]{score_part} {msg_text}"

            list_item = QListWidgetItem(display)
            item_color = item.get("color", "")

            matched = False
            for kw in self.config.highlight_keywords:
                if kw in msg_text:
                    list_item.setForeground(QColor("#ff4444"))
                    list_item.setFont(
                        QFont("Microsoft YaHei", 10, QFont.Weight.Bold)
                    )
                    matched = True
                    break

            if not matched:
                list_item.setFont(QFont("Microsoft YaHei", 10))

            self.message_list.addItem(list_item)
            new_msgs += 1

        # Trim old messages
        while self.message_list.count() > self.config.max_messages:
            self.message_list.takeItem(0)

        if new_msgs > 0:
            self.message_list.scrollToBottom()

        # Send to TTS
        if self.config.tts_enabled and self.tts_worker is not None:
            for item in items:
                text = item.get("msgText", item.get("text", ""))
                priority = "normal"
                for kw in self.config.highlight_keywords:
                    if kw in text:
                        priority = "high"
                        break
                self.tts_worker.speak(text, priority)

        self._update_status()

    # ── Status / Error ─────────────────────────────────────────────

    def _on_status(self, msg: str):
        self.status_bar.showMessage(msg)
        self.info_label.setText(msg)

    def _on_error(self, msg: str):
        QMessageBox.critical(self, "错误", msg)
        self._on_capture_finished()

    def _on_capture_finished(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.url_input.setEnabled(True)

    def _update_status(self):
        count = self.message_list.count()
        tts_text = "开" if self.config.tts_enabled else "关"
        self.status_bar.showMessage(
            f"刷新间隔: {self.config.refresh_interval_ms}ms  |  "
            f"消息数: {count}  |  "
            f"TTS: {tts_text}"
        )

    # ── Settings ───────────────────────────────────────────────────

    def _on_settings(self):
        dialog = SettingsDialog(self.config, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.config = dialog.config
            if self.tts_worker is not None:
                self.tts_worker.update_settings(
                    self.config.tts_speed, self.config.tts_volume
                )
            self._update_status()

    # ── Close ──────────────────────────────────────────────────────

    def closeEvent(self, event):
        self._on_stop()
        if self.tts_worker is not None:
            self.tts_worker.stop()
        event.accept()


# ═══════════════════════════════════════════════════════════════════
# Settings Dialog
# ═══════════════════════════════════════════════════════════════════

class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("设置")
        self.setMinimumWidth(360)
        self._init_ui()
        self._load()

    def _init_ui(self):
        layout = QFormLayout(self)

        self.refresh_spin = QSpinBox()
        self.refresh_spin.setRange(100, 5000)
        self.refresh_spin.setSuffix(" ms")
        layout.addRow("刷新间隔:", self.refresh_spin)

        self.max_msg_spin = QSpinBox()
        self.max_msg_spin.setRange(100, 5000)
        self.max_msg_spin.setSuffix(" 条")
        layout.addRow("最大消息数:", self.max_msg_spin)

        self.tts_check = QCheckBox()
        layout.addRow("启用语音播报:", self.tts_check)

        self.speed_spin = QSpinBox()
        self.speed_spin.setRange(-10, 10)
        self.speed_spin.setValue(0)
        layout.addRow("语速 (-10~10):", self.speed_spin)

        self.volume_spin = QSpinBox()
        self.volume_spin.setRange(0, 100)
        self.volume_spin.setValue(80)
        self.volume_spin.setSuffix(" %")
        layout.addRow("音量:", self.volume_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _load(self):
        self.refresh_spin.setValue(self.config.refresh_interval_ms)
        self.max_msg_spin.setValue(self.config.max_messages)
        self.tts_check.setChecked(self.config.tts_enabled)
        self.speed_spin.setValue(self.config.tts_speed)
        self.volume_spin.setValue(self.config.tts_volume)

    def _on_accept(self):
        self.config.refresh_interval_ms = self.refresh_spin.value()
        self.config.max_messages = self.max_msg_spin.value()
        self.config.tts_enabled = self.tts_check.isChecked()
        self.config.tts_speed = self.speed_spin.value()
        self.config.tts_volume = self.volume_spin.value()
        self.accept()
