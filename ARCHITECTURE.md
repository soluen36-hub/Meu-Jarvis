# Arquitetura do Jarvis 5.0

Guia para quem quer criar **mods, novas interfaces do núcleo ou extensões**. Tudo em português, sem mistério:
o Jarvis é um aplicativo PySide6 (`jarvis_gui.py`) que usa um pacote de apoio (`jarvis/`) onde ficam as peças
novas e testáveis sem Qt.

## 1. Mapa de pastas

```
Jarvis/
├── jarvis_gui.py              Janela principal, Central Stark, voz, comandos, Reator clássico (v4.0 intacto)
├── jarvis/
│   ├── __init__.py            VERSAO = "5.0"
│   ├── ia/                    Inteligência artificial (SEM Qt, exceto trabalhadores.py)
│   │   ├── modelos.py         Catálogo de modelos .gguf + download com retomada (Hugging Face)
│   │   ├── conversa.py        GerenteIA: local (llama-cpp-python) e online (OpenAI, Anthropic, Gemini)
│   │   └── trabalhadores.py   QThreads: DownloadWorker, PipWorker, ConversaWorker, DesenhoWorker, CopiaWorker
│   ├── nucleos/               Interfaces do núcleo
│   │   ├── render.py          Ferramentas numpy: splat bilinear, bloom, luz gaussiana, rotação 3D
│   │   ├── nanites_motor.py   Motor 2 (Nanopartículas)       ┐
│   │   ├── coracao_motor.py   Motor 3 (Coração)              ├─ só numpy, sem Qt
│   │   ├── universo_motor.py  Motor 4 (Universo)             ┘
│   │   ├── projecao.py        Pedidos "projete X" -> pontos 2D (formas, texto 5x7, JSON da IA)
│   │   └── widgets.py         NucleoBase + NucleoNanites/Coracao/Universo (tempo, mouse, pintura)
│   └── sistema/
│       ├── monitor.py         CPU/RAM (psutil, com plano B sem psutil)
│       └── obsidian.py        Resumo do Vault: notas, tarefas pendentes, notas recentes
├── scripts/                   criar_atalhos.py (Windows), instalar_ia_local.py (instaladores)
├── tests/                     Testes (Qt de mentira em fakeqt.py + testes sem Qt)
├── installer/Jarvis.iss       Modelo do Inno Setup
├── build_exe.bat / build_appimage.sh
└── instalador_windows.bat / instalador_linux_mac.sh
```

**Regra de ouro:** lógica que dá para testar sem tela vai em módulo sem Qt; o que toca na tela fica fino.

## 2. Pastas de dados (importante para quem empacota)

| Situação | Arquivos do programa (`PASTA`) | Dados do usuário (`PASTA_DADOS`) |
|---|---|---|
| Rodando com `python jarvis_gui.py` | a própria pasta | a própria pasta |
| Empacotado (.exe / AppImage) | pasta interna do PyInstaller (`sys._MEIPASS`) | `%LOCALAPPDATA%\Jarvis` ou `~/.local/share/Jarvis` |

`config.json`, `comandos.json`, `jarvis_erro.log` e `models/` ficam em `PASTA_DADOS`. Arquivos opcionais
(`reator.webp`, `fundo.png`...) são procurados primeiro em `PASTA_DADOS`, depois em `PASTA`.

## 3. Fluxo de uma frase

```
microfone -> OuvinteGoogle (QThread) -> ao_frases()           texto digitado -> enviar_texto()
                                           |                                      |
              1. "Jarvis, projete/ilustre ..."?  -> _tratar_projecao()  (nanopartículas)
              2. comando cadastrado?             -> executar()          (programas, arquivos, links)
              3. senão, IA pronta?               -> _perguntar_ia()     (ConversaWorker -> GerenteIA)
              4. senão                           -> "Nenhum comando corresponde"
```

Por voz, projeção e IA exigem a palavra de ativação ("Jarvis"); texto digitado dispensa. Comandos cadastrados
sempre têm prioridade sobre a IA. A resposta da IA aparece no terminal e é falada (`texto_para_fala`: blocos
de código não são lidos, só avisados).

## 4. Interfaces do núcleo

A janela guarda `self.nucleos = {"simples": ReatorArc, ...}` dentro de um `QStackedWidget`. As interfaces 2–4
só são criadas na primeira vez que o usuário as escolhe e **só rodam enquanto visíveis** (`showEvent`/`hideEvent`
ligam/desligam o timer), então as ocultas gastam zero CPU.

### Contrato de uma interface (o que `jarvis_gui.py` espera)

| Membro | Para quê |
|---|---|
| `clicado` (Signal) | toque curto sem arrastar: pausa/retoma o microfone |
| `ouvindo`, `pausado` (atributos) | a janela os mantém iguais em todas as interfaces |
| `definir_cor(cor)` | `QColor` ou `None` (padrão). Uma cor vale para **todas** as interfaces |
| `pulsar(forca)` | flash curto (ação executada, resposta pronta) |
| `definir_falando(bool)` | o núcleo pulsa enquanto o Jarvis fala |
| `definir_qualidade("leve"/"normal"/"alta")` | menos/mais partículas |
| `iniciar()` / `parar()` | relógio; chamados pelos eventos de mostrar/ocultar |

`NucleoBase` (em `widgets.py`) já implementa tudo isso: relógio de ~60 FPS, desenho do quadro numpy em `QImage`,
**qualidade adaptativa** (se o quadro passa de ~22 ms, encolhe a resolução interna; sobrando folga, devolve),
eventos de mouse e o envelope de voz. Cada interface só implementa o motor e os ganchos de mouse.

### Trava inteligente da Aba 1

`CentralStark.definir_trava_classica(liberado)` esconde/desabilita o bloco "Reator clássico" (skin, formato,
energia, fundo) e mostra um aviso. `JarvisWindow.trocar_nucleo()` chama com `liberado = (chave == "simples")`.
Seletor de Cores e Cor Padrão ficam fora do bloco e funcionam sempre. O plano de fundo só é pintado no
Simples Reator (`paintEvent` e pausa do GIF).

## 5. Criando um núcleo novo (passo a passo)

1. **Motor** — crie `jarvis/nucleos/meu_motor.py` com uma classe sem Qt:

```python
import numpy as np
from . import render as R

class MotorMeu:
    def __init__(self, rgb=(0, 229, 255), n=2000):
        self.nivel_voz = 0.0                 # 0..1, a janela escreve aqui
        self.t = 0.0
        self.definir_cor(rgb)
    def definir_cor(self, rgb): self.cor = R.rgb01(rgb)
    def passo(self, dt): self.t += dt        # física
    def quadro(self, lado):                  # devolve BGRA uint8 (lado, lado, 4)
        buf = R.novo_quadro(lado, lado)
        R.esfera_luz(buf, lado / 2, lado / 2, lado * 0.1, self.cor, 1.0 + self.nivel_voz)
        R.bloom(buf)
        return R.para_bgra(buf)
```

2. **Widget** — em `widgets.py`:

```python
class NucleoMeu(NucleoBase):
    NOME = "meu"
    QUALIDADES = {"leve": 800, "normal": 2000, "alta": 4000}
    def _criar_motor(self):
        return MotorMeu(self._rgb, n=self.QUALIDADES[self.qualidade])
    def _ao_mover(self, pos, ant, apertado): ...      # opcional: x, y = self._norm(pos)
```

3. **Registro** — acrescente `("meu", "Meu Núcleo")` em `NUCLEOS` e `"meu": NucleoMeu` em `CLASSES_NUCLEO`
   (no fim de `widgets.py`). A Central Stark cria o cartão de escolha sozinha.
4. **Descrição** — adicione uma linha em `CentralStark.DESCRICAO_NUCLEO` (em `jarvis_gui.py`).
5. **Teste** — copie o padrão de `tests/test_nucleos_motores.py` (motor) e `tests/test_nucleos_widgets.py`.

Dicas de desempenho: desenhe sempre num quadro interno pequeno (o widget escala); use `R.splat` (vetorizado)
em vez de laços Python; evite alocar arrays grandes a cada quadro.

## 6. Projeção (nanopartículas formando ilustrações)

`projecao.interpretar(frase)` devolve `("pontos", array, rótulo)`, `("desenhar", objeto)`, `("dispersar",)` ou `None`.
Só os verbos **projete / ilustre / materialize** disparam (para não sequestrar conversas comuns).

* **Nova forma offline:** acrescente em `FORMAS` uma função que devolve `[(lista_de_pontos, fechada?), ...]` e os apelidos.
* **Texto:** "projete o texto OLA" usa a fonte 5x7 de `FONTE` (A–Z, 0–9 e alguns símbolos).
* **Objeto desconhecido:** com IA pronta, `DesenhoWorker` pede `{"tracos": [[[x,y],...], ...]}` (−1..1) e
  `pontos_de_json` valida e normaliza (limita valores absurdos). Sem IA, o Jarvis explica e lista as formas conhecidas.
* A projeção expira sozinha (14 s) ou com "dispersar". Se foi disparada de outra interface, o Jarvis troca para as
  Nanopartículas e depois **volta** para a interface escolhida (sem alterar o `config.json`).

## 7. Inteligência artificial

`GerenteIA(cfg, pasta_modelos)` lê o `config.json` "ao vivo" (é o mesmo dicionário da janela):

| Chave do `config.json` | Valor |
|---|---|
| `ia_modo` | `"local"` (padrão) ou `"online"` |
| `ia_modelo_local` | nome do arquivo `.gguf` ativo dentro de `models/` |
| `ia_provedor` | `"openai"`, `"anthropic"` ou `"gemini"` |
| `api` | `{"openai": "...", "anthropic": "...", "gemini": "..."}` (texto simples!) |
| `ia_modelos_online` | nomes de modelo por provedor (vazio = padrão de `MODELO_PADRAO`) |
| `nucleo`, `qualidade` | interface escolhida e qualidade |

* **Local:** `llama-cpp-python` carrega o `.gguf` dentro do processo (sem Ollama). O motor **não** está no
  `requirements.txt` de propósito (precisa de roda pré-compilada); o instalador, a Central Stark e
  `requirements-local.txt` o instalam com `--only-binary=:all:`.
* **Online:** SDKs oficiais da OpenAI/Anthropic; Gemini por REST. Erros viram mensagens em português
  (`traduzir_erro`: chave inválida, sem internet, limite, modelo inexistente...).
* **Adicionar um provedor:** crie `responder_xxx(cfg, mensagens, ...)` em `conversa.py`, registre em
  `RESPONDEDORES`, `PROVEDORES`, `NOMES_PROVEDOR` e `MODELO_PADRAO`. A aba IA já lista pelo `PROVEDORES`.
* **Adicionar um modelo ao catálogo:** acrescente um `Modelo(...)` em `modelos.CATALOGO` (id, nome, arquivo,
  URL `.../resolve/main/arquivo.gguf`, tamanho em MB, descrição). O primeiro da lista é o "recomendado".
  O download grava em `.part`, retoma de onde parou, confere o cabeçalho `GGUF` e só então renomeia.
  Também dá para colocar qualquer `.gguf` na pasta `models/` ou usar "Importar arquivo .gguf".

## 8. Universo (dados reais)

`NucleoUniverso` lê CPU/RAM a cada ~1,5 s (`sistema.monitor.amostrar`) e o resumo do Vault a cada ~30 s
**em outra thread** (`sistema.obsidian.resumir`), então um Vault grande nunca trava a animação. Os 4 astros
principais (CPU, RAM, Tarefas, Notas) têm tamanho proporcional à carga; as "luas" são as notas mais recentes.

## 9. Empacotamento

* `build_exe.bat` → `dist\Jarvis\Jarvis.exe` (PyInstaller onedir) → `installer\Jarvis.iss` no Inno Setup → `Setup.exe`.
* `build_appimage.sh` → `JARVIS.AppDir` (`AppRun`, `jarvis.desktop`, ícone) → `Jarvis-5.0-<arch>.AppImage`.
* Em app empacotado: a voz (`--falar`) e o início oculto (`--oculto`) chamam o próprio executável
  (no AppImage, o autostart usa a variável `APPIMAGE`). Não existe `pip` dentro do app, então **os dois scripts de build
  instalam o `llama-cpp-python` por roda pré-compilada (obrigatório; se não houver roda, o build para com uma mensagem)**
  e o PyInstaller o embute com `--hidden-import llama_cpp --collect-all llama_cpp`. Os scripts conferem se as bibliotecas
  nativas (`llama*.dll`/`ggml*.dll` ou `libllama*.so`/`libggml*.so`) entraram no bundle e rodam
  `Jarvis --verificar-ia` (sai com 0 se o `llama_cpp` carrega de dentro do pacote).
* Empacotado, a Central Stark esconde "Instalar motor local" (`CONGELADO`); `llama_disponivel()` faz o import real para
  denunciar `.dll`/`.so` quebradas.

## 10. Testes

Não precisam de tela nem de PySide6 instalado:

```
python tests/test_modelos.py            python tests/test_conversa.py        python tests/test_sistema.py
python tests/test_nucleos_motores.py    python tests/test_nucleos_widgets.py
python tests/test_janela_v50.py         python tests/test_instalar_ia_local.py
```

`tests/fakeqt.py` finge o PySide6 (widgets com estado: habilitado/visível/marcado, pilha, combo) para testar a
**lógica** da janela (trava da Aba 1, troca de núcleo, cor global, roteamento de projeção/IA, lista de modelos,
chaves). Ele não desenha nada: a aparência real só se confirma abrindo o Jarvis.

## 11. Convenções

* Texto para o usuário em português; código e nomes de função também.
* Nada de bloqueio na thread da interface: rede, disco pesado, `pip` e IA vão para `QThread`/`threading`.
* Config sempre por `_salvar_config(**mudancas)` (grava em arquivo temporário e troca, sem corromper).
* Segredos: o `config.json` guarda chaves em texto simples e está no `.gitignore`. Nunca o publique.
