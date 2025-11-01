#!/bin/bash
# Startup script for Intelligent Incident Manager

set -e

echo "Starting Intelligent Incident Manager..."

# Check if .env file exists
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp env.example .env
    echo "Please update .env file with your configuration before running again."
    exit 1
fi

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Run database migrations (if using Alembic)
# echo "Running database migrations..."
# alembic upgrade head

# Start the MCP server in background
echo "Starting MCP server..."
python mcp_server.py &
MCP_PID=$!

# Wait a moment for MCP server to start
sleep 5

# Start the main application
echo "Starting main application..."
python main.py &
MAIN_PID=$!

# Function to handle shutdown
cleanup() {
    echo "Shutting down services..."
    kill $MCP_PID 2>/dev/null || true
    kill $MAIN_PID 2>/dev/null || true
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Wait for processes
wait $MAIN_PID
