import time
import threading
from pathlib import Path
from PyQt6.QtCore import QObject, pyqtSignal
from playwright.sync_api import sync_playwright

HOOK_SCRIPT = (Path(__file__).parent / "hook.js").read_text(encoding="utf-8")


class CaptureWorker(QObject):
    data_captured = pyqtSignal(list)
    status_changed = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, url: str, poll_interval_ms: int = 300):
        super().__init__()
        self.url = url
        self.poll_interval = poll_interval_ms / 1000.0
        self._running = False
        self._thread: threading.Thread | None = None

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _capture_loop(self):
        self.status_changed.emit("正在启动浏览器...")

        try:
            with sync_playwright() as p:
                user_data_dir = str(Path(__file__).parent / "chrome_profile")
                context = p.chromium.launch_persistent_context(
                    user_data_dir=user_data_dir,
                    channel="chrome",
                    headless=False,
                    args=["--disable-blink-features=AutomationControlled"],
                    viewport={"width": 1920, "height": 1080},
                )
                page = context.new_page()

                self.status_changed.emit(f"正在加载: {self.url}")
                page.goto(self.url, wait_until="domcontentloaded", timeout=30000)

                # Wait for Nuxt store to be ready
                self.status_changed.emit("等待页面初始化...")
                for _ in range(20):
                    if not self._running:
                        break
                    try:
                        ready = page.evaluate(
                            "() => !!(window.$nuxt && window.$nuxt.$store)"
                        )
                        if ready:
                            break
                    except Exception:
                        pass
                    time.sleep(1)

                # Inject hook after page is ready
                page.evaluate(HOOK_SCRIPT)
                self.status_changed.emit("监控中...")

                while self._running:
                    try:
                        events = page.evaluate(
                            "window._capturedEvents || []"
                        )
                        page.evaluate("window._capturedEvents = []")
                        if events:
                            self.data_captured.emit(events)
                    except Exception:
                        pass
                    time.sleep(self.poll_interval)

                context.close()
                self.status_changed.emit("已停止")

        except Exception as e:
            self.error_occurred.emit(f"抓取出错: {e}")
        finally:
            self._running = False
            self.finished.emit()
