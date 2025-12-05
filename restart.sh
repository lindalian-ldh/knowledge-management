#!/bin/bash
PORT=8501
PID=$(lsof -t -i :$PORT)
if [ ! -z "$PID" ]; then
  echo "Killing existing Streamlit on port $PORT (PID: $PID)"
  kill -9 $PID
fi
streamlit run main.py --server.port $PORT
