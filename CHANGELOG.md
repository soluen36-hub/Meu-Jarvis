# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
O projeto segue numeração `MAIOR.MENOR`.

## [5.0] - 2026-11-18
### Adicionado
- **Central Stark em 3 abas** (janela maior, mesmo visual escuro/neon): Sistema & Aparência, Interfaces do Núcleo e Inteligência Artificial.
- **4 interfaces do núcleo**, trocadas em tempo real: Simples Reator (padrão), Nanopartículas (Nanites), Coração e Universo,
  com física de mouse, pulso com a voz do Jarvis e qualidade Leve/Normal/Alta (com ajuste automático para ~60 FPS).
- **Modo Projeção**: "Jarvis, projete um coração / ilustre uma estrela / projete o texto OLA" faz as nanopartículas formarem a
  silhueta; objetos desconhecidos são desenhados pela IA (se configurada).
- **IA local integrada** (`llama-cpp-python`, arquivos `.gguf`, sem Ollama) com catálogo (Qwen2.5-3B, Qwen2.5-1.5B,
  Qwen2.5-Coder-3B, Gemma-3-4B), download com barra de progresso e retomada, escolha do modelo ativo, importação de `.gguf`
  e instalação do motor pela própria Central.
- **IA online**: OpenAI, Anthropic e Google Gemini com as chaves do `config.json`; alterna Local x Online com um clique.
  Texto digitado (ou "Jarvis, ...") que não é comando vira conversa; respostas são faladas e aparecem no terminal.
- Instaladores `.bat`/`.sh` perguntam se querem baixar e configurar um modelo leve (`scripts/instalar_ia_local.py`).
- `ARCHITECTURE.md`, `build_exe.bat`, `installer/Jarvis.iss`, `build_appimage.sh`, `requirements-local.txt`, pasta `tests/`.
### Alterado
- `build_exe.bat` e `build_appimage.sh` instalam o `llama-cpp-python` (roda pré-compilada, obrigatório), embutem com `--collect-all llama_cpp`, conferem as bibliotecas nativas e testam o executável (`--verificar-ia`). No app empacotado o botão "Instalar motor local" não aparece.
- Skin, formato do reator, estilo da energia e plano de fundo só ficam disponíveis no "Simples Reator" (trava automática);
  Seletor de Cores e Cor Padrão valem para as 4 interfaces.
- Dados do usuário separados dos arquivos do programa quando empacotado (`%LOCALAPPDATA%\Jarvis` / `~/.local/share/Jarvis`).
- `LICENSE` em nome de `soluen36-hub`; `models/` e `*.gguf` no `.gitignore`; `requirements.txt` ganhou `numpy` e `psutil`.
- O terminal mostra quebras de linha das respostas da IA.

## [4.0] - 2026-11-04
### Adicionado
- Identidade visual oficial: `logo.png` como ícone da janela, da barra de tarefas e da bandeja.
- Ícone na bandeja do sistema (System Tray) com menu: Abrir Jarvis, Pausar/retomar escuta, Central Stark e Sair.
- Opção "Iniciar em segundo plano com o Sistema" na Central Stark: Registro do Windows (`HKCU\...\Run`),
  `~/.config/autostart/jarvis.desktop` no Linux e LaunchAgent no macOS. Inicia oculto (`--oculto`), direto na bandeja.
- Com essa opção ligada, fechar a janela apenas a esconde na bandeja (sair só pelo menu do ícone).
- Instância única: abrir o Jarvis de novo traz para a frente a janela que já está aberta.
- `instalador_windows.bat`: cria/ativa a `.venv`, instala o `requirements.txt` e cria atalhos na
  Área de Trabalho e no Menu Iniciar com o logo.
- `instalador_linux_mac.sh`: equivalente para Linux (`.desktop`) e macOS (`Jarvis.app`).
- `requirements.txt`, `LICENSE` (MIT), `README.md` e `.gitignore`.
### Alterado
- Erros fatais passam a ser gravados em `jarvis_erro.log` (o `pythonw` não tem terminal).

## [3.9] - 2026-11-02
### Adicionado
- Calibração automática do ouvido (0,5 s de ruído do ambiente) ao iniciar, ao retomar e quando o Jarvis termina de falar.
- Plano de fundo: preto (padrão), `fundo.png` ou `fundo_animado.gif` (QMovie em loop).
- Comandos que abrem links da internet (`http://`, `https://`, `www.`) no navegador padrão.
- Estilos de energia: Elétrico, Plasma (orbes) e Fumaça (névoa azul).
### Alterado
- Volume mínimo de detecção de voz reduzido de 300 para 200.

## [3.8] - 2026-11-01
### Adicionado
- Painel limpo: apenas o Reator e o terminal.
- Central Stark: janela flutuante aberta pelo botão ⛛ com todas as configurações.
- Terminal inteligente com fade-in/fade-out conforme o mouse (QPropertyAnimation).
- Campos para chaves de API (OpenAI e Anthropic) — apenas armazenadas por enquanto.
### Removido
- Botões da parte inferior da janela principal.

## [3.7] - 2026-10-28
### Adicionado
- Checkbox "Ativar Skin Personalizada" (`reator.webp`/`.png`) e formatos procedurais do reator:
  Pontilhado, Concêntrico e Triangular (Mark VI).
- Início sem janela de terminal (`pythonw`) e instaladores portáteis.

## [3.6] - 2026-10-28
### Adicionado
- Botões compactos na parte inferior e menu flutuante ⛛ com seletor de cores em tempo real.

## Versões anteriores (0.1 a 3.5)
- 3.5: botão Vincular Obsidian (`config.json`) e seletor de cor da energia.
- 3.0: interface "Reator Arc" em PySide6, energia procedural (raios), escuta por voz com
  SpeechRecognition (Google), cérebro em notas Markdown no Obsidian e fundo preto puro.
- 2.0: reconhecimento offline (Vosk) e palavra de ativação "Jarvis".
- 0.2: primeira interface gráfica, `comandos.json` dinâmico e voz (pyttsx3).
- 0.1: abrir programas por comando de texto, offline.
