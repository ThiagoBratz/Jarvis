# Integração com a Alexa

"Alexa, pede pro Jarvis ..." no Echo Spot → skill personalizada da Alexa → túnel ngrok → `POST /alexa` no PC (porta 8081) → JARVIS Hub.

## Como funciona

| Peça | Onde | O que faz |
|---|---|---|
| Skill "Jarvis" (pt-BR) | Alexa Developer Console | Entende a frase (modelo em `modelo-interacao.json`) e manda um JSON assinado para o endpoint |
| Túnel ngrok (grátis) | PC | Endereço público fixo `https://<dominio>.ngrok-free.dev` que aponta **só** para a porta 8081 |
| `hub/alexa.py` | PC, 127.0.0.1:8081 | Único endpoint exposto: `POST /alexa`. Sem `/docs`, sem `/api`, sem tela |
| `hub/verificacao.py` | PC | Confere a assinatura da Amazon (certificado, cadeia, Signature-256, horário de até 150 s) |
| `hub/frases.py` | PC | Monta agenda, clima e resumo do dia com os dados reais, sem IA |

## O que dá pra pedir

- "o que eu tenho hoje / amanhã", "como tá o tempo", "resumo do dia" → dados reais, sem IA
- "bom dia" → o briefing começa na tela do monitor (abre o Edge em tela cheia se estiver fechado)
- "quem / o que / qual / como ... ", "me diz ..." → IA local (Ollama) em modo direto, sem ferramentas. Se demorar mais de 5,5 s: "ainda tô pensando, quer que eu fale?" → "sim"

## Segurança

- O túnel só alcança a porta 8081; a tela e os dados (porta 8080) continuam só no PC
- Todo pedido precisa da assinatura da Amazon, do ID da skill e do ID do usuário (travado no meu)
- A IA não tem ferramentas: `shell_exec`, `code_interpreter` e `file_read` foram desligados no `config.toml`
- Segredos em `~/.openjarvis/connectors/alexa.json` (fora do repositório): `skill_id`, `user_id`, `ngrok_dominio`

## Limitações

- O PC precisa estar ligado com o JARVIS rodando (`scripts/iniciar-jarvis.bat` liga Hub + túnel + tela)
- Plano grátis do ngrok: 20 mil pedidos por mês (muito mais do que eu uso)
- Na pergunta direta, a Alexa às vezes não pega a frase livre; aí ela pede pra repetir e a segunda vez funciona

## Testes

`scripts/testar-alexa.bat`: porta 8081 fechada para tudo menos `/alexa`, pedido sem assinatura recusado, respostas com dados reais, IA, assinatura falsa/alterada/velha recusada e segredos fora do Git.
