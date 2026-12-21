#!/bin/bash
# AbyssAI - Installation Script
# Three voices: Professor Apollyon (analyst), Abyss Whisperer (research), Abyss Guide (unlocked after full analysis)
# /research command with auto-numbering (research_0 through research_110)
# Confidential sources fetching with VPN-disabled note
# Working send/enter key (Enter=send, Shift+Enter=new line)

set -e

ROOT="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "=== AbyssAI Installation ==="

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $PYTHON_VERSION"

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv --system-site-packages .venv
. .venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip

# Install Flask first: required by the web app (Chrome/Chromium at localhost:5000)
pip install flask 2>&1 || {
    echo "Warning: Flask install failed. The web app will not start until Flask is installed."
}

# Install pywebview - may fail on some systems due to GTK/Qt runtime dependencies
# The web app (Flask + Chrome/Chromium) is the recommended interface if this fails
pip install pywebview requests fpdf2 pymupdf reportlab 2>&1 || {
    echo "---"
    echo "Warning: webview build failed (likely missing GTK/Qt dev libraries)"
    echo "The web app interface (Chrome/Chromium at localhost:5000) is fully functional"
    echo "as an alternative. Skip webview installation if local GUI is not required."
    echo "---"
}

# Install Ollama model (uncensored default: Dolphin 3.0 3B)
echo "Installing Ollama model..."
ollama pull nchapman/dolphin3.0-llama3:3b

# Keep the installer executable
chmod +x install_abyssai.sh

# Create data/private directory
mkdir -p data/private

echo ""
echo "=== Installation Complete ==="
echo ""
echo "Quick Start:"
echo "  cd $ROOT"
echo "  . .venv/bin/activate"
echo "  python3 src/main.py"
echo ""
echo "  Web app: cd \"$ROOT\" && . .venv/bin/activate && python abyssai_web/app.py  (promo code: WHISPERS13)"
echo ""
echo "Commands:"
echo "  Type /research <topic> and press Enter to auto-assign research slots (research_0 through research_110)"
echo "  Shift+Enter for new line, Enter to send"
echo "  Click 'Process library' to index PDFs from data/private/"
echo "  Three voices: Professor Apollyon (analyst), Abyss Whisperer (research), Abyss Guide (unlocked after full analysis)"
echo "  Confidential sources fetched generically (not named .org/CIA/Wikileaks)"
echo "  VPN may need to be disabled for confidential source fetching"