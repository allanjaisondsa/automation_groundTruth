#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "=== Initializing Setup for Annotation Automation Service ==="

# 1. Create a virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment 'venv'..."
    python3 -m venv venv
else
    echo "Virtual environment already exists."
fi

# 2. Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# 3. Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# 4. Install dependencies
echo "Installing requirements from requirements.txt..."
pip install -r requirements.txt

# 5. Install Playwright browser binaries
echo "Installing Playwright Chromium browser binaries..."
python -m playwright install chromium

# 6. Copy env file if not exists
if [ ! -f ".env" ]; then
    echo "Creating .env configuration file from template..."
    cp .env.example .env
fi

echo "=== Setup Completed Successfully! ==="
echo "To activate the environment, run: source venv/bin/activate"
echo "To start the automation service, run: python main.py"
