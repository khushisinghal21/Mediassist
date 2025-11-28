#!/bin/bash
# Script to kill process using a specific port

PORT=${1:-8000}

echo "🔍 Checking for processes on port $PORT..."

# Find process using the port
PID=$(lsof -ti:$PORT 2>/dev/null)

if [ -z "$PID" ]; then
    echo "✅ No process found on port $PORT"
    exit 0
fi

echo "📌 Found process(es) on port $PORT:"
lsof -i:$PORT

echo ""
read -p "⚠️  Kill process(es) with PID(s): $PID? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🛑 Killing process(es)..."
    kill -9 $PID 2>/dev/null
    sleep 1
    
    # Verify it's killed
    if lsof -ti:$PORT >/dev/null 2>&1; then
        echo "❌ Failed to kill process. Trying force kill..."
        kill -9 $PID 2>/dev/null
    else
        echo "✅ Port $PORT is now free!"
    fi
else
    echo "❌ Cancelled. Port $PORT is still in use."
fi

