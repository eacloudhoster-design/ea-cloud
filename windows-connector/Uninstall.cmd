@echo off
py -3 -I "%~dp0connector.py" remove
if errorlevel 1 pause
