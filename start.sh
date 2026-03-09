#!/bin/sh

# Name for the screen session
SESSION_NAME="githubsync"

# Determine the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Check if a screen session with this name is already running
if screen -list | grep -q "$SESSION_NAME"; then
    echo "A screen session named $SESSION_NAME is already running. It will be restarted."
    # Terminate the current screen session
    screen -S "$SESSION_NAME" -X quit
    # Short pause to terminate
    sleep 1
else
    echo "A screen session named $SESSION_NAME is not running."
fi

# Start a new screen session and execute the Python script
# -d -m: Starts screen in background (detached)
screen -S "$SESSION_NAME" -d -m

# Switch to the script's directory and start the app
screen -r "$SESSION_NAME" -X stuff "cd $SCRIPT_DIR\n"
screen -r "$SESSION_NAME" -X stuff "python3 app.py\n"

echo "Screen session $SESSION_NAME started and Python script executed in $SCRIPT_DIR."
