#!/bin/bash

# Wine Inventory Management System - Start Script

echo "🍷 Starting Wine Inventory Management System..."
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3 first."
    exit 1
fi

# Check if pip is installed
if ! command -v pip3 &> /dev/null; then
    echo "❌ pip3 is not installed. Please install pip3 first."
    exit 1
fi

# Install requirements if needed
echo "📦 Checking dependencies..."
pip3 install -q -r requirements.txt

# Start the application
echo ""
echo "✅ Starting server..."
echo "🌐 Open your browser at: http://localhost:5000"
echo "📝 Press Ctrl+C to stop the server"
echo ""

python3 app.py

