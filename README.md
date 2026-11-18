# J.A.R.V.I.S. 5.0

Assistente virtual em Python + PySide6 com interface "Reator Arc": escuta por voz, abre programas,
arquivos e links por comando, e escreve um "cérebro" de notas Markdown no seu Obsidian.

## Instalação (um clique)

| Sistema | Como instalar |
|---|---|
| Windows | Extraia o ZIP e dê dois cliques em **`instalador_windows.bat`** |
| Linux / macOS | Extraia o ZIP e rode **`./instalador_linux_mac.sh`** (ou `bash instalador_linux_mac.sh`) |

O instalador cria a pasta `.venv`, instala o `requirements.txt`, **pergunta se você quer baixar uma IA local leve**
(Qwen2.5-3B, 1.5B ou Gemma; responda `N` para pular e baixar depois), cria atalhos (Área de Trabalho e menu
de aplicativos, com o `logo.png`) e abre o Jarvis. Pode ser executado de novo a qualquer momento.
Para recriar só os atalhos no Linux/Mac: `./instalador_linux_mac.sh --so-atalhos`.
Sem perguntas: `instalador_windows.bat sem-ia` / `ia-1` / `ia-2` / `ia-3` e `./instalador_linux_mac.sh --sem-ia` / `--ia=1|2|3`.

Requisito: Python 3.10 ou mais novo (recomendado 3.14.8). O instalador oferece instalar pelo winget no Windows.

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

## Licença

MIT — veja [LICENSE](LICENSE).
