# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
O projeto segue numeração `MAIOR.MENOR.PATCH`.

## [5.0] - 2026-11-18
### Adicionado
- **Central Stark em 3 abas** (janela maior, mesmo visual escuro/neon): Sistema & Aparência, Interfaces do Núcleo e Inteligência Artificial.
- **4 interfaces do núcleo**, trocadas em tempo real: Simples Reator (padrão), Nanopartículas (Nanites), Coração e Universo,
  com física de mouse, pulso com a voz do Jarvis e qualidade Leve/Normal/Alta (com ajuste automático para ~60 FPS).

  <img width="480" height="480" alt="jarvis 1" src="https://github.com/user-attachments/assets/05cdae83-40bc-4a81-b6c0-c8aa37002cf3" />
  
  <img width="1568" height="392" alt="jarvis 3" src="https://github.com/user-attachments/assets/6a6cbb00-838c-49c4-845c-54de0f2c161e" />
  
  <img width="800" height="400" alt="jarvis 4" src="https://github.com/user-attachments/assets/4c0edd2c-3769-422f-87fd-d9b7ec9716aa" />

- **Modo Projeção**: "Jarvis, projete um coração / ilustre uma estrela / projete o texto OLA" faz as nanopartículas formarem a
  silhueta; objetos desconhecidos são desenhados pela IA (se configurada).

  <img width="1000" height="300" alt="jarvis 2" src="https://github.com/user-attachments/assets/41022e32-db36-47bf-8095-12cc4a8019d8" />
  
  <img width="1200" height="400" alt="jarvis 5" src="https://github.com/user-attachments/assets/fb100ead-f635-473e-af5a-263f38812ced" />

  
- **IA local integrada** (`llama-cpp-python`, arquivos `.gguf`, sem Ollama) com catálogo (Qwen2.5-3B, Qwen2.5-1.5B,
  Qwen2.5-Coder-3B, Gemma-3-4B), download com barra de progresso e retomada, escolha do modelo ativo, importação de `.gguf`
  e instalação do motor pela própria Central.

  <img width="618" height="763" alt="Captura de tela 2026-11-18 171313" src="https://github.com/user-attachments/assets/0b8cee2a-5ca3-4916-9a78-781c761c4173" />

- **IA online**: OpenAI, Anthropic e Google Gemini com as chaves do `config.json`; alterna Local x Online com um clique.
  Texto digitado (ou "Jarvis, ...") que não é comando vira conversa; respostas são faladas e aparecem no terminal.

  <img width="503" height="177" alt="Captura de tela 2026-11-16 141201" src="https://github.com/user-attachments/assets/45926b90-adb0-4870-bd25-c352ba0534fa" />

  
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

  <img width="292" height="283" alt="Captura de Tela (384)" src="https://github.com/user-attachments/assets/b82e9a65-0101-4c66-959c-b8775d259a4a" />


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

  <img width="1120" height="560" alt="reator 10" src="https://github.com/user-attachments/assets/b3ab118c-101f-4fc0-b2db-251bcaddd4eb" />

  <img width="1120" height="560" alt="reator 11" src="https://github.com/user-attachments/assets/8f5feffa-d163-4e72-965e-d51647b40299" />
  
  <img width="419" height="212" alt="Captura de tela 2026-11-16 135605" src="https://github.com/user-attachments/assets/602e5237-0b43-4760-8612-fffb1325fa24" />


## [3.8] - 2026-11-01
### Adicionado
- Painel limpo: apenas o Reator e o terminal.
- Central Stark: janela flutuante aberta pelo botão ⛛ com todas as configurações.
- Terminal inteligente com fade-in/fade-out conforme o mouse (QPropertyAnimation).
- Campos para chaves de API (OpenAI e Anthropic) — apenas armazenadas por enquanto.
### Removido
- Botões da parte inferior da janela principal.

  <img width="1600" height="900" alt="Captura de Tela (324)" src="https://github.com/user-attachments/assets/cf19680b-a3a1-4827-81ae-8a5a7306118d" />


## [3.7] - 2026-10-28
### Adicionado
- Checkbox "Ativar Skin Personalizada" (`reator.webp`/`.png`) e formatos procedurais do reator:
  Pontilhado, Concêntrico e Triangular (Mark VI).
- Início sem janela de terminal (`pythonw`) e instaladores portáteis.

  <img width="1600" height="900" alt="Captura de Tela (296)" src="https://github.com/user-attachments/assets/384815bd-c6f3-489f-a53d-b63dafe0a720" />


  <img width="1456" height="819" alt="captura 500" src="https://github.com/user-attachments/assets/8b218d60-3fcb-43cd-87a1-0b53c0388898" />


## [3.6] - 2026-10-28
### Adicionado
- Botões compactos na parte inferior e menu flutuante ⛛ com seletor de cores em tempo real.

  <img width="1600" height="900" alt="Captura de Tela (292)" src="https://github.com/user-attachments/assets/463c98be-c17c-4b5c-b12b-9b71cf001777" />

## Versões anteriores do mes de outubro (0.1 a 3.5)
- 3.5: botão Vincular Obsidian (`config.json`) e seletor de cor da energia.
- 3.0: interface "Reator Arc" em PySide6, energia procedural (raios), escuta por voz com SpeechRecognition (Google), cérebro em notas Markdown no Obsidian e fundo preto puro.

  <img width="1568" height="523" alt="reator v2" src="https://github.com/user-attachments/assets/0d9969ae-4398-40e7-b2ae-a0d9371b1523" />

  <img width="1600" height="900" alt="Captura de Tela (275)" src="https://github.com/user-attachments/assets/9dc7db40-7511-4507-bee7-e4c190d8e601" />

- 2.0: reconhecimento offline (Vosk) e palavra de ativação "Jarvis".

<img width="1600" height="900" alt="Captura de Tela (273)" src="https://github.com/user-attachments/assets/524894cd-6321-42ad-8b05-0cff1c9ef34b" />

  
- 0.2: primeira interface gráfica, `comandos.json` dinâmico e voz (pyttsx3).

  <img width="1600" height="900" alt="Captura de Tela (271)" src="https://github.com/user-attachments/assets/d536e8b8-508e-4626-ba9e-d055fa714f93" />

- 0.1: abrir programas por comando de texto, offline.
