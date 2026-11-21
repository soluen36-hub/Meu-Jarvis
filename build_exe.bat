@echo off
rem ==========================================================
rem  J.A.R.V.I.S. 5.0 - gera o Jarvis.exe (PyInstaller, pasta dist\Jarvis) COM a IA local embutida
rem  Passos: .venv-build ^(+ llama-cpp-python OBRIGATORIO^) -^> PyInstaller -^> confere as DLLs do llama.cpp.
rem  O llama-cpp-python entra SO por roda pre-compilada oficial ^(sem compilador C++, sem travar^).
rem  Se nao houver roda para o seu Python, o script PARA com uma mensagem clara.
rem  Depois, para o Setup.exe: abra installer\Jarvis.iss no Inno Setup e clique em Compilar.
rem  Uso: build_exe.bat      ^(pode ser rodado de novo a qualquer momento^)
rem ==========================================================
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Jarvis 5.0 - Gerar .exe

set "VENV=%~dp0.venv-build"
set "VPY=%VENV%\Scripts\python.exe"
set "INDICE_LLAMA=https://abetlen.github.io/llama-cpp-python/whl/cpu"

if not exist "%~dp0jarvis_gui.py" (
    echo [ERRO] Rode este arquivo dentro da pasta do Jarvis ^(onde esta o jarvis_gui.py^).
    goto :falha
)

rem --- arquivos antigos misturados? (o .exe sairia sem o motor local) ---
findstr /c:"--verificar-ia" "%~dp0jarvis_gui.py" >nul 2>&1
if errorlevel 1 (
    echo [ERRO] O jarvis_gui.py desta pasta e uma versao ANTIGA ^(sem o suporte ao motor local embutido^).
    echo        Extraia o Jarvis-v5.0.zip mais recente por inteiro ^(sobrescrevendo tudo^) e rode de novo.
    goto :falha
)
findstr /c:"llama_erro" "%~dp0jarvis\ia\conversa.py" >nul 2>&1
if errorlevel 1 (
    echo [ERRO] A pasta jarvis\ia esta desatualizada. Extraia o Jarvis-v5.0.zip mais recente por inteiro e rode de novo.
    goto :falha
)

rem --- ambiente virtual: prefere Python 3.12 / 3.11 / 3.13 ^(tem roda pronta do llama-cpp-python^) ---
if exist "%VPY%" (
    "%VPY%" -c "import sys" >nul 2>&1
    if errorlevel 1 rmdir /s /q "%VENV%"
)
if not exist "%VPY%" (
    set "PYEXE="
    for %%V in (3.12 3.11 3.13) do (
        if not defined PYEXE (
            py -%%V -c "import sys" >nul 2>&1
            if not errorlevel 1 set "PYEXE=py -%%V"
        )
    )
    if not defined PYEXE (
        py -3 -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PYEXE=py -3"
    )
    if not defined PYEXE (
        python -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PYEXE=python"
    )
    if not defined PYEXE (
        echo [ERRO] Python nao encontrado. Instale o Python 3.12 ^(python.org^) e tente de novo.
        goto :falha
    )
    echo Criando o ambiente virtual .venv-build com !PYEXE! ...
    !PYEXE! -m venv "%VENV%"
    if errorlevel 1 (
        echo [ERRO] Nao consegui criar a .venv-build.
        goto :falha
    )
)
call "%VENV%\Scripts\activate.bat"
for /f "delims=" %%v in ('python -c "import platform;print(platform.python_version())"') do echo Python do build: %%v

echo Instalando dependencias e o PyInstaller...
python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt" pyinstaller
if errorlevel 1 (
    echo [ERRO] Falha ao instalar as dependencias.
    goto :falha
)

rem --- llama-cpp-python OBRIGATORIO: so roda pre-compilada ^(nunca compila^) ---
echo Instalando o llama-cpp-python ^(roda pre-compilada^)...
python -m pip install --only-binary=:all: --upgrade llama-cpp-python --extra-index-url %INDICE_LLAMA%
if errorlevel 1 (
    echo.
    echo [ERRO] Nao ha roda pre-compilada do llama-cpp-python para este Python.
    echo        O .exe NAO sera gerado sem a IA local. O que fazer:
    echo          - apague a pasta .venv-build e rode de novo com o Python 3.12 ou 3.11 instalado;
    echo          - ou instale o Visual Studio Build Tools ^(C++^) e CMake e rode na .venv-build:
    echo              python -m pip install llama-cpp-python
    goto :falha
)
python -c "import llama_cpp; print('llama-cpp-python', llama_cpp.__version__, 'carregou OK')"
if errorlevel 1 (
    echo [ERRO] O llama-cpp-python foi instalado, mas nao carrega neste Windows.
    echo        Instale o "Microsoft Visual C++ Redistributable" ^(x64^) e tente de novo.
    goto :falha
)

rem --- arquivos opcionais de personalizacao ^(so se existirem^) ---
set "EXTRA_DADOS="
for %%F in (reator.webp reator.png fundo.png fundo_animado.gif) do (
    if exist "%~dp0%%F" set "EXTRA_DADOS=!EXTRA_DADOS! --add-data %%F;."
)

del "%~dp0dist\Jarvis\BUILD_LLAMA_OK.txt" >nul 2>&1
echo.
echo Gerando o executavel ^(leva alguns minutos^)...
python -m PyInstaller --noconfirm --clean --onedir --windowed --name Jarvis ^
    --icon "%~dp0logo.ico" ^
    --add-data "logo.png;." --add-data "logo.ico;." ^
    --collect-submodules jarvis ^
    --collect-submodules pyttsx3 --collect-all speech_recognition --collect-all sounddevice ^
    --hidden-import llama_cpp --collect-all llama_cpp ^
    --exclude-module tkinter ^
    !EXTRA_DADOS! ^
    jarvis_gui.py
if errorlevel 1 (
    echo [ERRO] O PyInstaller falhou. Veja as mensagens acima.
    goto :falha
)

rem --- confere se as DLLs do llama.cpp realmente entraram no bundle ---
set "ACHOU="
for /f "delims=" %%A in ('dir /s /b "%~dp0dist\Jarvis\llama*.dll" "%~dp0dist\Jarvis\ggml*.dll" 2^>nul') do set "ACHOU=%%A"
if not defined ACHOU (
    echo [ERRO] As DLLs do llama.cpp ^(llama.dll / ggml*.dll^) NAO foram para dist\Jarvis.
    goto :falha
)
echo DLLs do llama.cpp encontradas no bundle.

rem --- teste real: o proprio .exe precisa conseguir carregar o llama_cpp ---
del "%LOCALAPPDATA%\Jarvis\verificar_ia.txt" >nul 2>&1
start /wait "" "%~dp0dist\Jarvis\Jarvis.exe" --verificar-ia
if errorlevel 1 (
    echo [ERRO] O Jarvis.exe gerado nao conseguiu carregar o llama_cpp. Motivo:
    if exist "%LOCALAPPDATA%\Jarvis\verificar_ia.txt" type "%LOCALAPPDATA%\Jarvis\verificar_ia.txt"
    echo        ^(se falar de DLL, instale o Microsoft Visual C++ Redistributable x64^)
    goto :falha
)
if not exist "%LOCALAPPDATA%\Jarvis\verificar_ia.txt" (
    echo [ERRO] O teste do .exe nao deixou resultado: o executavel nao rodou o --verificar-ia.
    goto :falha
)
type "%LOCALAPPDATA%\Jarvis\verificar_ia.txt"
rem selo exigido pelo installer\Jarvis.iss: so compila o Setup se o motor foi validado
>"%~dp0dist\Jarvis\BUILD_LLAMA_OK.txt" echo motor local validado em %DATE% %TIME%

echo.
echo ==========================================================
echo  Pronto: dist\Jarvis\Jarvis.exe
echo  IA local ^(llama-cpp-python^) ja vem embutida: nao precisa instalar nada depois.
echo  Falta so um modelo .gguf ^(Central Stark ^> Inteligencia Artificial ^> Baixar Modelo^).
echo  Dados do usuario ^(config, comandos, models\^) ficam em %%LOCALAPPDATA%%\Jarvis
echo  Para gerar o instalador: abra installer\Jarvis.iss no Inno Setup e compile.
echo ==========================================================
pause
exit /b 0

:falha
echo.
pause
exit /b 1
