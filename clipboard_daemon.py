import time
import subprocess
from database import save_clipboard

def get_clipboard_text():
    try:
        result = subprocess.run(
            ['xclip', '-selection', 'clipboard', '-o'],
            capture_output=True, text=True
        )
        return result.stdout.strip()
    except Exception:
        return None

last_text = ""

while True:
    text = get_clipboard_text()
    if text and text != last_text:
        last_text = text
        print("New clipboard text:", text)
        save_clipboard("text", text)
    time.sleep(1)
