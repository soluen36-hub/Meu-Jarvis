@echo off
rem ==========================================================
rem  J.A.R.V.I.S. 5.0 - instalador portatil (Windows)
rem  1) cria ou ativa a .venv  2) instala o requirements.txt
rem  3) pergunta se quer baixar uma IA local leve (.gguf) para conversar offline
rem  4) cria atalhos (Area de Trabalho e Menu Iniciar) com o logo
rem  5) abre o Jarvis sem terminal (pythonw.exe)
rem  Pode ser rodado de novo a qualquer momento.
rem  Automatico (sem perguntas):  instalador_windows.bat sem-ia  ^|  ia-1  ^|  ia-2  ^|  ia-3
rem ==========================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Jarvis 5.0 - Instalador

set "PY_ALVO=3.14.8"
set "VENV=%~dp0.venv"
set "VPY=%VENV%\Scripts\python.exe"
set "VPYW=%VENV%\Scripts\pythonw.exe"

if not exist "%~dp0jarvis_gui.py" (
    echo [ERRO] jarvis_gui.py nao esta nesta pasta. Extraia o ZIP inteiro antes de instalar.
    pause
    exit /b 1
)
if not exist "%~dp0requirements.txt" (
    echo [ERRO] requirements.txt nao esta nesta pasta. Extraia o ZIP inteiro antes de instalar.
    pause
    exit /b 1
)

rem --- .venv ja existe e funciona? ---
if exist "%VPY%" (
    "%VPY%" -c "import sys" >nul 2>&1
    if errorlevel 1 (
        echo A pasta .venv esta quebrada. Recriando...
        rmdir /s /q "%VENV%"
    )
)
if exist "%VPY%" goto :ativar

rem --- 1) procurar o Python ---
set "PYEXE="
py -3.14 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PYEXE=py -3.14"
if not defined PYEXE (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE goto :sem_python

set "PYVER="
for /f "delims=" %%v in ('%PYEXE% -c "import platform;print(platform.python_version())"') do set "PYVER=%%v"

%PYEXE% -c "import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>&1
if errorlevel 1 goto :sem_python

if "%PYVER%"=="%PY_ALVO%" (
    echo Python %PYVER% encontrado.
) else (
    echo [AVISO] Encontrei o Python %PYVER% ^(o recomendado e o %PY_ALVO%^). Vou usar mesmo assim.
)

echo Criando o ambiente virtual .venv ...
%PYEXE% -m venv "%VENV%"
if errorlevel 1 (
    echo [ERRO] Nao consegui criar o .venv.
    pause
    exit /b 1
)

rem --- 2) ativar a .venv e instalar o requirements.txt ---
:ativar
call "%VENV%\Scripts\activate.bat"
echo Instalando as dependencias ^(requirements.txt^)...
python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao instalar as dependencias. Verifique a internet.
    echo Se a mensagem citar PySide6 sem versao compativel, apague a pasta .venv
    echo e rode de novo com um Python mais antigo ^(ex.: 3.13^).
    pause
    exit /b 1
)

rem --- 3) IA local (opcional) ---
set "IA_MODELO="
if /i "%~1"=="sem-ia" goto :pular_ia
if /i "%~1"=="ia-1" set "IA_MODELO=qwen2.5-3b"
if /i "%~1"=="ia-2" set "IA_MODELO=qwen2.5-1.5b"
if /i "%~1"=="ia-3" set "IA_MODELO=gemma-3-4b"
if defined IA_MODELO goto :baixar_ia
dir /b "%~dp0models\*.gguf" >nul 2>&1
if not errorlevel 1 (
    echo Ja existe um modelo de IA local na pasta models. Pulando esta etapa.
    goto :pular_ia
)
echo.
echo ==========================================================
echo  INTELIGENCIA ARTIFICIAL LOCAL ^(opcional, funciona offline^)
echo  Com um modelo leve o Jarvis ja sai conversando, ajudando a
echo  programar e respondendo sem internet e sem enviar nada a ninguem.
echo.
echo   [1] Qwen2.5-3B-Instruct   ~2,1 GB  recomendado ^(PC comum, ~4 GB de RAM livre^)
echo   [2] Qwen2.5-1.5B-Instruct ~1,1 GB  ultra leve ^(PC fraco^)
echo   [3] Gemma-3-4B            ~2,5 GB  conversa muito boa, mais pesado
echo   [N] Nao agora ^(instala normalmente; baixe depois pela Central Stark^)
echo ==========================================================
choice /c 123N /n /m "Escolha [1/2/3/N]: "
if errorlevel 4 goto :pular_ia
if errorlevel 3 set "IA_MODELO=gemma-3-4b"
if errorlevel 2 if not defined IA_MODELO set "IA_MODELO=qwen2.5-1.5b"
if errorlevel 1 if not defined IA_MODELO set "IA_MODELO=qwen2.5-3b"

:baixar_ia
python "%~dp0scripts\instalar_ia_local.py" --modelo %IA_MODELO%
if errorlevel 2 (
    echo [AVISO] O modelo foi baixado, mas o motor local nao instalou. Veja as dicas acima.
    echo         O Jarvis funciona normalmente; use o modo Online ou instale o motor depois.
) else if errorlevel 1 (
    echo [AVISO] Nao consegui baixar o modelo agora. Tente depois pela Central Stark ^(aba Inteligencia Artificial^).
)
:pular_ia

rem --- 4) atalhos com o logo ---
echo Criando os atalhos ^(Area de Trabalho e Menu Iniciar^)...
python "%~dp0scripts\criar_atalhos.py"
if errorlevel 1 echo [AVISO] Nao consegui criar os atalhos. O Jarvis funciona mesmo assim.

rem --- 5) abrir o Jarvis sem terminal ---
echo.
echo Pronto! Abrindo o Jarvis...
if not exist "%VPYW%" set "VPYW=%VPY%"
start "" "%VPYW%" "%~dp0jarvis_gui.py"
timeout /t 3 >nul
exit /b 0

:sem_python
echo.
echo Python nao encontrado ^(ou e anterior ao 3.10^). Recomendado: %PY_ALVO%.
where winget >nul 2>&1
if errorlevel 1 goto :baixar
choice /c SN /n /m "Instalar o Python %PY_ALVO% agora pelo winget? [S/N] "
if errorlevel 2 goto :baixar
winget install --id Python.Python.3.14 --version %PY_ALVO% -e --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto :baixar
echo.
echo Python instalado. FECHE esta janela e abra o instalador_windows.bat de novo.
pause
exit /b 0

:baixar
echo Baixe o Python em https://www.python.org/downloads/ marcando "Add python.exe to PATH"
echo e depois rode este arquivo de novo.
start "" https://www.python.org/downloads/
pause
exit /b 1
