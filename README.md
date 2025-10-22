# Ubuntu Clipboard Manager

A lightweight clipboard manager for Ubuntu, inspired by Windows clipboard behavior.  
Supports text and image clipboard history, pinned items, and a global hotkey.

---

## Features

- Stores clipboard history (text and images)
- Pin important items
- Global hotkey (Ctrl + Super + V) to show history
- Auto-start on system boot
- Windows 11-style interface

---

## Installation

### Using `.deb` package (Recommended)
1. Download the latest release `.deb` file from GitHub.  
2. Install it:
```bash
sudo dpkg -i ubuntu-clipboard-manager.deb
sudo apt-get install -f    # to resolve dependencies if needed