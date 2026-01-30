#!/bin/bash
# MD Converter - First Time Setup
# Double-click this file to install dependencies

clear
echo "════════════════════════════════════════"
echo "  MD Converter Setup"
echo "════════════════════════════════════════"
echo ""

cd "$(dirname "$0")"

# Check for Homebrew
echo "Checking Homebrew..."
if ! command -v brew &> /dev/null; then
    echo "Installing Homebrew (this may take a few minutes)..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

    # Add to path for Apple Silicon
    if [[ -f "/opt/homebrew/bin/brew" ]]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
fi
echo "✓ Homebrew OK"

# Install libraries
echo ""
echo "Installing required libraries..."
brew install pango cairo glib 2>/dev/null
echo "✓ Libraries OK"

# Setup Python
echo ""
echo "Setting up Python environment..."
if [[ ! -d "venv" ]]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install --upgrade pip -q
pip install click markdown weasyprint pygments beautifulsoup4 -q
pip install -e . -q
echo "✓ Python OK"

echo ""
echo "════════════════════════════════════════"
echo "  Setup Complete!"
echo "════════════════════════════════════════"
echo ""
echo "You can now use: Apps/MD Converter.app"
echo ""
read -p "Press Enter to close..."
