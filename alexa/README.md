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

- **"Alexa, abre o Jarvis"** → "Pois não, Thiago?" e o orbe do monitor entra em modo ouvindo. É o **modo conversa**: depois de cada resposta a Alexa continua ouvindo, então dá pra pedir várias coisas seguidas sem repetir "Alexa, pede pro Jarvis". "Valeu", "obrigado" ou "só isso" encerram
- "o que eu tenho hoje / amanhã / domingo / dia 25" (agenda das próximas 2 semanas; o slot é AMAZON.DATE, a Alexa já manda a data), "que horas são", "que dia é hoje" (relógio do PC), "como tá o tempo", "meus e-mails", "as notícias" (só 3 manchetes), "resumo do dia" → dados reais, sem IA. Com a tela aberta, o monitor mostra a cena correspondente enquanto a Alexa fala
- "bom dia" → o briefing começa na tela do monitor (abre o Edge em tela cheia se estiver fechado)
- "quem / o que / qual / como ... ", "me diz ..." → IA local (Ollama) em modo direto, sem ferramentas. Se demorar mais de 5,5 s: "ainda tô pensando, quer que eu fale?" → "sim"

## Ícone (o orbe no Echo Spot)

O Echo Spot (2024) não aceita telas próprias de skill (APL): durante a conversa ele mostra o **ícone** e o nome da skill, e o título do card. Por isso o ícone da skill é o orbe: `icone-512.png` e `icone-108.png` (Developer Console → Distribution → Skill Preview → ícones pequeno e grande).

## "Alexa, abre o Jarvis"

Use "abre" (ou "abrir"). Testado no Echo Spot: com "chama o Jarvis" a Alexa procura um contato chamado Jarvis em vez de abrir a skill.

## Segurança

- O túnel só alcança a porta 8081; a tela e os dados (porta 8080) continuam só no PC
- Todo pedido precisa da assinatura da Amazon, do ID da skill e do ID do usuário (travado no meu)
- A IA não tem ferramentas: `shell_exec`, `code_interpreter` e `file_read` foram desligados no `config.toml`
- Segredos em `~/.openjarvis/connectors/alexa.json` (fora do repositório): `skill_id`, `user_id`, `ngrok_dominio`

## Limitações

- O PC precisa estar ligado com o JARVIS rodando (`scripts/iniciar-jarvis.bat` liga Hub + túnel + tela)
- Plano grátis do ngrok: 20 mil pedidos por mês (muito mais do que eu uso)
- Na pergunta direta, a Alexa às vezes não pega a frase livre; aí ela pede pra repetir e a segunda vez funciona
- Pergunta livre precisa começar com uma palavra de pergunta ("quem", "o que", "qual", "como"...) ou "me diz". É uma regra da Alexa: frase totalmente solta não tem como ser capturada numa skill

## Se a Alexa disser "um problema ocorreu com a resposta da skill"

1. O JARVIS precisa estar ligado no PC (`scripts/iniciar-jarvis.bat`)
2. Abra `https://<dominio>/alexa` no navegador: `{"detail":"Method Not Allowed"}` = túnel ok; página `ERR_NGROK_3200` = túnel caiu
3. Veja `%USERPROFILE%\.openjarvis\ngrok.log`. Se aparecer `unknown flag` ou `unknown version '3'`, o JARVIS pegou o ngrok antigo do winget: rode `scripts/atualizar-ngrok.bat` (baixa o ngrok novo do site oficial para `~/.openjarvis/bin`) e reinicie. O `hub.log` mostra qual ngrok foi usado e a versão

## Testes

`scripts/testar-alexa.bat`: porta 8081 fechada para tudo menos `/alexa`, pedido sem assinatura recusado, respostas com dados reais, IA, assinatura falsa/alterada/velha recusada e segredos fora do Git.
