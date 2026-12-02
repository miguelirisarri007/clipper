@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Criando o instalador do Clipado
echo ================================================================
echo   Criando o Clipado_Instalador.exe  (leva uns 10-20 minutos)
echo   Pode deixar rodando. So precisa fazer isso UMA vez.
echo ================================================================
echo.

set "PY="
py -3.12 -c "1" >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.11 -c "1" >nul 2>nul && set "PY=py -3.11"
if not defined PY py -3 -c "1" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "1" >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python nao encontrado. Instalando o Python 3.12...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo Feche esta janela e de dois cliques neste arquivo de novo.
  pause & exit /b
)

echo [1/6] Preparando ambiente...
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
if errorlevel 1 goto :erro
.venv\Scripts\python.exe -m pip install --upgrade pip >nul

echo [2/6] Instalando bibliotecas...
.venv\Scripts\python.exe -m pip install -U -r requirements.txt pyinstaller
if errorlevel 1 goto :erro

echo [3/6] Baixando FFmpeg, Deno e Inno Setup (se faltar)...
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
where ffmpeg >nul 2>nul || winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
where deno >nul 2>nul || winget install -e --id DenoLand.Deno --accept-source-agreements --accept-package-agreements
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  winget install -e --id JRSoftware.InnoSetup --accept-source-agreements --accept-package-agreements
  if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
  if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
)

echo [4/6] Montando o programa...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
.venv\Scripts\python.exe -m PyInstaller --noconfirm --windowed --name Clipado --icon icon.ico ^
  --add-data "ui;ui" ^
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all yt_dlp ^
  --collect-all chat_downloader --collect-all tokenizers --collect-all webview --collect-all av --collect-all onnxruntime main.py
if errorlevel 1 goto :erro

echo [5/6] Copiando FFmpeg e Deno para dentro do app...
mkdir "dist\Clipado\bin" 2>nul
call :copiar ffmpeg.exe
call :copiar ffprobe.exe
call :copiar deno.exe
if not exist "dist\Clipado\bin\ffmpeg.exe" (
  echo ATENCAO: nao achei o ffmpeg.exe. Feche, abra de novo este arquivo e tente outra vez.
  goto :erro
)

echo [6/6] Gerando o instalador...
if defined ISCC (
  "%ISCC%" /Q instalador.iss
  if errorlevel 1 goto :zip
  echo.
  echo ================================================================
  echo   PRONTO!  instalador\Clipado_Instalador.exe
  echo   De dois cliques nele para instalar (cria atalho na area de trabalho^).
  echo ================================================================
  explorer /select,"%CD%\instalador\Clipado_Instalador.exe"
  pause & exit /b
)
:zip
echo Inno Setup indisponivel: gerando versao portatil zipada...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Clipado' -DestinationPath 'Clipado_Portatil.zip' -Force"
echo PRONTO: Clipado_Portatil.zip  (extraia e abra Clipado.exe)
explorer /select,"%CD%\Clipado_Portatil.zip"
pause & exit /b

:copiar
set "ACHOU="
for /f "delims=" %%F in ('where %~n1 2^>nul') do if not defined ACHOU set "ACHOU=%%F"
if not defined ACHOU for /r "%LOCALAPPDATA%\Microsoft\WinGet\Packages" %%F in (%1) do if exist "%%F" if not defined ACHOU set "ACHOU=%%F"
if defined ACHOU copy /y "%ACHOU%" "dist\Clipado\bin\%1" >nul
exit /b

:erro
echo.
echo Algo deu errado. Tire um print desta janela e me mande.
pause
