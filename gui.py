import gi
import subprocess
import threading
import time
import os
import io
import sqlite3
from datetime import datetime

from pynput import keyboard
from PIL import Image

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, GLib, Gdk, Gio, GdkPixbuf # Gio is needed for GFile/Gdk.Texture loading

# --- Configuration & Database Setup ---
# Directory to store captured images
IMAGE_DIR = os.path.expanduser("~/.local/share/ubuntu_clipboard_images/")
os.makedirs(IMAGE_DIR, exist_ok=True) 

DB_FILE = "clipboard.db"

# Database Initialization
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS clipboard_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        content TEXT,
        timestamp TEXT
    )
    """)
    conn.commit()
    conn.close()

def get_history_data():
    """Fetches history from the database (type, content, timestamp)."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT type, content, timestamp FROM clipboard_history ORDER BY id DESC LIMIT 50")
    rows = c.fetchall()
    conn.close()
    return rows

def get_latest_clipboard_data():
    """Fetches the type and content of the very last entry in the DB."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT type, content FROM clipboard_history ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    return row if row else (None, None)


def save_clipboard_data(content_type, content):
    """Saves clipboard content to the database."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO clipboard_history (type, content, timestamp) VALUES (?, ?, ?)",
        (content_type, content, timestamp)
    )
    conn.commit()
    conn.close()

def clear_non_pinned_history(pinned_contents):
    """Clears all history that is NOT in the pinned_contents list."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    placeholders = ','.join('?' for _ in pinned_contents)
    
    if placeholders:
        c.execute(f"DELETE FROM clipboard_history WHERE content NOT IN ({placeholders})", pinned_contents)
        conn.commit()
        
        for file_path in os.listdir(IMAGE_DIR):
             full_path = os.path.join(IMAGE_DIR, file_path)
             if full_path not in pinned_contents and full_path.endswith('.png'):
                 try:
                     os.remove(full_path)
                 except OSError:
                     pass
    else:
        c.execute("DELETE FROM clipboard_history")
        conn.commit()
        for file_path in os.listdir(IMAGE_DIR):
             full_path = os.path.join(IMAGE_DIR, file_path)
             if full_path.endswith('.png'):
                 try:
                     os.remove(full_path)
                 except OSError:
                     pass

    conn.close()

# ---------- Clipboard Functions ----------
def get_clipboard_content():
    """Checks for both text and image content on the clipboard."""
    
    # 1. Check for Text (plain text)
    try:
        result = subprocess.run(
            ['xclip', '-selection', 'clipboard', '-o'],
            capture_output=True, text=True, timeout=0.1, check=True
        )
        text = result.stdout.strip()
        if text:
            return "text", text
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        pass

    # 2. Check for Image (PNG format)
    try:
        result = subprocess.run(
            ['xclip', '-selection', 'clipboard', '-t', 'image/png', '-o'],
            capture_output=True, timeout=0.1, check=True
        )
        if result.stdout:
            image_data = result.stdout
            
            # Use PIL to open and save the image
            image = Image.open(io.BytesIO(image_data))
            
            filename = f"image_{int(time.time() * 1000)}.png"
            filepath = os.path.join(IMAGE_DIR, filename)
            
            image.save(filepath)
            return "image", filepath
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError, IOError):
        pass 
        
    return None, None 

def set_clipboard_text(text):
    subprocess.run(['xclip', '-selection', 'clipboard'], input=text.encode())

def set_clipboard_image(filepath):
    """Sets an image file to the clipboard."""
    try:
        subprocess.run(
            ['xclip', '-selection', 'clipboard', '-t', 'image/png', '-i', filepath],
            check=True
        )
    except subprocess.CalledProcessError as e:
        print(f"Error setting image to clipboard: {e}")

# ---------- Helper ----------
def clear_box(box):
    child = box.get_first_child()
    while child:
        next_child = child.get_next_sibling()
        box.remove(child)
        child = next_child

# ---------- Custom Card Widget (Windows 11 Style) ----------
class ClipboardCard(Gtk.Box):
    def __init__(self, item_type, content, timestamp, is_pinned, parent_window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.item_type = item_type
        self.content = content
        self.parent_window = parent_window
        self.is_pinned = is_pinned

        self.add_css_class("clipboard-card")
        
        # --- Top Box for Pin/Copy actions ---
        action_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        action_box.set_halign(Gtk.Align.END)
        action_box.set_valign(Gtk.Align.CENTER) 

        # Pin/Unpin Button
        pin_label = "📌 Pin" if not self.is_pinned else "✅ Unpin"
        pin_button = Gtk.Button.new_with_label(pin_label)
        pin_button.connect("clicked", self.on_pin_clicked)
        pin_button.add_css_class("action-button")
        
        # Copy Button
        copy_button = Gtk.Button.new_with_label("📋 Copy")
        copy_button.connect("clicked", self.on_copy_clicked)
        copy_button.add_css_class("action-button")

        action_box.append(pin_button)
        action_box.append(copy_button)
        
        self.prepend(action_box) 

        # --- Content Area ---
        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        content_box.set_hexpand(True)
        content_box.set_vexpand(True) 
        content_box.set_margin_top(5)
        content_box.set_margin_bottom(5)
        
        if item_type == "text":
            display_text = content.replace('\n', ' ')
            if len(display_text) > 120:
                display_text = display_text[:120].strip() + "..."
                
            label = Gtk.Label(label=display_text, xalign=0)
            label.set_wrap(True)
            label.set_justify(Gtk.Justification.LEFT)
            label.add_css_class("text-preview")
            content_box.append(label)
        
        elif item_type == "image":
            # Display image thumbnail
            try:
                if os.path.exists(content):
                    # Load the GFile from the path
                    gfile = Gio.File.new_for_path(content)
                    
                    # Create the Gdk.Texture (modern GTK 4 method)
                    # Gdk.Texture.new_from_file_at_size() would be ideal but doesn't exist.
                    # Instead, we load the full file and use Gtk.Picture's features for scaling.
                    texture = Gdk.Texture.new_from_file(gfile)
                    
                    # Create the Gtk.Picture and set the texture
                    image_widget = Gtk.Picture.new()
                    image_widget.set_paintable(texture)
                    image_widget.set_size_request(120, 120) # Constrain widget size
                    image_widget.set_can_shrink(True)
                    image_widget.set_content_fit(Gtk.ContentFit.SCALE_DOWN) # Scale image down to fit
                    
                    image_widget.set_halign(Gtk.Align.CENTER)
                    content_box.append(image_widget)
                    label = Gtk.Label(label="🖼️ [Image]", xalign=0)
                    label.add_css_class("image-label")
                    content_box.append(label)
                else:
                    raise FileNotFoundError(f"File not found: {content}")

            except Exception as e:
                # Handle loading error
                print(f"Error loading image file {content}: {e}")
                label = Gtk.Label(label="[Image - Error loading or missing file]", xalign=0)
                content_box.append(label)

        # Timestamp (Subtle, at the bottom)
        time_label = Gtk.Label(label=timestamp, xalign=1)
        time_label.add_css_class("timestamp-label")
        content_box.append(time_label)

        self.append(content_box)

    def on_pin_clicked(self, button):
        self.parent_window.on_pin_clicked(button, self.content)

    def on_copy_clicked(self, button):
        if self.item_type == "text":
            set_clipboard_text(self.content)
        elif self.item_type == "image":
            set_clipboard_image(self.content)
        
        self.parent_window.hide()

# ---------- GUI Window ----------
class ClipboardWindow(Gtk.Window):
    _instance = None

    def __init__(self):
        super().__init__(title="Clipboard History")
        self.set_default_size(350, 450)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_modal(True)
        self.add_css_class("clipboard-window")

        # Outer VBox layout
        vbox_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox_outer.set_margin_top(10)
        vbox_outer.set_margin_bottom(10)
        vbox_outer.set_margin_start(10)
        vbox_outer.set_margin_end(10)
        self.set_child(vbox_outer)

        # Search bar
        self.search_entry = Gtk.SearchEntry() 
        self.search_entry.set_placeholder_text("Search clipboard history...")
        self.search_entry.connect("search-changed", self.on_search_changed)
        vbox_outer.append(self.search_entry)
        
        # Action Buttons (Pin filter, Clear All, Cancel)
        action_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        action_bar.set_margin_top(5)
        
        # Pin Filter Button
        self.pin_filter_button = Gtk.Button.new_with_label("📌 Pin Filter")
        self.pin_filter_button.connect("clicked", self.toggle_pin_filter)
        self.pin_filter_button.add_css_class("filter-button")
        self.is_pin_filter_active = False
        action_bar.append(self.pin_filter_button)

        # Spacer
        action_bar_spacer = Gtk.Box()
        action_bar_spacer.set_hexpand(True)
        action_bar.append(action_bar_spacer)

        # Clear All Button
        clear_all_button = Gtk.Button.new_with_label("Clear All")
        clear_all_button.connect("clicked", self.on_clear_all_clicked)
        clear_all_button.add_css_class("clear-button")
        action_bar.append(clear_all_button)
        
        # Close Button
        cancel_button = Gtk.Button.new_with_label("❌ Close")
        cancel_button.connect("clicked", self.on_close_button_clicked)
        cancel_button.add_css_class("clear-button") 
        action_bar.append(cancel_button) 
        
        vbox_outer.append(action_bar)

        # Scrollable area for clipboard history
        self.scrolled = Gtk.ScrolledWindow()
        self.scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox_outer.append(self.scrolled)

        # History container (inside scroll)
        self.history_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.history_box.set_valign(Gtk.Align.START)
        self.history_box.set_halign(Gtk.Align.FILL)
        self.scrolled.set_child(self.history_box)

        # Internal state
        self.last_clipboard = get_latest_clipboard_data() 
        self.pinned_items = [] 
        self.clipboard_monitor_running = True

        # Load history
        self.load_history()

        # Clipboard monitor thread
        threading.Thread(target=self.update_clipboard_loop, daemon=True).start()

        # Close handler (used when pressing ESC or window close icon)
        self.connect("close-request", self.on_close)

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = ClipboardWindow()
        return cls._instance

    def on_close(self, widget):
        self.hide()
        return True
    
    def on_close_button_clicked(self, button):
        self.hide()
        return True
        
    def show_window(self):
        self.load_history() 
        self.present() 

    def load_history(self):
        GLib.idle_add(self._load_history_main_thread)

    def _load_history_main_thread(self):
        clear_box(self.history_box)
        search_text = self.search_entry.get_text().lower()
        history = get_history_data()

        self.pinned_items = [content for item_type, content, timestamp in history if content in self.pinned_items]

        display_list = []
        for item_type, content, timestamp in history:
            is_pinned = content in self.pinned_items
            
            if self.is_pin_filter_active and not is_pinned:
                continue
                
            if search_text and search_text not in content.lower():
                continue

            display_list.append((item_type, content, timestamp, is_pinned))

        display_list.sort(key=lambda x: x[3], reverse=True) 

        for item_type, content, timestamp, is_pinned in display_list:
            card = ClipboardCard(item_type, content, timestamp, is_pinned, self)
            self.history_box.append(card)

    def on_search_changed(self, entry):
        self.load_history()

    def update_clipboard_loop(self):
        while self.clipboard_monitor_running:
            item_type, content = get_clipboard_content()
            
            current_clipboard = (item_type, content)
            
            if content and current_clipboard != self.last_clipboard:
                
                last_db_item = get_latest_clipboard_data()
                
                # Check 1: If the clipboard content matches the absolute latest DB entry, ignore it.
                if current_clipboard == last_db_item:
                    self.last_clipboard = last_db_item 
                    time.sleep(0.5)
                    continue

                # Check 2: Special handling for duplicate images (different filename, same content/size)
                if item_type == "image" and last_db_item[0] == "image":
                    try:
                        if os.path.exists(content) and os.path.exists(last_db_item[1]):
                            # If file size is the same, it's a duplicate screenshot of the same thing.
                            if os.path.getsize(content) == os.path.getsize(last_db_item[1]):
                                os.remove(content) # Clean up the newly created duplicate file
                                self.last_clipboard = last_db_item # Re-align state
                                time.sleep(0.5)
                                continue
                    except OSError:
                        pass # Continue if file size check fails

                # If all checks pass, save the new content
                self.last_clipboard = current_clipboard 
                save_clipboard_data(item_type, content)
                self.load_history()
                
            time.sleep(0.5)

    def on_pin_clicked(self, button, content):
        if content in self.pinned_items:
            self.pinned_items.remove(content)
            button.set_label("📌 Pin")
        else:
            self.pinned_items.insert(0, content) 
            button.set_label("✅ Unpin")
        self.load_history()

    def toggle_pin_filter(self, button):
        self.is_pin_filter_active = not self.is_pin_filter_active
        if self.is_pin_filter_active:
            button.add_css_class("active-filter")
        else:
            button.remove_css_class("active-filter")
        self.load_history()

    def on_clear_all_clicked(self, button):
        clear_non_pinned_history(self.pinned_items)
        self.load_history()


# ---------- CSS (Windows 11 Dark Mode Style) ----------
style_provider = Gtk.CssProvider()
style_provider.load_from_data(b"""
/* General Window Appearance */
.clipboard-window {
    background-color: #202020; 
    border-radius: 10px; 
    border: 1px solid #404040;
    box-shadow: 0 5px 15px rgba(0,0,0,0.5);
}

/* Clipboard Card Container */
.clipboard-card {
    background-color: #282828; 
    color: #ffffff;
    border-radius: 8px;
    padding: 10px;
    margin-bottom: 5px;
}

.clipboard-card:hover {
    background-color: #353535; 
}

/* Search Entry */
GtkSearchEntry {
    padding: 8px;
    border-radius: 6px;
    background-color: #353535;
    color: #ffffff;
    border: 1px solid #404040;
}
GtkSearchEntry:focus {
    border: 1px solid #0078d4;
}

/* Action Buttons (Copy/Pin) */
.action-button {
    background: transparent;
    border: 1px solid #404040;
    color: #cccccc;
    border-radius: 4px;
    padding: 3px 6px;
    font-size: 0.8em;
}

.action-button:hover {
    background: #404040;
    color: #ffffff;
}

/* Filter/Clear/Close Buttons */
.filter-button, .clear-button {
    background: #282828;
    color: #cccccc;
    border-radius: 4px;
    padding: 5px 10px;
}
.filter-button:hover, .clear-button:hover {
    background: #404040;
}
.active-filter {
    background: #0078d4; /* Windows 11 accent color */
    color: #ffffff;
    font-weight: bold;
}

/* Text & Image Preview */
.text-preview {
    font-size: 1.0em;
    color: #ffffff;
    padding-bottom: 5px;
}
.image-label {
    font-size: 0.9em;
    color: #aaaaaa;
    font-style: italic;
    padding-top: 5px;
}
.timestamp-label {
    font-size: 0.7em;
    color: #888888;
    margin-top: 5px;
}
""")
Gtk.StyleContext.add_provider_for_display(
    Gdk.Display.get_default(),
    style_provider,
    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
)


# ---------- Global Hotkey ----------
def hotkey_listener():
    pressed = set()

    def on_press(key):
        try:
            pressed.add(key)
            # Hotkey: Ctrl + Super (Windows/Command) + V
            if (keyboard.Key.ctrl_l in pressed or keyboard.Key.ctrl_r in pressed) and \
               (keyboard.Key.cmd_l in pressed or keyboard.Key.cmd_r in pressed) and \
               key == keyboard.KeyCode.from_char('v'):
                GLib.idle_add(ClipboardWindow.get_instance().show_window)
        except Exception:
            pass

    def on_release(key):
        pressed.discard(key)

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()


threading.Thread(target=hotkey_listener, daemon=True).start()


# ---------- Run ----------
if __name__ == "__main__":
    # Ensure database is initialized on startup
    init_db()

    win = ClipboardWindow.get_instance()
    print("Clipboard manager running. Use Ctrl + Super + V to show the window.")
    try:
        GLib.MainLoop().run()
    except KeyboardInterrupt:
        win.clipboard_monitor_running = False
        print("Clipboard manager closed.")