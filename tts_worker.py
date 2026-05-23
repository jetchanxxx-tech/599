import time
from queue import Queue, Empty


class TTSWorker:
    def __init__(self, speed: int = 0, volume: int = 80):
        self.speed = speed
        self.volume = volume
        self.queue: Queue = Queue()
        self._stop = False

    def speak(self, text: str, priority: str = "normal",
              boost: bool = False, repeat: int = 1):
        self.queue.put((text, priority, boost, repeat))

    def stop(self):
        self._stop = True

    def update_settings(self, speed: int, volume: int):
        self.speed = speed
        self.volume = volume

    def run(self):
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()

        try:
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            speaker.Rate = self.speed
            speaker.Volume = self.volume
        except Exception:
            pythoncom.CoUninitialize()
            return

        while not self._stop:
            try:
                text, priority, boost, repeat = self.queue.get(timeout=0.1)

                if priority == "high":
                    speaker.Speak("", 3)

                if boost:
                    speaker.Volume = min(100, int(self.volume * 1.3))

                for _ in range(repeat):
                    if self._stop:
                        break
                    speaker.Speak(text, 0)
                    time.sleep(0.1)

                if boost:
                    speaker.Volume = self.volume

            except Empty:
                time.sleep(0.05)
            except Exception:
                time.sleep(0.1)

        try:
            speaker.Speak("", 3)
        except Exception:
            pass
        pythoncom.CoUninitialize()
