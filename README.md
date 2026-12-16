# 🤖 JARVIS pessoal

Meu assistente pessoal inspirado no JARVIS do Homem de Ferro: um briefing do dia
falado, com um orbe animado no monitor e integração com a Alexa.

> 🚧 Em desenvolvimento. Acompanhe o progresso no [roadmap](#-roadmap).

## 🧱 Construído sobre o OpenJarvis

Este projeto usa o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis)
(licença Apache 2.0) como base. O OpenJarvis é usado como **dependência**:
não está copiado neste repositório, é instalado à parte. Todo o crédito pelo
OpenJarvis é dos seus autores.

| Do OpenJarvis | Feito por mim |
|---|---|
| Motor de IA, agentes e ferramentas | Configuração para o meu PC e minha rotina |
| Comando de briefing (`jarvis digest`) | Interface em tela cheia com orbe animado *(Etapa 2)* |
| Conectores de dados | Cards com Notion, clima e notícias *(Etapa 2)* |
| | API em FastAPI para a Alexa *(Etapa 3)* |
| | Skill "Alexa, pede pro Jarvis…" *(Etapa 3)* |

## 🗺️ Roadmap

- [x] **Etapa 1: Instalar.** OpenJarvis rodando no Windows com modelo local
- [ ] **Etapa 2: Aparência.** Tela cheia com orbe, cards e voz em português
- [ ] **Etapa 3: Alexa.** API em FastAPI + túnel + skill no Echo Spot
- [ ] **Etapa 4: Publicar.** Vídeo de demonstração e documentação final

## 🖥️ Meu ambiente

- Windows 11, GTX 1050 Ti (4 GB), 12 GB de RAM
- IA local com [Ollama](https://ollama.com) (modelo `qwen3.5:2b`)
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

## 📁 Estrutura

```
config/
  openjarvis.config.toml   # cópia versionada da minha configuração do OpenJarvis
```

## 📄 Licença

O código deste repositório está sob a licença [MIT](LICENSE).
O OpenJarvis tem a sua própria licença ([Apache 2.0](https://github.com/open-jarvis/OpenJarvis/blob/main/LICENSE)).
