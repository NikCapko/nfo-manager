from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

# максимальный таймаут извлечения кадра, сек
_PREVIEW_TIMEOUT = 10


class PreviewWorker(QThread):
    """Извлекает кадр из видео в отдельном потоке."""

    succeeded = pyqtSignal(str, str)  # (video_path, tmp_jpg_path)
    failed = pyqtSignal(str)  # video_path

    def __init__(self, mp4_path: Path, parent=None):
        super().__init__(parent)
        self.mp4_path = Path(mp4_path)

    def run(self):
        if self.isInterruptionRequested():
            self.failed.emit(str(self.mp4_path))
            return

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                tmp_path = tmp.name
            cmd = [
                "ffmpeg",
                "-i",
                str(self.mp4_path),
                "-ss",
                "00:01:00",
                "-vframes",
                "1",
                "-q:v",
                "2",
                "-y",
                tmp_path,
            ]
            if not self._run_process(cmd):
                self._cleanup(tmp_path)
                self.failed.emit(str(self.mp4_path))
                return
            self.succeeded.emit(str(self.mp4_path), tmp_path)
        except Exception:
            self._cleanup(tmp_path)
            self.failed.emit(str(self.mp4_path))

    def _run_process(self, cmd: list[str]) -> bool:
        """Запускает ffmpeg, убивая процесс при прерывании или таймауте."""
        proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        deadline = time.monotonic() + _PREVIEW_TIMEOUT
        try:
            while proc.poll() is None:
                if self.isInterruptionRequested() or time.monotonic() > deadline:
                    proc.kill()
                    proc.wait()
                    return False
                self.msleep(50)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        return proc.returncode == 0

    @staticmethod
    def _cleanup(path: str | None):
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass
