@echo off
py -3 -I "%~dp0connector.py" install
if errorlevel 1 pause
