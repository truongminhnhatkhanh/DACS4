@echo off
title HELI Desktop Client - Pure TCP Workspace
echo ==============================================================================
echo   HELI DESKTOP CLIENT - KET NOI IP QUA TCP (HELI-TCP/1.0)
echo   Nhap IP LAN cua May 1 (Server) va Cong 9000 de ket noi
echo ==============================================================================
cd /d "%~dp0"
python -m desktop.client_app
pause
