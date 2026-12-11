"""Server-side beep. Isolated so it can be replaced (e.g. by a GPIO buzzer) without other changes."""
import sys
import threading


class SoundPlayer:
    def beep(self):
        """Play a short beep without blocking. Returns True if a sound was attempted."""
        threading.Thread(target=self._play, daemon=True).start()
        return True

    def _play(self):
        try:
            import winsound  # Windows only
            winsound.Beep(1000, 300)
        except ImportError:
            sys.stdout.write("\a")  # terminal bell on Linux/macOS (may be silent on some systems)
            sys.stdout.flush()