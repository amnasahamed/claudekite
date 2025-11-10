#!/bin/bash
# Installation script for ClaudeKite on macOS

set -e

echo "=================================="
echo "ClaudeKite Installation Script"
echo "=================================="
echo ""

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    echo "Warning: This script is optimized for macOS."
    echo "Some features may not work on other platforms."
    echo ""
fi

# Check Python version
echo "Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
REQUIRED_VERSION="3.11"

if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 11) else 1)" 2>/dev/null; then
    echo "Error: Python 3.11+ is required. Current version: $PYTHON_VERSION"
    echo "Please install Python 3.11 or higher from https://python.org"
    exit 1
fi

echo "✓ Python $PYTHON_VERSION found"
echo ""

# Check if Poetry is installed
echo "Checking for Poetry..."
if ! command -v poetry &> /dev/null; then
    echo "Poetry not found. Installing Poetry..."
    curl -sSL https://install.python-poetry.org | python3 -
    export PATH="$HOME/.local/bin:$PATH"
    echo "✓ Poetry installed"
else
    echo "✓ Poetry found"
fi
echo ""

# Install dependencies
echo "Installing dependencies..."
poetry install

echo "✓ Dependencies installed"
echo ""

# Create data directories
echo "Creating data directories..."
mkdir -p data/{logs,db,backups}
mkdir -p config/baskets
echo "✓ Data directories created"
echo ""

# Setup environment file
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created"
    echo ""
    echo "⚠️  IMPORTANT: Please edit .env and add your Zerodha API credentials!"
    echo ""
else
    echo "✓ .env file already exists"
    echo ""
fi

# Initialize database (if using migrations)
# echo "Initializing database..."
# poetry run alembic upgrade head
# echo "✓ Database initialized"
# echo ""

echo "=================================="
echo "Installation Complete! 🎉"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Edit .env file with your Zerodha credentials"
echo "2. Run setup wizard: poetry run claudekite config --setup"
echo "3. Start the system: poetry run claudekite start"
echo ""
echo "For more information, see README.md"
echo ""
