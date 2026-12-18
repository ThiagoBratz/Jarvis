// JARVIS: cenas que ocupam o centro da tela durante o briefing
// (saudação, escaneio + clima, agenda, e-mail, notícias e resposta da IA).
// Este arquivo só MONTA as cenas; quem decide a ordem e a fala é o app.js.
"use strict";

function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else e.setAttribute(k, v);
  }
  for (const f of filhos.flat()) {
    if (f === null || f === undefined || f === false) continue;
    e.append(f instanceof Node ? f : document.createTextNode(String(f)));
  }
  return e;
}

const svgEl = (tag, attrs = {}) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
};

const iconeClima = (cod, tam = "2x") => `https://openweathermap.org/img/wn/${cod}@${tam}.png`;
const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

const Cenas = (() => {
  const palco = () => document.getElementById("cena");
  let atual = null;

  function abrir(nome, rotulo, ...conteudo) {
    const painel = el("div", { class: `painel painel-${nome}` }, ...conteudo);
    palco().replaceChildren(el("div", { class: "painel-rotulo" }, el("b"), rotulo), painel);
    document.body.classList.add("em-cena");
    document.body.dataset.cena = nome;   // a saudação usa o orbe grande dentro da cena
    atual = nome;
    return painel;
  }

  function fechar() {
    document.body.classList.remove("em-cena");
    delete document.body.dataset.cena;
    atual = null;
    setTimeout(() => { if (!atual) palco().replaceChildren(); }, 700);
  }

  // ------------------------------------------------------- saudação
  function saudacao({ texto, nome, clima, agenda, email, noticias }) {
    const h = new Date().getHours();
    const chips = [];
    if (clima) chips.push(el("span", { class: "chip" }, el("b", {}, `${clima.temperatura}°`), clima.descricao));
    if (agenda) {
      const n = agenda.hoje.length;
      chips.push(el("span", { class: "chip" }, el("b", {}, n), n === 1 ? "compromisso hoje" : "compromissos hoje"));
    }
    if (email) {
      const n = email.total_nao_lidos ?? email.mensagens.length;
      chips.push(el("span", { class: "chip" }, el("b", {}, n), n === 1 ? "e-mail não lido" : "e-mails não lidos"));
    }
    if (noticias) chips.push(el("span", { class: "chip" }, el("b", {}, Math.min(3, noticias.length)), "notícias principais"));
    abrir("saudacao", "Sistema · briefing",
      el("div", { class: "saudacao" },
        el("h1", {}, `${texto}, `, el("em", {}, nome)),
        el("p", {}, "Aqui está como anda o seu dia."),
        el("div", { class: "chips" }, chips)),
      // Lugar do orbe: ele "entra" na cena e fala daqui (CSS: body[data-cena="saudacao"])
      el("div", { class: "lugar-orbe" }, el("span", {}, h >= 6 && h < 18 ? (h < 12 ? "BOM DIA" : "BOA TARDE") : "BOA NOITE")));
  }

  // ---------------------------------------------- clima: escaneio + detalhe
  // Converte latitude/longitude para a posição no "mosaico" de mapas (padrão web).
  function posicaoNoMosaico(lat, lon, z) {
    const n = 2 ** z;
    const rad = (lat * Math.PI) / 180;
    return {
      x: ((lon + 180) / 360) * n,
      y: ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * n,
    };
  }

  // Mapa de satélite da Esri (grátis, sem chave). Monta uma "camada" de quadradinhos
  // (tiles de 256 px) num zoom, centrada no ponto. Duas camadas fazem o efeito de
  // aproximar: a cidade (zoom 12) cresce 8x enquanto o bairro (zoom 15) aparece.
  const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
  function camadaMapa(larg, alt, lat, lon, z, classe, extras = []) {
    const camada = el("div", { class: `mapa-camada ${classe}` });
    const centro = posicaoNoMosaico(lat, lon, z);
    const meiaX = Math.ceil(larg / 512) + 1, meiaY = Math.ceil(alt / 512) + 1;
    const tx0 = Math.floor(centro.x), ty0 = Math.floor(centro.y);
    for (let dx = -meiaX; dx <= meiaX; dx++) {
      for (let dy = -meiaY; dy <= meiaY; dy++) {
        const x = tx0 + dx, y = ty0 + dy;
        const estilo = `left:${(x - centro.x) * 256 + larg / 2}px;top:${(y - centro.y) * 256 + alt / 2}px`;
        camada.append(el("img", { class: "base", style: estilo, alt: "", src: `${ESRI}/World_Imagery/MapServer/tile/${z}/${y}/${x}` }));
        for (const [cls, url] of extras) {
          camada.append(el("img", { class: cls, style: estilo, alt: "", src: url(z, x, y), onerror: "this.remove()" }));
        }
      }
    }
    return camada;
  }

  function montarMapa(caixa, lat, lon, temBairro) {
    const larg = caixa.clientWidth || window.innerWidth * 0.78;
    const alt = caixa.clientHeight || window.innerHeight * 0.61;
    const ruas = ["ruas", (z, x, y) => `${ESRI}/Reference/World_Transportation/MapServer/tile/${z}/${y}/${x}`];
    const nomes = ["nomes", (z, x, y) => `${ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/${z}/${y}/${x}`];
    const nuvens = ["nuvens", (z, x, y) => `/api/mapa/clouds_new/${z}/${x}/${y}.png`];
    if (!temBairro) {   // sem bairro configurado: só a cidade, com nuvens
      caixa.append(camadaMapa(larg, alt, lat, lon, 11, "sozinha", [nomes, nuvens]));
      return;
    }
    caixa.append(camadaMapa(larg, alt, lat, lon, 12, "longe", [nomes, nuvens]));
    caixa.append(camadaMapa(larg, alt, lat, lon, 15, "perto", [ruas, nomes]));
  }

  function graficoHoras(horas) {
    const L = 820, A = 330, mx = 30, topo = 40, base = 50;
    const temps = horas.map((h) => h.temperatura);
    const min = Math.min(...temps) - 1, max = Math.max(...temps) + 1;
    const px = (i) => mx + (i * (L - 2 * mx)) / Math.max(1, horas.length - 1);
    const py = (t) => topo + (1 - (t - min) / (max - min || 1)) * (A - topo - base);
    const svg = svgEl("svg", { viewBox: `0 0 ${L} ${A}`, preserveAspectRatio: "xMidYMid meet" });
    const defs = svgEl("defs");
    const grad = svgEl("linearGradient", { id: "area", x1: 0, y1: 0, x2: 0, y2: 1 });
    grad.append(svgEl("stop", { offset: "0", "stop-color": "rgba(79,216,255,0.45)" }), svgEl("stop", { offset: "1", "stop-color": "rgba(79,216,255,0)" }));
    defs.append(grad);
    svg.append(defs);
    const linha = horas.map((h, i) => `${i ? "L" : "M"}${px(i).toFixed(1)},${py(h.temperatura).toFixed(1)}`).join(" ");
    svg.append(svgEl("path", { d: `${linha} L${px(horas.length - 1)},${A - base} L${px(0)},${A - base} Z`, fill: "url(#area)" }));
    svg.append(svgEl("path", { d: linha, class: "linha-temp" }));
    horas.forEach((h, i) => {
      svg.append(svgEl("circle", { cx: px(i), cy: py(h.temperatura), r: 3.5 }));
      const t = svgEl("text", { x: px(i), y: py(h.temperatura) - 12, "text-anchor": "middle" }); t.textContent = `${h.temperatura}°`;
      const hr = svgEl("text", { x: px(i), y: A - base + 22, "text-anchor": "middle", class: "hora" }); hr.textContent = i === 0 ? "agora" : h.hora;
      const ch = svgEl("text", { x: px(i), y: A - base + 40, "text-anchor": "middle", class: "chuva" }); ch.textContent = `${h.chuva}%`;
      svg.append(t, hr, ch);
    });
    return svg;
  }

  function detalheClima(c) {
    const horas = (c.horas && c.horas.length ? c.horas : c.previsao) || [];
    return el("div", { class: "clima-detalhe" },
      el("div", { class: "cd-agora" },
        el("div", { class: "linha" },
          el("img", { src: iconeClima(c.icone, "4x"), alt: "" }),
          el("div", { class: "cd-temp" }, c.temperatura, el("sup", {}, "°C"))),
        el("div", { class: "cd-desc" }, c.descricao),
        el("div", { class: "cd-cidade" }, c.cidade),
        el("div", { class: "cd-dados" },
          el("div", {}, "Mín / máx", el("b", {}, `${c.minima}° / ${c.maxima}°`)),
          el("div", {}, "Sensação", el("b", {}, `${c.sensacao}°`)),
          el("div", {}, "Umidade", el("b", {}, `${c.umidade}%`)),
          c.vento !== undefined ? el("div", {}, "Vento", el("b", {}, `${c.vento} km/h`)) : null,
          c.nascer ? el("div", {}, "Nascer do sol", el("b", {}, c.nascer)) : null,
          c.por ? el("div", {}, "Pôr do sol", el("b", {}, c.por)) : null)),
      el("div", { class: "cd-grafico" }, el("h4", {}, "PRÓXIMAS 24 HORAS"), horas.length > 1 ? graficoHoras(horas) : el("p", { class: "vazio" }, "Sem previsão.")),
      c.dias && c.dias.length ? el("div", { class: "cd-dias" }, el("h4", {}, "PRÓXIMOS DIAS"),
        el("div", { class: "fila" }, c.dias.map((d) =>
          el("div", { class: "dia" }, el("img", { src: iconeClima(d.icone), alt: "" }),
            el("div", {}, el("strong", {}, d.dia), el("span", {}, `${d.minima}° / ${d.maxima}°`),
              el("small", {}, `${d.descricao} · ${d.chuva}% chuva`)))))) : null);
  }

  // Mostra o escaneio por ~3,2 s e depois o detalhe. Devolve uma Promise que
  // termina quando o detalhe aparece.
  async function clima(c, { escanear = true } = {}) {
    // Com bairro configurado (local.json), o zoom vai até ele; senão, até a cidade
    const alvo = c.mapa && typeof c.mapa.lat === "number" ? c.mapa : (typeof c.lat === "number" ? { lat: c.lat, lon: c.lon } : null);
    const temMapa = escanear && alvo !== null;
    const temBairro = Boolean(c.mapa && c.mapa.nome);
    const mapa = el("div", { class: "mapa" });
    const local = el("div", { class: "local" },
      el("small", {}, "LOCAL IDENTIFICADO"),
      el("strong", {}, temBairro ? c.mapa.nome : c.cidade),
      el("span", {}, temBairro ? `${c.cidade} · ${alvo.lat.toFixed(3)}°, ${alvo.lon.toFixed(3)}°`
        : temMapa ? `${alvo.lat.toFixed(2)}°, ${alvo.lon.toFixed(2)}° · condições atuais` : ""));
    const status = el("div", { class: "escaneio-status" }, "ESCANEANDO CONDIÇÕES ATMOSFÉRICAS");
    const escaneio = el("div", { class: "escaneio" }, mapa, el("div", { class: "tinta" }),
      el("div", { class: "radar" }, el("div", { class: "varredura" }), el("div", { class: "anel" }), el("div", { class: "anel" }), el("div", { class: "anel" }),
        el("div", { class: "eixo h" }), el("div", { class: "eixo v" }), el("div", { class: "mira" })),
      local, status, el("div", { class: "creditos-mapa" }, "Imagens © Esri, Maxar, Earthstar Geographics · OpenWeatherMap"));
    const painel = abrir("clima", "Previsão do tempo", temMapa ? escaneio : null, detalheClima(c));
    if (!temMapa) { painel.classList.add("detalhe"); return; }
    montarMapa(mapa, alvo.lat, alvo.lon, temBairro);
    await esperar(1900);
    local.classList.add("achou");
    status.textContent = `ALVO: ${(temBairro ? `${c.mapa.nome} · ${c.cidade}` : c.cidade).toUpperCase()}`;
    await esperar(1700);
    painel.classList.add("detalhe");
  }

  // ------------------------------------------------------- notícias
  function noticias(lista) {
    const itens = lista.slice(0, 3);
    const slides = itens.map((n) => el("div", { class: "noticia" },
      el("div", { class: `foto ${n.imagem ? "" : "sem"}`, style: n.imagem ? `background-image:url("${n.imagem.replace(/"/g, "%22")}")` : "" }),
      el("div", { class: "sombra" }),
      el("div", { class: "texto" },
        el("span", { class: "fonte" }, `${n.fonte}${n.hora ? " · " + n.hora : ""}`),
        el("h2", {}, n.titulo),
        n.descricao ? el("p", {}, n.descricao) : null)));
    const contador = el("div", { class: "contador" });
    const pontos = el("div", { class: "pontos" }, itens.map(() => el("i")));
    abrir("noticias", "Manchetes do dia", ...slides, contador, pontos);
    const mostrar = (i) => {
      slides.forEach((s, k) => s.classList.toggle("atual", k === i));
      [...pontos.children].forEach((p, k) => p.classList.toggle("atual", k === i));
      contador.replaceChildren(String(i + 1).padStart(2, "0"), el("small", {}, ` / ${String(itens.length).padStart(2, "0")}`));
    };
    mostrar(0);
    return { mostrar, total: itens.length };
  }

  // ------------------------------------------------------- e-mail
  function email(e) {
    const n = e.total_nao_lidos ?? e.mensagens.length;
    abrir("email", "Caixa de entrada · não lidos",
      el("div", { class: "painel-lista" },
        el("div", { class: "pl-lado" },
          el("div", { class: "pl-num" }, n),
          el("div", { class: "pl-legenda" }, n === 1 ? "e-mail não lido" : "e-mails não lidos", el("br"), "caixa de entrada"),
          e.resumo ? el("div", { class: "pl-resumo" }, el("small", {}, "RESUMO DA IA"), e.resumo)
            : e.resumindo ? el("div", { class: "pl-resumo" }, el("small", {}, "RESUMO DA IA"), "Resumindo os assuntos…") : null),
        n ? el("ul", { class: "pl-itens" }, e.mensagens.slice(0, 6).map((m, i) =>
          el("li", { style: `animation-delay:${0.15 + i * 0.12}s` },
            el("div", { class: "quando" }, m.hora),
            el("div", {}, el("strong", {}, m.remetente), el("span", {}, m.assunto)))))
          : el("p", { class: "vazio", style: "align-self:center;font-size:1.3rem" }, "Caixa de entrada em dia. Nada novo por aqui.")));
  }

  // ------------------------------------------------------- agenda
  const SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
  function agenda(a, dia = "hoje") {
    if (dia !== "hoje" && dia !== "amanha") return agendaDoDia(a, dia);
    const item = (e, i) => el("li", { class: e.agora ? "agora" : "", style: `animation-delay:${0.15 + i * 0.1}s` },
      el("div", { class: "quando" }, e.dia_todo ? "dia todo" : e.inicio),
      el("div", {}, el("strong", {}, e.titulo), el("span", {}, e.agora ? `agora · até ${e.fim}` : e.dia_todo ? "" : `até ${e.fim}`)));
    const itens = [];
    const lista = dia === "amanha" ? [] : a.hoje.slice(0, 5);
    lista.forEach((e) => itens.push(item(e, itens.length)));
    if (a.amanha.length && (dia === "amanha" || lista.length < 4)) {
      itens.push(el("li", { class: "separador" }, "AMANHÃ"));
      a.amanha.slice(0, dia === "amanha" ? 6 : 4 - lista.length + 1).forEach((e) => itens.push(item(e, itens.length)));
    }
    const n = dia === "amanha" ? a.amanha.length : a.hoje.length;
    abrir("agenda", "Agenda",
      el("div", { class: "painel-lista" },
        el("div", { class: "pl-lado" },
          el("div", { class: "pl-num" }, n),
          el("div", { class: "pl-legenda" }, n === 1 ? "compromisso" : "compromissos", el("br"), dia === "amanha" ? "amanhã" : "ainda hoje")),
        itens.length ? el("ul", { class: "pl-itens" }, itens) : el("p", { class: "vazio", style: "align-self:center;font-size:1.3rem" }, "Agenda livre.")));
  }

  // Agenda de outro dia ("o que eu tenho domingo?")
  function agendaDoDia(a, iso) {
    const [ano, mes, d] = iso.split("-").map(Number);
    const data = new Date(ano, mes - 1, d);
    const eventos = (a.dias || []).find((x) => x.data === iso)?.eventos;
    const nome = `${SEMANA[data.getDay()]}, ${String(d).padStart(2, "0")}/${String(mes).padStart(2, "0")}`;
    const item = (e, i) => el("li", { style: `animation-delay:${0.15 + i * 0.1}s` },
      el("div", { class: "quando" }, e.dia_todo ? "dia todo" : e.inicio),
      el("div", {}, el("strong", {}, e.titulo), el("span", {}, e.dia_todo ? "" : `até ${e.fim}`)));
    const n = eventos ? eventos.length : 0;
    abrir("agenda", "Agenda",
      el("div", { class: "painel-lista" },
        el("div", { class: "pl-lado" },
          el("div", { class: "pl-num" }, eventos ? n : "–"),
          el("div", { class: "pl-legenda" }, n === 1 ? "compromisso" : "compromissos", el("br"), nome)),
        !eventos ? el("p", { class: "vazio", style: "align-self:center;font-size:1.3rem" }, "Esse dia está longe demais: eu vejo só as próximas duas semanas.")
          : n ? el("ul", { class: "pl-itens" }, eventos.slice(0, 6).map(item))
          : el("p", { class: "vazio", style: "align-self:center;font-size:1.3rem" }, "Agenda livre nesse dia.")));
  }

  // ------------------------------------------------- resposta da IA
  function resposta(pergunta, texto) {
    abrir("resposta", "Resposta",
      el("div", { class: "resposta" }, pergunta ? el("div", { class: "pergunta" }, pergunta) : null, el("p", {}, texto)));
  }

  return { saudacao, clima, noticias, email, agenda, resposta, fechar, get atual() { return atual; } };
})();
