// JARVIS: tela em tela cheia (orbe + cards + briefing falado)
"use strict";

const $ = (id) => document.getElementById(id);
const NOME = "Thiago";

// ------------------------------------------------------------------ util
function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v; else e.setAttribute(k, v);
  }
  for (const f of filhos) e.append(f instanceof Node ? f : document.createTextNode(f ?? ""));
  return e;
}

async function api(caminho, opcoes) {
  const resp = await fetch(caminho, opcoes);
  const dados = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(dados.detail || `Erro ${resp.status}`);
  return dados;
}

function saudacao() {
  const h = new Date().getHours();
  return h < 12 ? "Bom dia" : h < 18 ? "Boa tarde" : "Boa noite";
}

function setEstado(texto) { $("estado").textContent = texto; }
function estadoParado() { setEstado(`${saudacao()}, ${NOME} · clique no orbe ou aperte espaço`); }

function mostrarCard(id, ...conteudo) {
  const card = $(id);
  card.querySelector(".conteudo").replaceChildren(...conteudo);
  card.classList.add("visivel");
}

// ---------------------------------------------------------------- relógio
function atualizarRelogio() {
  const agora = new Date();
  $("hora").textContent = agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const data = agora.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });
  $("data").textContent = data.charAt(0).toUpperCase() + data.slice(1);
}

// ------------------------------------------------------------------ cards
const icone = (cod, tam = "2x") => `https://openweathermap.org/img/wn/${cod}@${tam}.png`;

let climaAtual = null;

async function carregarClima() {
  try {
    const c = await api("/api/clima");
    climaAtual = c.configurado ? c : null;
    if (!c.configurado) {
      return mostrarCard("card-clima", el("p", { class: "vazio" },
        "Coloque a chave do OpenWeatherMap em .openjarvis\\connectors\\weather.json"));
    }
    mostrarCard("card-clima",
      el("div", { class: "clima-agora" },
        el("img", { src: icone(c.icone, "4x"), alt: "" }),
        el("div", {},
          el("div", { class: "clima-temp" }, `${c.temperatura}°`),
          el("div", { class: "clima-desc" }, `${c.descricao} · ${c.cidade}`))),
      el("div", { class: "clima-extra" },
        el("span", {}, `↓ ${c.minima}°  ↑ ${c.maxima}°`),
        el("span", {}, `Sensação ${c.sensacao}°`),
        el("span", {}, `Umidade ${c.umidade}%`)),
      el("div", { class: "clima-prev" }, ...c.previsao.map((p) =>
        el("div", {}, p.hora, el("img", { src: icone(p.icone), alt: "" }),
          el("b", {}, `${p.temperatura}°`), el("br"), `${p.chuva}% chuva`))));
  } catch (erro) {
    mostrarCard("card-clima", el("p", { class: "vazio" }, `Clima indisponível: ${erro.message}`));
  }
}

async function carregarNoticias() {
  try {
    const { noticias } = await api("/api/noticias");
    if (!noticias.length) {
      return mostrarCard("card-noticias", el("p", { class: "vazio" }, "Nenhuma notícia nas últimas 24 h."));
    }
    mostrarCard("card-noticias", el("ul", { class: "noticias" }, ...noticias.slice(0, 7).map((n) =>
      el("li", {}, n.titulo, el("small", {}, `${n.fonte}${n.hora ? " · " + n.hora : ""}`)))));
  } catch (erro) {
    mostrarCard("card-noticias", el("p", { class: "vazio" }, `Notícias indisponíveis: ${erro.message}`));
  }
}

let agendaAtual = null;

function itemAgenda(e) {
  const quando = e.dia_todo ? "Dia todo" : `${e.inicio}–${e.fim}`;
  return el("li", { class: e.agora ? "agora" : "" }, e.titulo, el("small", {}, e.agora ? `Agora · ${quando}` : quando));
}

async function carregarAgenda() {
  try {
    const a = await api("/api/agenda");
    if (!a.configurado) {
      agendaAtual = null;
      return mostrarCard("card-agenda", el("p", { class: "vazio" },
        "Cole o endereço secreto iCal do Google Agenda em .openjarvis\\connectors\\agenda.json"));
    }
    agendaAtual = a;
    const partes = [];
    if (a.hoje.length) partes.push(el("ul", { class: "agenda" }, ...a.hoje.slice(0, 5).map(itemAgenda)));
    else partes.push(el("p", { class: "vazio" }, "Nada mais para hoje."));
    if (a.amanha.length) {
      partes.push(el("h3", {}, "Amanhã"));
      partes.push(el("ul", { class: "agenda" }, ...a.amanha.slice(0, a.hoje.length ? 2 : 4).map(itemAgenda)));
    }
    mostrarCard("card-agenda", ...partes);
  } catch (erro) {
    mostrarCard("card-agenda", el("p", { class: "vazio" }, `Agenda indisponível: ${erro.message}`));
  }
}

// Frase do clima, montada aqui (sem IA): o modelo pequeno erra números e datas
function fraseClima() {
  const c = climaAtual;
  if (!c) return "";
  const temps = c.previsao.map((p) => p.temperatura);
  const chuva = Math.max(0, ...c.previsao.map((p) => p.chuva));
  let frase = `Agora faz ${c.temperatura} graus em ${c.cidade}, com ${c.descricao}.`;
  if (temps.length) frase += ` Nas próximas horas, entre ${Math.min(...temps)} e ${Math.max(...temps)} graus.`;
  if (chuva >= 30) frase += ` Tem ${chuva}% de chance de chuva, melhor levar guarda-chuva.`;
  return frase;
}

// Frase da agenda, montada aqui (sem IA), para o JARVIS nunca inventar compromisso
function fraseAgenda() {
  if (!agendaAtual) return "";
  const nomes = (lista) => lista.map((e) => (e.dia_todo ? e.titulo : `${e.titulo} às ${e.inicio.replace(":00", "h").replace(":", "h")}`));
  const juntar = (itens) => itens.length > 1 ? `${itens.slice(0, -1).join(", ")} e ${itens.at(-1)}` : itens[0];
  const agora = agendaAtual.hoje.find((e) => e.agora);
  const prefixo = agora ? `Agora é hora de ${agora.titulo}, até as ${agora.fim.replace(":00", "h").replace(":", "h")}. ` : "";
  const hoje = agendaAtual.hoje.filter((e) => !e.agora);
  if (hoje.length) return `${prefixo}Depois, na agenda de hoje ainda tem ${juntar(nomes(hoje.slice(0, 4)))}.`.replace(/^Depois, n/, "N");
  if (agendaAtual.amanha.length) return `${prefixo}${agora ? "Depois disso, hoje" : "Hoje"} a agenda está livre. Amanhã tem ${juntar(nomes(agendaAtual.amanha.slice(0, 3)))}.`;
  return "Sua agenda está livre hoje e amanhã.";
}

// ------------------------------------------------------------------- orbe
const orbe = {
  estado: "parado",   // parado | pensando | falando
  energia: 0.15,      // 0..1, o quanto o orbe "pulsa"
  alvo: 0.15,
  pulso: 0,           // pico rápido quando uma palavra é falada
  rotacao: 0,
  particulas: Array.from({ length: 90 }, () => ({
    angulo: Math.random() * Math.PI * 2,
    raio: 0.55 + Math.random() * 0.45,
    vel: 0.002 + Math.random() * 0.006,
    tam: 0.6 + Math.random() * 1.6,
  })),
};
let analisador = null;
const bufferAudio = new Uint8Array(128);

function desenharOrbe(t) {
  const canvas = $("orbe");
  const dpr = window.devicePixelRatio || 1;
  const lado = canvas.clientWidth * dpr;
  if (canvas.width !== lado) { canvas.width = lado; canvas.height = lado; }
  const ctx = canvas.getContext("2d");
  const c = lado / 2;
  const R = lado * 0.22;

  // Energia: respiração em repouso, nível do áudio quando fala
  let alvo = orbe.estado === "pensando" ? 0.45 : 0.12 + Math.sin(t / 1400) * 0.05;
  if (orbe.estado === "falando") {
    if (analisador) {
      analisador.getByteFrequencyData(bufferAudio);
      const media = bufferAudio.reduce((s, v) => s + v, 0) / bufferAudio.length;
      alvo = 0.25 + (media / 255) * 1.6;
    } else {
      alvo = 0.3 + orbe.pulso * 0.7;
    }
  }
  orbe.pulso *= 0.9;
  orbe.energia += (alvo - orbe.energia) * 0.12;
  const e = orbe.energia;
  orbe.rotacao += orbe.estado === "pensando" ? 0.03 : 0.006 + e * 0.01;

  ctx.clearRect(0, 0, lado, lado);
  ctx.globalCompositeOperation = "lighter";

  // Brilho externo
  const brilho = ctx.createRadialGradient(c, c, R * 0.2, c, c, R * (2.2 + e));
  brilho.addColorStop(0, `rgba(79, 216, 255, ${0.35 + e * 0.3})`);
  brilho.addColorStop(0.4, "rgba(30, 120, 255, 0.12)");
  brilho.addColorStop(1, "rgba(0, 0, 0, 0)");
  ctx.fillStyle = brilho;
  ctx.fillRect(0, 0, lado, lado);

  // Núcleo "líquido": círculo deformado por senos
  ctx.beginPath();
  const pontos = 96;
  for (let i = 0; i <= pontos; i++) {
    const a = (i / pontos) * Math.PI * 2;
    const onda = Math.sin(a * 3 + t / 600) * 0.022 + Math.sin(a * 5 - t / 420) * 0.014 * (1 + e * 3);
    const r = R * (0.82 + e * 0.18 + onda);
    const x = c + Math.cos(a) * r, y = c + Math.sin(a) * r;
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
  }
  const nucleo = ctx.createRadialGradient(c - R * 0.25, c - R * 0.25, R * 0.05, c, c, R);
  nucleo.addColorStop(0, "rgba(230, 250, 255, 0.95)");
  nucleo.addColorStop(0.35, "rgba(79, 216, 255, 0.75)");
  nucleo.addColorStop(1, "rgba(10, 60, 160, 0.25)");
  ctx.fillStyle = nucleo;
  ctx.fill();

  // Anéis girando
  ctx.lineCap = "round";
  const aneis = [
    { r: 1.25, larg: 2, vel: 1, arcos: 3, alfa: 0.7 },
    { r: 1.45, larg: 1, vel: -0.6, arcos: 5, alfa: 0.45 },
    { r: 1.7, larg: 3, vel: 0.35, arcos: 2, alfa: 0.3 },
  ];
  for (const an of aneis) {
    const raio = R * (an.r + e * 0.08);
    ctx.strokeStyle = `rgba(79, 216, 255, ${an.alfa})`;
    ctx.lineWidth = an.larg * (lado / 520);
    for (let k = 0; k < an.arcos; k++) {
      const ini = orbe.rotacao * an.vel + (k / an.arcos) * Math.PI * 2;
      ctx.beginPath();
      ctx.arc(c, c, raio, ini, ini + (Math.PI * 2 / an.arcos) * 0.62);
      ctx.stroke();
    }
  }

  // Partículas em órbita
  for (const p of orbe.particulas) {
    p.angulo += p.vel * (1 + e * 3);
    const r = R * (1.1 + p.raio * (0.9 + e * 0.5));
    const x = c + Math.cos(p.angulo) * r;
    const y = c + Math.sin(p.angulo) * r * 0.92;
    ctx.fillStyle = `rgba(160, 235, 255, ${0.35 + e * 0.4})`;
    ctx.beginPath();
    ctx.arc(x, y, p.tam * (lado / 520), 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over";
  verEventos();
setInterval(verEventos, 2000);
requestAnimationFrame(desenharOrbe);
}

// ------------------------------------------------------------------- fala
function fahrenheitParaCelsius(texto) {
  return texto.replace(/(-?\d+(?:[.,]\d+)?)\s*(?:°|º)?\s*(?:F\b|graus\s+Fahrenheit)/gi, (_, n) =>
    `${Math.round((parseFloat(n.replace(",", ".")) - 32) / 1.8)} graus`);
}

function limparTexto(texto) {
  // O modelo às vezes repete o texto inteiro: fica só a primeira vez de cada parágrafo
  const vistos = new Set();
  texto = texto.split(/\n\s*\n/).filter((p) => {
    const chave = p.trim();
    if (!chave || vistos.has(chave)) return false;
    vistos.add(chave);
    return true;
  }).join("\n\n");
  return fahrenheitParaCelsius(texto)
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^\s*[-*•]\s+/gm, "")
    .replace(/\*{1,2}([^*]+)\*{1,2}/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

function frases(texto) {
  return texto.match(/[^.!?]+[.!?]*/g)?.map((f) => f.trim()).filter(Boolean) ?? [texto];
}

function escolherVoz() {
  const vozes = speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("pt"));
  const preferidas = ["Francisca", "Antonio", "Thalita", "Maria", "Daniel"];
  for (const nome of preferidas) {
    const v = vozes.find((v) => v.name.includes(nome) && v.lang === "pt-BR");
    if (v) return v;
  }
  return vozes.find((v) => v.lang === "pt-BR") || vozes[0] || null;
}

function pararFala() {
  speechSynthesis.cancel();
  const audio = $("audio");
  audio.pause();
  orbe.estado = "parado";
  estadoParado();
}

function falarComNavegador(lista) {
  return new Promise((resolve) => {
    const voz = escolherVoz();
    let i = 0;
    const proxima = () => {
      if (i >= lista.length || orbe.estado !== "falando") return resolve();
      const u = new SpeechSynthesisUtterance(lista[i]);
      u.lang = "pt-BR";
      if (voz) u.voice = voz;
      u.rate = 1.05;
      u.onboundary = () => { orbe.pulso = 1; };
      u.onend = () => { i++; proxima(); };
      u.onerror = () => resolve();
      $("fala").textContent = lista[i];
      speechSynthesis.speak(u);
    };
    proxima();
  });
}

function falarComAudio(lista) {
  return new Promise((resolve) => {
    const audio = $("audio");
    if (!analisador) {
      const ctxAudio = new AudioContext();
      const fonte = ctxAudio.createMediaElementSource(audio);
      analisador = ctxAudio.createAnalyser();
      analisador.fftSize = 256;
      fonte.connect(analisador);
      analisador.connect(ctxAudio.destination);
    }
    audio.src = `/api/briefing/audio?t=${Date.now()}`;
    audio.ontimeupdate = () => {
      if (!audio.duration) return;
      const idx = Math.min(lista.length - 1, Math.floor((audio.currentTime / audio.duration) * lista.length));
      $("fala").textContent = lista[idx];
    };
    audio.onended = resolve;
    audio.onerror = resolve;
    audio.play().catch(resolve);
  });
}

async function falar(briefing) {
  // O clima vem dos dados reais: frases da IA sobre tempo ou temperatura são descartadas
  const sobreClima = /\b(graus|temperatura|frio|calor|chuva|nublado|ensolarado|clima)\b/i;
  let lista = frases(limparTexto(briefing.texto));
  if (climaAtual) lista = lista.filter((f) => !sobreClima.test(f));
  // A saudação já é falada pela tela: tira um "Thiago, boa tarde." repetido da IA
  const soSaudacao = /^[\s,]*(thiago[\s,]*)?(ol[áa]|oi|bom dia|boa tarde|boas tardes|boa noite)[\s,!.]*(thiago)?[\s,!.]*$/i;
  lista = lista.filter((f) => !soSaudacao.test(f));
  // Abertura com dados reais (sem IA); a IA fica só com o resumo das notícias.
  // Só na voz do navegador: um áudio pronto do OpenJarvis não pode ser alterado.
  if (!briefing.audio) {
    const abertura = [`${saudacao()}, ${NOME}.`, fraseClima(), fraseAgenda()].filter(Boolean);
    lista.unshift(...abertura.flatMap(frases));
  }
  orbe.estado = "falando";
  setEstado("Falando · Esc para parar");
  if (briefing.audio) await falarComAudio(lista);
  else await falarComNavegador(lista);
  if (orbe.estado === "falando") { orbe.estado = "parado"; estadoParado(); }
}

// --------------------------------------------------------------- briefing
let ocupado = false;

async function briefing(forcarNovo = false) {
  if (ocupado) return;
  if (orbe.estado === "falando") return pararFala();
  ocupado = true;
  try {
    orbe.estado = "pensando";
    setEstado("Buscando o briefing…");
    let b = await api("/api/briefing");
    if (forcarNovo || !b.disponivel || !b.de_hoje) {
      setEstado("Preparando um briefing novo · pode levar 1 minuto");
      $("fala").textContent = "";
      b = await api("/api/briefing/gerar", { method: "POST" });
      carregarNoticias();
    }
    if (!b.disponivel) throw new Error("o OpenJarvis não devolveu nenhum briefing");
    ocupado = false;
    await falar(b);
  } catch (erro) {
    orbe.estado = "parado";
    setEstado(`Ops: ${erro.message}`);
  } finally {
    ocupado = false;
  }
}

// ------------------------------------------------- recados (ex.: Alexa)
// A cada 2 s a tela pergunta ao Hub se tem recado. "bom_dia" vem da Alexa
// ("Alexa, pede pro Jarvis bom dia") e começa o briefing sem clicar.
async function verEventos() {
  try {
    const { eventos } = await api("/api/eventos");
    if (eventos.some((e) => e.tipo === "bom_dia") && orbe.estado !== "falando" && !ocupado) {
      await Promise.all([carregarClima(), carregarAgenda()]);
      briefing(false);
    }
  } catch { /* Hub fora do ar: tenta de novo no próximo ciclo */ }
}

// ----------------------------------------------------------------- início
$("orbe").addEventListener("click", () => briefing(false));
document.addEventListener("keydown", (ev) => {
  if (ev.code === "Space") { ev.preventDefault(); briefing(false); }
  if (ev.key === "r" || ev.key === "R") briefing(true);
  if (ev.key === "Escape") pararFala();
});
speechSynthesis.onvoiceschanged = () => escolherVoz();

atualizarRelogio();
setInterval(atualizarRelogio, 1000);
estadoParado();
setInterval(() => { if (orbe.estado === "parado" && !ocupado) estadoParado(); }, 60 * 1000);

carregarClima();
carregarNoticias();
carregarAgenda();
setInterval(carregarClima, 15 * 60 * 1000);
setInterval(carregarNoticias, 10 * 60 * 1000);
setInterval(carregarAgenda, 5 * 60 * 1000);
verEventos();
setInterval(verEventos, 2000);
requestAnimationFrame(desenharOrbe);
