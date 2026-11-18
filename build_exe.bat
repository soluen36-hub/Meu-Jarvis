@echo off
rem ==========================================================
rem  J.A.R.V.I.S. 5.0 - gera o Jarvis.exe (PyInstaller, pasta dist\Jarvis)
rem  Depois, para criar o instalador Setup.exe: abra installer\Jarvis.iss
rem  no Inno Setup (https://jrsoftware.org/isdl.php) e clique em Compilar.
rem  Uso: build_exe.bat      (pode ser rodado de novo a qualquer momento)
rem ==========================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Jarvis 5.0 - Gerar .exe

set "VENV=%~dp0.venv"
set "VPY=%VENV%\Scripts\python.exe"

if not exist "%~dp0jarvis_gui.py" (
    echo [ERRO] Rode este arquivo dentro da pasta do Jarvis ^(onde esta o jarvis_gui.py^).
    pause
    exit /b 1
)

rem --- ambiente virtual ---
if not exist "%VPY%" (
    echo Criando o ambiente virtual .venv ...
    py -3 -m venv "%VENV%" 2>nul || python -m venv "%VENV%"
    if errorlevel 1 (
        echo [ERRO] Nao consegui criar a .venv. Instale o Python 3.10+ ^(python.org^) e tente de novo.
        pause
        exit /b 1
    )
)
call "%VENV%\Scripts\activate.bat"
echo Instalando dependencias e o PyInstaller...
python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt" pyinstaller
if errorlevel 1 (
    echo [ERRO] Falha ao instalar as dependencias.
    pause
    exit /b 1
)

rem --- IA local dentro do .exe: so entra se o llama-cpp-python ja estiver instalado nesta .venv ---
set "EXTRA_LLAMA="
python -c "import llama_cpp" >nul 2>&1
if errorlevel 1 (
    echo [AVISO] llama-cpp-python nao esta instalado: o .exe sera gerado SEM o motor de IA local ^(o modo Online funciona^).
    echo         Para incluir a IA local, rode antes:  python -m pip install --only-binary=:all: -r requirements-local.txt
) else (
    set "EXTRA_LLAMA=--collect-all llama_cpp"
    echo llama-cpp-python encontrado: a IA local sera embutida no .exe.
)

rem --- arquivos opcionais de personalizacao (so se existirem) ---
set "EXTRA_DADOS="
for %%F in (reator.webp reator.png fundo.png fundo_animado.gif) do (
    if exist "%~dp0%%F" set "EXTRA_DADOS=!EXTRA_DADOS! --add-data %%F;."
)

echo.
echo Gerando o executavel ^(leva alguns minutos^)...
setlocal EnableDelayedExpansion
python -m PyInstaller --noconfirm --clean --onedir --windowed --name Jarvis ^
    --icon "%~dp0logo.ico" ^
    --add-data "logo.png;." --add-data "logo.ico;." ^
    --collect-submodules jarvis ^
    --collect-submodules pyttsx3 --collect-all speech_recognition --collect-all sounddevice ^
    --exclude-module tkinter ^
    !EXTRA_DADOS! %EXTRA_LLAMA% ^
    jarvis_gui.py
if errorlevel 1 (
    echo.
    echo [ERRO] O PyInstaller falhou. Veja as mensagens acima.
    pause
    exit /b 1
)
endlocal

echo.
echo ==========================================================
echo  Pronto: dist\Jarvis\Jarvis.exe
echo  Dados do usuario ^(config, comandos, models\^) ficam em %%LOCALAPPDATA%%\Jarvis
echo  Para gerar o instalador: abra installer\Jarvis.iss no Inno Setup e compile.
echo ==========================================================
pause
exit /b 0
