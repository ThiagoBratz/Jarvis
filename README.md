# 🤖 JARVIS pessoal

Meu assistente pessoal inspirado no JARVIS do Homem de Ferro: um briefing do dia
falado, com um orbe animado no monitor e integração com a Alexa.

> 🚧 Em desenvolvimento: etapas 1 e 2 concluídas. Acompanhe o progresso no [roadmap](#-roadmap).

## 🧱 Construído sobre o OpenJarvis

Este projeto usa o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis)
(licença Apache 2.0) como base. O OpenJarvis é usado como **dependência**:
não está copiado neste repositório, é instalado à parte. Todo o crédito pelo
OpenJarvis é dos seus autores.

| Do OpenJarvis | Feito por mim |
|---|---|
| Motor de IA, agentes e ferramentas | Configuração para o meu PC e minha rotina |
| Comando de briefing (`jarvis digest`) | JARVIS Hub: servidor FastAPI próprio que usa o OpenJarvis como biblioteca |
| Conectores de dados | Persona em português (`Personas/jarvis-br.md`) e briefing com notícias da Agência Brasil e do Tecnoblog |
| | Tela em tela cheia com orbe animado e cards de clima e notícias (`hub/`) |
| | Card e frase de agenda lidos do Google Agenda (o mesmo do Notion Calendar) via iCal |
| | API em FastAPI para a Alexa *(Etapa 3)* |
| | Skill "Alexa, pede pro Jarvis…" *(Etapa 3)* |

## ▶️ Como rodar

1. Instale o OpenJarvis e o Ollama (ver *Meu ambiente*).
2. Copie `Personas/jarvis-br.md` para `~/.openjarvis/prompts/personas/` e use as
   configurações de `config/` em `~/.openjarvis/`.
3. Dê dois cliques em `scripts/instalar-dependencias.bat` (bibliotecas da agenda).
4. Crie em `~/.openjarvis/connectors/`:
   - `weather.json`: `{"api_key": "...", "location": "Porto Alegre,BR"}` (chave grátis do OpenWeatherMap)
   - `agenda.json`: `{"ics_url": "..."}` (Google Agenda → Configurações → Integrar agenda →
     *Endereço secreto no formato iCal*). Esses dois arquivos têm segredos e **nunca** vão para o Git.
5. Dê dois cliques em `scripts/iniciar-jarvis.bat`. A tela abre em tela cheia.
   - **Clique no orbe ou aperte espaço:** o JARVIS fala o briefing do dia.
   - **R:** gera um briefing novo. **Esc:** para de falar. **Alt+F4:** fecha a tela.

### Como funciona

```
Navegador (tela cheia)  ──►  JARVIS Hub (FastAPI, 127.0.0.1:8080)  ──►  OpenJarvis (biblioteca)
  orbe em canvas              /api/clima     → OpenWeatherMap (°C)        conector news_rss
  cards de vidro              /api/noticias  → conector do OpenJarvis     agente morning_digest
  voz pt-BR                   /api/briefing  → agente de briefing          Ollama (qwen3.5:2b)
                              /api/agenda    → Google Agenda (iCal)
```

O Hub escuta só em `127.0.0.1`, então nada fica exposto na rede.

## 🗺️ Roadmap

- [x] **Etapa 1: Instalar.** OpenJarvis rodando no Windows com modelo local
- [x] **Etapa 2: Aparência.** Tela cheia com orbe, cards de clima, agenda e notícias, e briefing falado em português
- [ ] **Etapa 3: Alexa.** API em FastAPI + túnel + skill no Echo Spot
- [ ] **Etapa 4: Publicar.** Vídeo de demonstração e documentação final

## 🖥️ Meu ambiente

- Windows 11, GTX 1050 Ti (4 GB), 12 GB de RAM
- IA local com [Ollama](https://ollama.com) (modelo `qwen3.5:2b`)
- Voz: síntese pt-BR do Microsoft Edge (gratuita, sem instalar nada)
- Orçamento: R$ 0, só ferramentas gratuitas

## 🔧 Problemas que resolvi na instalação

- **`MSVC build tools not found`:** o OpenJarvis compila uma extensão em Rust
  e precisa do linker da Microsoft. Resolvido instalando o
  *Visual Studio Build Tools* com o workload de C++.
- **`CUDA error: the provided PTX was compiled with an unsupported toolchain`:**
  o driver da NVIDIA (560.94, CUDA 12.6) era antigo demais para o Ollama.
  Resolvido atualizando para o 582.78 (CUDA 13.0).
- **`jarvis` não reconhecido após instalar:** o Windows Terminal não lia o PATH
  atualizado em abas novas. Resolvido fechando a janela inteira.

## 🔍 Problemas que resolvi na personalização

- **A persona em português não carregava:** o briefing continuava em inglês.
  Lendo o código (`morning_digest.py`), descobri que o digest procura a persona
  num caminho relativo à pasta do terminal ou em `~/.openjarvis/prompts/personas/`.
  Resolvido copiando o arquivo para essa segunda pasta, que também sobrevive a
  reinstalações do OpenJarvis.
- **O modelo errava números e datas:** o `qwen3.5:2b` dizia que fazia frio com 30 °C,
  falava em Fahrenheit e trocava o dia da semana. Resolvido separando as tarefas: a
  saudação, o clima e a agenda são montados pela tela a partir dos dados reais (sem IA),
  e a IA fica só com o resumo das notícias. A tela também remove parágrafos repetidos.
- **O G1 não aparecia no briefing:** o site manda a cadeia de certificados
  incompleta e o Python recusa a conexão (`CERTIFICATE_VERIFY_FAILED`); o conector
  do OpenJarvis pula o feed sem avisar. Descobri com um script de diagnóstico e
  troquei pela Agência Brasil.
- **O briefing inventava dados de fontes desconectadas:** com saúde, agenda e
  e-mail sem credenciais, o modelo pequeno preenchia o vazio. Resolvido ligando só
  as seções com dados reais (`sections = ["world"]` e `[digest.world]`), o formato
  que o `orchestrator.py` lê.

## 📁 Estrutura

```
config/
  openjarvis.config.toml   # cópia versionada da minha configuração do OpenJarvis
  news_rss.json            # feeds de notícias do briefing
Personas/
  jarvis-br.md             # persona do JARVIS em português (copiar para ~/.openjarvis/prompts/personas/)
hub/
  app.py                   # API FastAPI dos cards (clima, notícias, briefing)
  __main__.py              # inicia o servidor e abre a tela em modo quiosque
  static/                  # tela: index.html, style.css, app.js (orbe em canvas)
scripts/
  iniciar-jarvis.bat       # liga o JARVIS (servidor + tela cheia)
  instalar-dependencias.bat # bibliotecas extras do Hub (agenda)
  reiniciar-jarvis.bat     # fecha e liga de novo o Hub e a tela
  testar-briefing.bat      # testa o conector de notícias e gera o briefing
  testar-tudo.bat          # 21 testes: Hub, clima, agenda, notícias, briefing e segredos fora do Git
```

## 📄 Licença

O código deste repositório está sob a licença [MIT](LICENSE).
O OpenJarvis tem a sua própria licença ([Apache 2.0](https://github.com/open-jarvis/OpenJarvis/blob/main/LICENSE)).
