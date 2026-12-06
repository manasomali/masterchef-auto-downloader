@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo == MasterChef Auto Downloader - instalacao ==

where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente Python...
    %PY% -m venv .venv || (echo ERRO: instale o Python 3.10+ em python.org & pause & exit /b 1)
)
echo Instalando/atualizando dependencias (yt-dlp etc.)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt || (echo ERRO na instalacao & pause & exit /b 1)

where ffmpeg >nul 2>nul || echo AVISO: ffmpeg nao encontrado. Instale com:  winget install Gyan.FFmpeg
where node >nul 2>nul || where deno >nul 2>nul || echo AVISO: instale Node.js ou Deno - o YouTube exige um runtime JavaScript.

echo.
choice /C SN /M "Criar atalho na area de trabalho"
if errorlevel 2 goto sem_atalho
".venv\Scripts\python.exe" masterchef.pyw --criar-atalho
:sem_atalho

echo.
echo Pronto! Abra o programa pelo atalho na area de trabalho ou com "iniciar.bat".
pause
