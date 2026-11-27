@echo off
title Heli Platform - Python Backend Server (FastAPI + Socket.IO)
echo ==============================================================================
echo   HELI PLATFORM - KHOI CHAY PYTHON BACKEND SERVER (VKU DACS4)
echo   FastAPI + Uvicorn + Python-Socket.IO + Google Gemini AI
echo ==============================================================================
cd /d "%~dp0"
python -m server.main
pause
