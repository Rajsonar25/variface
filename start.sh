#!/bin/bash
# Quick Start Script for Deepfake Detection System (Linux/Mac)
# This script automatically sets up and runs the system

echo ""
echo "========================================================"
echo " DEEPFAKE DETECTION SYSTEM - QUICK START"
echo "========================================================"
echo ""

# Check Python installation
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python3 is not installed"
    echo "Please install Python from https://www.python.org/downloads/"
    exit 1
fi

echo "[1/4] Checking Python installation..."
python3 --version
echo ""

# Install dependencies
echo "[2/4] Installing dependencies..."
pip3 install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies"
    echo "Try: pip3 install -r requirements.txt"
    exit 1
fi
echo "Dependencies installed successfully!"
echo ""

# Create necessary directories
echo "[3/4] Creating project directories..."
mkdir -p data/raw/real
mkdir -p data/raw/fake
mkdir -p uploads
mkdir -p logs
echo "Directories created!"
echo ""

# Make script executable
chmod +x start.sh

# Start the API server
echo "[4/4] Starting API server..."
echo ""
echo "========================================================"
echo " API Server is starting..."
echo " "
echo " Once running, open your browser and go to:"
echo " http://localhost:8000"
echo ""
echo " API Documentation: http://localhost:8000/docs"
echo ""
echo " Press Ctrl+C to stop the server"
echo "========================================================"
echo ""

python3 -m api.main
