# Alexa na nuvem (Etapa 3.2)

A skill "Jarvis" roda numa **função Python da Vercel** (plano Hobby, grátis).
A Alexa responde **mesmo com o PC desligado**. Quando o PC está ligado, ela
também acende a tela do JARVIS no monitor.

```
                 ┌─────────────────── nuvem (sempre ligada) ───────────────────┐
"Alexa, pede     │                                                             │
 pro Jarvis…" ──►│ Alexa ──► Vercel: api/alexa.py ──► núcleo ──► Gemini        │
                 │           (confere a assinatura)    │ clima · agenda ·      │
                 │                                     │ notícias · e-mail     │
                 └─────────────────────────────────────┼───────────────────────┘
                                                       │ ponte (opcional, com token)
                                                       ▼
                 PC ligado? ──► ngrok ──► POST /ponte ──► tela do monitor
                 PC desligado? a Alexa responde sozinha (fallback)
```

## Por que Vercel

O plano era uma skill *Alexa-hosted* (a Amazon hospedando de graça), mas em
dezembro de 2026 a Amazon parou de aceitar esse tipo de skill. Uma AWS Lambda
na própria conta pede cartão de crédito. A Vercel tem plano grátis para
projeto pessoal, roda Python e **publica sozinha a cada `git push`** (deploy
contínuo pelo GitHub).

O núcleo continua no formato de uma AWS Lambda (`lambda_handler(evento,
contexto)`), então dá para trocar de nuvem sem reescrever a lógica.

## O que mudou em relação à Etapa 3

| | Etapa 3 (PC) | Etapa 3.2 (nuvem) |
|---|---|---|
| Quem responde | o PC, pelo túnel ngrok | função da Vercel |
| PC desligado | a Alexa dá erro | funciona normal |
| IA da pergunta livre | qwen3.5:2b local (Ollama) | Gemini (Google AI Studio, plano grátis) |
| Segurança do pedido | assinatura da Amazon (`hub/verificacao.py`) | a mesma conferência, agora na Vercel + ID da skill e do usuário |
| O que o túnel expõe | a skill inteira (`/alexa`) | só a `/ponte`: recados fixos para a tela, com token |

## Arquivos

- `../api/alexa.py`: a porta HTTP na Vercel (confere a assinatura e chama o núcleo)
- `lambda/lambda_function.py`: o núcleo, com as intenções (as mesmas do `hub/alexa.py`)
- `lambda/fontes.py`: clima, agenda, notícias e e-mail buscados direto da internet
- `lambda/gemini.py`: chamada REST ao Gemini, com reserva de modelo e de "modo de raciocínio"
- `lambda/ponte.py`: recado para o monitor quando o PC está ligado
- **Reaproveitados do Hub** (uma fonte só): `hub/frases.py`, `hub/comandos.py`,
  `hub/correio.py`, `hub/ia.py`, `hub/agenda_ics.py`, `hub/verificacao.py`
- `../vercel.json`, `../requirements.txt`, `../.vercelignore`: configuração da Vercel

## Segredos

As chaves (clima, agenda, e-mail, Gemini, ponte) **não vão para o GitHub**.
`scripts\empacotar-alexa-nuvem.bat` junta tudo de `~/.openjarvis/connectors`
num JSON de uma linha (`dist\JARVIS_SEGREDOS.txt`, ignorado pelo Git) e copia
para a área de transferência. Na Vercel: **Settings > Environment Variables >
`JARVIS_SEGREDOS`**.

## Como atualizar

- Mudou código: `git push` (a Vercel publica sozinha)
- Mudou uma chave: rode `scripts\empacotar-alexa-nuvem.bat`, cole o valor novo
  em `JARVIS_SEGREDOS` e clique em **Redeploy**
- Testes: `scripts\testar-alexa-nuvem.bat` (dados falsos, a porta HTTP e,
  com `--real`, Gemini, clima, agenda, notícias e e-mail de verdade)

## Decisões

- **Fuso:** os servidores rodam em UTC; o código fixa `TZ=<-03>3` (Brasília,
  sem horário de verão), que funciona sem o banco de fusos instalado.
- **Tempo:** a Alexa espera ~8 s. As buscas rodam em paralelo (limite de 4 s);
  a IA tem 5,5 s. Se a IA demorar, a Alexa diz "ainda tô pensando" e o "sim"
  busca a resposta.
- **Sem bibliotecas extras para internet no núcleo:** só `urllib`.
- **Princípio mantido:** número, data e horário vêm dos dados. O Gemini só
  responde perguntas livres e resume os assuntos dos e-mails.
