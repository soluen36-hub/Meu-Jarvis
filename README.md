<img width="292" height="283" alt="Captura de Tela (384)" src="https://github.com/user-attachments/assets/606bce2d-92cb-4957-93ef-a8044a1e5543" />

# J.A.R.V.I.S.

Assistente virtual em Python + PySide6 com interface "Reator Arc": escuta por voz, abre programas,
arquivos e links por comando, e escreve um "cérebro" de notas Markdown no seu Obsidian.

Requisito: Python 3.10 ou mais novo (recomendado 3.14.8). O instalador oferece instalar pelo winget no Windows.

![Versão](https://img.shields.io/badge/vers%C3%A3o-5.0-blue)
![Python](https://img.shields.io/badge/python-3.14-informational)
![Plataformas](https://img.shields.io/badge/plataformas-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

## Uso

- Fale `abrir summa` (ou o comando que você cadastrou). O prefixo "Jarvis" é opcional.
- Clique no reator para pausar/retomar o microfone.
- Passe o mouse perto da parte de baixo para ver o terminal (digitação e logs).
- O botão **⛛** abre a **Central Stark** (3 abas):
  1. **Sistema & Aparência**: Obsidian, comandos (arquivos ou links), iniciar em segundo plano, Seletor de Cores e Cor Padrão
     (valem para todas as interfaces). Skin, formato, energia e plano de fundo só existem no *Simples Reator*.
  2. **Interfaces do Núcleo**: Simples Reator, Nanopartículas, Coração e Universo + qualidade + teste de projeção.
  3. **Inteligência Artificial**: modo Local (offline, `.gguf`) ou Online (OpenAI, Anthropic, Gemini).
- **Projeção**: "Jarvis, projete um coração", "ilustre uma estrela", "projete o texto OLA". Dispersar: "dispersar".
- **Conversa**: com uma IA pronta, digite qualquer pergunta (ou diga "Jarvis, ...") que não seja um comando.
- Mouse nas interfaces: Nanites (mover arrasta, esquerdo segurado puxa/gira, direito empurra, roda aproxima),
  Coração (segurar/arrastar puxa as orbes), Universo (arrastar gira a galáxia 3D). Toque curto pausa o microfone.

## IA local (offline)

Precisa do motor `llama-cpp-python` (a Central instala em *INSTALAR MOTOR LOCAL*, só com versões pré-compiladas;
Python 3.11/3.12 têm mais opções que o 3.14) e de um modelo `.gguf` na pasta `models/` (fora do Git).
Sem isso, use o modo Online com sua chave de API.

## Arquivos opcionais (na pasta do Jarvis)

| Arquivo | Para quê |
|---|---|
| `logo.png` / `logo.ico` | Ícone da janela, da barra de tarefas, da bandeja e dos atalhos |
| `reator.webp` ou `reator.png` | Foto do reator no centro (ative em "Skin Personalizada") |
| `fundo.png` | Plano de fundo "Foto" |
| `fundo_animado.gif` | Plano de fundo "Animado" (loop) |

## Estrutura

```
Jarvis/
├── jarvis_gui.py            aplicativo (janela, Central Stark, voz, Reator clássico)
├── jarvis/                  ia/ (modelos, conversa, trabalhadores)  nucleos/ (motores e widgets)  sistema/
├── scripts/                 criar_atalhos.py  instalar_ia_local.py
├── tests/                   testes (rodam sem tela)
├── installer/Jarvis.iss     modelo do Inno Setup
├── build_exe.bat  build_appimage.sh
├── instalador_windows.bat  instalador_linux_mac.sh
├── requirements.txt  requirements-local.txt
├── ARCHITECTURE.md  CHANGELOG.md  LICENSE  .gitignore
└── logo.png  logo.ico
```

Veja o [ARCHITECTURE.md](ARCHITECTURE.md) para criar mods e novas interfaces.

Gerados em uso: `.venv/`, `config.json` (preferências e chaves de API em **texto simples** — não compartilhe),
`comandos.json`, `models/` (modelos de IA), `jarvis_erro.log`.

## Solução de problemas

- A janela não abre: veja o `jarvis_erro.log` na pasta do Jarvis.
- Não ouve sua voz: confira o microfone padrão do sistema (evite microfones virtuais).
- Remover o início automático: desmarque a opção na Central Stark.

  ## 🤖 Engenharia e Co-Autoria por IA

Este ecossistema foi idealizado, projetado e construído de forma independente por mim com o suporte estratégico do **Anthropic Claude (AI Co-Pilot)** (utilizando o modelo **Sonnet 5.5**, nível de esforço médio e modo de permissão manual, desenvolvido integralmente no plano gratuito), além do apoio do **Google Gemini** na concepção de funcionalidades e revisão de arquitetura. A inteligência artificial atuou ativamente como parceira de desenvolvimento em:

- **Arquitetura de Software & Interface:** Estruturação modular em Python/PySide6 da **Central Stark** e sincronização das 4 interfaces interativas do núcleo (*Simples Reator*, *Nanopartículas*, *Coração* e *Universo*).
- **Motor Visual & Matemática Vetorizada:** Implementação e otimização de renderização em tempo real com `numpy` (simulação de partículas 3D, galáxia espiral e física de campos).
- **Inteligência Híbrida & Voz:** Implementação de execução local offline (`llama-cpp-python`), suporte a APIs externas, reconhecimento de voz e síntese neural.
- **Automação de Sistema & Integrações:** Desenvolvimento das pontes com **Obsidian**, execução de comandos do sistema e arquitetura base para visão de tela, gestos via webcam e automação residencial *(em expansão para a v6.2 ou superior)*.
- **Documentação & Governança:** Estruturação técnica do `ARCHITECTURE.md` e organização dos pacotes de distribuição do projeto.

## ☕ Apoie o Projeto
Este projeto é gratuito e de código aberto (licença MIT). Se ele te ajudou ou você quiser apoiar o desenvolvimento das próximas atualizações, qualquer contribuição via **Pix** é muito bem-vinda:

**Chave Pix (Aleatória - PicPay):**
```
b74f0a0e-e401-41e8-a38d-0d8cad690b1b
```

## Licença

MIT — veja [LICENSE](LICENSE).

Copyright (c) 2026 soluen36-hub contributors
