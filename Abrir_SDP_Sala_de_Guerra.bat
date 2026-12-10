@echo off
cd /d "%~dp0"
python sdp_desktop.py
if errorlevel 1 pause
