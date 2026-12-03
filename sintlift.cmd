@echo off
rem sintlift launcher: works from any directory
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
python -m sintlift %*
