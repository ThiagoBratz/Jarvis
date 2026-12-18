# 🤖 JARVIS pessoal

Meu assistente pessoal inspirado no JARVIS do Homem de Ferro: um briefing do dia
falado, com um orbe animado no monitor, e uma Alexa que ficou inteligente de
verdade. Ela responde da nuvem, **mesmo com o PC desligado**.

> 🚧 Etapas 1, 2, 3, 3.1 e 3.2 concluídas. Falta a publicação (vídeo e post).
> Veja o [roadmap](#-roadmap).

## 🧱 Construído sobre o OpenJarvis

Este projeto usa o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis)
(licença Apache 2.0) como base. O OpenJarvis é usado como **dependência**:
não está copiado neste repositório, é instalado à parte. Todo o crédito pelo
OpenJarvis é dos seus autores.

| Do OpenJarvis | Feito por mim |
|---|---|
| Motor de IA, agentes e ferramentas | Configuração para o meu PC e minha rotina |
| Comando de briefing (`jarvis digest`) | JARVIS Hub: servidor FastAPI próprio que usa o OpenJarvis como biblioteca |
| Conectores de dados | Persona em português e briefing com notícias da Agência Brasil e do Tecnoblog |
| | Tela em tela cheia com orbe animado, cenas de clima (mapa de satélite), agenda, e-mail e notícias (`hub/`) |
| | Agenda do Google via iCal, caixa de e-mail do Gmail (somente leitura) e voz local com Whisper |
| | Skill "Alexa, pede pro Jarvis…" rodando na **Vercel** (grátis), com **Gemini** nas perguntas livres (`alexa_nuvem/`, `api/`) |
| | Ponte nuvem → PC: com o PC ligado, a Alexa acende a cena certa no monitor |

## 🏗️ Arquitetura

```
                    ┌──────────────────── nuvem (sempre ligada) ────────────────────┐
 "Alexa, pede pro   │  Echo Spot ─► Alexa ─► Vercel: api/alexa.py ─► núcleo da skill│
  Jarvis…"          │                        (confere a assinatura)   │      │      │
                    │                                    clima, agenda,  Gemini     │
                    │                                    notícias, e-mail (pergunta │
                    │                                    (dados reais)    livre)    │
                    └─────────────────────────────────────────┬─────────────────────┘
                                                              │ ponte com token
                    ┌──────────────────── PC (opcional) ──────▼─────────────────────┐
                    │  ngrok ─► POST /ponte (8081) ─► tela do monitor (orbe, cenas) │
                    │  JARVIS Hub (FastAPI, 127.0.0.1:8080) ─► OpenJarvis + Ollama  │
                    └───────────────────────────────────────────────────────────────┘
```

- **PC desligado:** a Alexa responde sozinha, da nuvem (inclusive o briefing do "bom dia").
- **PC ligado:** ela também acende a cena no monitor, e o "bom dia" começa o briefing na tela.
- **Princípio do projeto:** fato com número, data ou horário vem dos dados, nunca da IA.
  A IA só responde perguntas livres e resume assuntos (notícias e e-mails).

## ▶️ Como rodar

### No PC (tela do JARVIS)

1. Instale o OpenJarvis e o Ollama (ver *Meu ambiente*).
2. Copie `Personas/jarvis-br.md` para `~/.openjarvis/prompts/personas/` e use as
   configurações de `config/` em `~/.openjarvis/`.
3. Dê dois cliques em `scripts/instalar-dependencias.bat`.
4. Crie em `~/.openjarvis/connectors/` (arquivos com segredos, **nunca** vão para o Git):
   - `weather.json`: `{"api_key": "...", "location": "Porto Alegre,BR"}` (OpenWeatherMap, grátis)
   - `agenda.json`: `{"ics_url": "..."}` (Google Agenda → *Endereço secreto no formato iCal*)
   - `email.json`: `scripts/configurar-email.bat` (senha de app do Gmail)
5. Dê dois cliques em `scripts/iniciar-jarvis.bat`. A tela abre em tela cheia.

### Na nuvem (Alexa)

Passo a passo em [`alexa_nuvem/README.md`](alexa_nuvem/README.md). Resumindo:
chave grátis do Gemini (`scripts/configurar-gemini.bat`), projeto na Vercel
ligado a este repositório e a variável `JARVIS_SEGREDOS` (gerada por
`scripts/empacotar-alexa-nuvem.bat`). A cada `git push`, a Vercel publica sozinha.

## 🗺️ Roadmap

- [x] **Etapa 1: Instalar.** OpenJarvis rodando no Windows com modelo local
- [x] **Etapa 2: Aparência.** Tela cheia com orbe, cards de clima, agenda e notícias, e briefing falado em português
- [x] **Etapa 3: Alexa.** Skill no Echo Spot, túnel com conferência da assinatura da Amazon
- [x] **Etapa 3.1: Tela.** Cenas com mapa de satélite, e-mail, modo conversa, voz local (Whisper)
- [x] **Etapa 3.2: Alexa na nuvem.** Vercel + Gemini: funciona com o PC desligado
- [ ] **Etapa 4: Publicar.** Vídeo de demonstração e documentação final

## 🖥️ Meu ambiente

- Windows 11, GTX 1050 Ti (4 GB), 12 GB de RAM
- IA no PC: [Ollama](https://ollama.com) com `qwen3.5:2b`. IA na nuvem: Gemini (Google AI Studio, plano grátis)
- Nuvem: Vercel (plano Hobby, grátis). Túnel: ngrok (grátis)
- Voz: síntese pt-BR do Microsoft Edge e reconhecimento com faster-whisper, local
- Orçamento: R$ 0, só ferramentas gratuitas

## 🔧 Problemas que resolvi

### Instalação

- **`MSVC build tools not found`:** o OpenJarvis compila uma extensão em Rust
  e precisa do linker da Microsoft. Resolvido instalando o
  *Visual Studio Build Tools* com o workload de C++.
- **`CUDA error: the provided PTX was compiled with an unsupported toolchain`:**
  o driver da NVIDIA era antigo demais para o Ollama. Resolvido atualizando o driver.
- **`jarvis` não reconhecido após instalar:** o Windows Terminal não lia o PATH
  atualizado em abas novas. Resolvido fechando a janela inteira.

### Personalização

- **A persona em português não carregava:** lendo o código (`morning_digest.py`),
  descobri que o digest procura a persona num caminho relativo à pasta do terminal
  ou em `~/.openjarvis/prompts/personas/`. Resolvido usando a segunda pasta.
- **O modelo errava números e datas:** o `qwen3.5:2b` dizia que fazia frio com 30 °C,
  falava em Fahrenheit e trocava o dia da semana. Resolvido separando as tarefas: a
  saudação, o clima e a agenda são montados a partir dos dados reais (sem IA).
- **O G1 não aparecia no briefing:** cadeia de certificados incompleta
  (`CERTIFICATE_VERIFY_FAILED`), e o conector pulava o feed sem avisar. Troquei pela Agência Brasil.

### Alexa e nuvem

- **Endpoint público exposto:** cada pedido passa pela conferência oficial da
  assinatura da Amazon (`hub/verificacao.py`: certificado, cadeia, Signature-256 e
  horário de no máximo 150 s), a mesma no PC e na Vercel. Antes de abrir o túnel,
  desliguei as ferramentas da IA que rodavam comandos no PC (`shell_exec`).
- **A Amazon encerrou as skills hospedadas por ela (Alexa-hosted) em dezembro de 2026**
  no meio da migração. Reaproveitei o núcleo (que segue o formato de uma AWS Lambda) e
  publiquei numa função Python da Vercel, com deploy automático a cada `git push`.
- **Servidores em UTC:** a hora e a saudação saíam erradas na nuvem. Resolvido fixando
  o fuso de Brasília no formato POSIX (`TZ=<-03>3`), que funciona sem o banco de fusos.
- **Os nomes dos modelos do Gemini mudam:** o script de preparação pergunta à API quais
  modelos a chave pode usar, testa e grava o escolhido; o código ainda tenta reservas.
- **`Build Failed` no modelo da skill:** a sensibilidade do *fallback* só existe em
  inglês e alemão. Removida do modelo em pt-BR.

## 📁 Estrutura

```
api/alexa.py               # porta da Alexa na Vercel (confere a assinatura e chama o núcleo)
alexa_nuvem/lambda/        # núcleo da skill na nuvem: intenções, fontes de dados, Gemini, ponte
alexa/                     # modelo de interação da skill (pt-BR), ícones e guia da Alexa
hub/                       # JARVIS Hub (PC): API FastAPI, tela, rota /ponte, frases, e-mail, agenda
config/                    # cópia versionada da configuração do OpenJarvis e feeds de notícias
Personas/jarvis-br.md      # persona do JARVIS em português
scripts/                   # iniciar, reiniciar, configurar chaves, preparar a nuvem e testes
vercel.json, requirements.txt, .vercelignore   # configuração da função na Vercel
```

## 📄 Licença

O código deste repositório está sob a licença [MIT](LICENSE).
O OpenJarvis tem a sua própria licença ([Apache 2.0](https://github.com/open-jarvis/OpenJarvis/blob/main/LICENSE)).
