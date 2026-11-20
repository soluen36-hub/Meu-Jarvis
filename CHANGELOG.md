# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
O projeto segue numeração `MAIOR.MENOR`.

## [5.0] - 2026-11-18
### Adicionado
- **Central Stark em 3 abas** (janela maior, mesmo visual escuro/neon): Sistema & Aparência, Interfaces do Núcleo e Inteligência Artificial.
- **4 interfaces do núcleo**, trocadas em tempo real: Simples Reator (padrão), Nanopartículas (Nanites), Coração e Universo,
  com física de mouse, pulso com a voz do Jarvis e qualidade Leve/Normal/Alta (com ajuste automático para ~60 FPS).

<img width="480" height="480" alt="jarvis 1" src="https://github.com/user-attachments/assets/ac7c5101-de1b-43ea-b961-b260a531d898" />

<img width="800" height="400" alt="jarvis 4" src="https://github.com/user-attachments/assets/f9bee8a3-b987-4607-a10a-cbcd03b2431c" />

<img width="1568" height="392" alt="jarvis 3" src="https://github.com/user-attachments/assets/cb50fe73-6236-4e61-b1e2-2988ad57bd13" />

  
- **Modo Projeção**: "Jarvis, projete um coração / ilustre uma estrela / projete o texto OLA" faz as nanopartículas formarem a
  silhueta; objetos desconhecidos são desenhados pela IA (se configurada).
  
<img width="1200" height="400" alt="jarvis 5" src="https://github.com/user-attachments/assets/d23e8bb9-19db-455e-8dfd-0d064a981e64" />

<img width="1000" height="300" alt="jarvis 2" src="https://github.com/user-attachments/assets/0318782e-4c0a-412a-8fcb-09f8d44ab035" />

  
- **IA local integrada** (`llama-cpp-python`, arquivos `.gguf`, sem Ollama) com catálogo (Qwen2.5-3B, Qwen2.5-1.5B,
  Qwen2.5-Coder-3B, Gemma-3-4B), download com barra de progresso e retomada, escolha do modelo ativo, importação de `.gguf`
  e instalação do motor pela própria Central.

<img width="1599" height="899" alt="Captura de tela 2026-11-20 024051" src="https://github.com/user-attachments/assets/de09ea8e-1c85-4022-b1f5-f238da9142cb" />

  
- **IA online**: OpenAI, Anthropic e Google Gemini com as chaves do `config.json`; alterna Local x Online com um clique.
  Texto digitado (ou "Jarvis, ...") que não é comando vira conversa; respostas são faladas e aparecem no terminal.
- Instaladores `.bat`/`.sh` perguntam se querem baixar e configurar um modelo leve (`scripts/instalar_ia_local.py`).
- `ARCHITECTURE.md`, `build_exe.bat`, `installer/Jarvis.iss`, `build_appimage.sh`, `requirements-local.txt`, pasta `tests/`.
### Alterado
- Skin, formato do reator, estilo da energia e plano de fundo só ficam disponíveis no "Simples Reator" (trava automática);
  Seletor de Cores e Cor Padrão valem para as 4 interfaces.
- Dados do usuário separados dos arquivos do programa quando empacotado (`%LOCALAPPDATA%\Jarvis` / `~/.local/share/Jarvis`).
- `LICENSE` em nome de `soluen36-hub`; `models/` e `*.gguf` no `.gitignore`; `requirements.txt` ganhou `numpy` e `psutil`.
- O terminal mostra quebras de linha das respostas da IA.

## [4.0] - 2026-11-04
### Adicionado
- Identidade visual oficial: `logo.png` como ícone da janela, da barra de tarefas e da bandeja.

  <img width="292" height="283" alt="Captura de Tela (384)" src="https://github.com/user-attachments/assets/481787c9-dab5-44b2-bd31-6728aa019736" />

- Ícone na bandeja do sistema (System Tray) com menu: Abrir Jarvis, Pausar/retomar escuta, Central Stark e Sair.
- Opção "Iniciar em segundo plano com o Sistema" na Central Stark: Registro do Windows (`HKCU\...\Run`),
  `~/.config/autostart/jarvis.desktop` no Linux e LaunchAgent no macOS. Inicia oculto (`--oculto`), direto na bandeja.
- Com essa opção ligada, fechar a janela apenas a esconde na bandeja (sair só pelo menu do ícone).
- Instância única: abrir o Jarvis de novo traz para a frente a janela que já está aberta.

  <img width="1600" height="900" alt="Captura de Tela (386)" src="https://github.com/user-attachments/assets/b61bc91f-13ce-4194-b2ca-b1d2e34b678c" />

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

<img width="1600" height="900" alt="Captura de Tela (329)" src="https://github.com/user-attachments/assets/3a5300cb-de5b-4ef8-98fb-95af599bda44" />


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

  <img width="1600" height="900" alt="Captura de Tela (275)" src="https://github.com/user-attachments/assets/355ed34f-3896-43f4-a355-3996107025ab" />

- 2.0: reconhecimento offline (Vosk) e palavra de ativação "Jarvis".

  <img width="1600" height="900" alt="Captura de Tela (271)" src="https://github.com/user-attachments/assets/8576bdf2-17b8-4574-95b6-a22595ec8426" />

  
- 0.2: primeira interface gráfica, `comandos.json` dinâmico e voz (pyttsx3).
- 0.1: abrir programas por comando de texto, offline.
