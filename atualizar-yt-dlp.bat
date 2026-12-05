@echo off
rem O YouTube muda com frequencia; se os downloads pararem de funcionar, rode este arquivo.
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install --upgrade "yt-dlp[default]"
pause
