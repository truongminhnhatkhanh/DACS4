@echo off
title HELI Server Manager - TCP Control Center (Port 9000)
echo ==============================================================================
echo   HELI DESKTOP SERVER MANAGER - GIAO THUC TCP (HELI-TCP/1.0)
echo   Chay tren May 1 (Server) - Xem IP LAN tren giao dien de May 2 ket noi
echo ==============================================================================
cd /d "%~dp0"
python -m desktop.server_app
pause
