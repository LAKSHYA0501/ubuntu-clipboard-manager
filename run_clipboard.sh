#!/bin/bash
# Make sure errors are visible if something fails
exec > /tmp/clipboard.log 2>&1

# Activate virtual environment
source /home/vanthana/ubuntu_clipboard/venv/bin/activate

# Run your Python GUI
python /home/vanthana/ubuntu_clipboard/gui.py

