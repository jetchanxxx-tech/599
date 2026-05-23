import time
from queue import Queue, Empty


class TTSWorker:
    def __init__(self, speed: int = 0, volume: float = 100):
        self.speed = speed       # SAPI rate: -10 to 10
        self.volume = volume     # SAPI volume: 0 to 100
        self.queue: Queue = Queue()
        self._stop = False

    def speak(self, text: str, priority: str = "normal"):
        self.queue.put((text, priority))

    def stop(self):
        self._stop = True

    def update_settings(self, speed: int, volume: float):
        self.speed = speed
        self.volume = volume

    def run(self):
        import pythoncom
        import win32com.client

        # Initialize COM for this thread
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
                text, priority = self.queue.get(timeout=0.1)
                if priority == "high":
                    # SVSFPurgeBeforeSpeak = 3: stop current speech
                    speaker.Speak("", 3)
                # SVSFlagsAsync = 0 (sync, blocking), SVSFDefault = 0
                speaker.Speak(text, 0)
            except Empty:
                time.sleep(0.05)
            except Exception:
                time.sleep(0.1)

        try:
            speaker.Speak("", 3)  # Purge on exit
        except Exception:
            pass
        pythoncom.CoUninitialize()
