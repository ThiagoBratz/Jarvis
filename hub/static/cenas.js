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

// iconeClima(cod) agora vem de icones.js (ícones próprios em SVG)
const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

const Cenas = (() => {
  const palco = () => document.getElementById("cena");
  let atual = null;

  // Troca de cena com transição: o painel antigo sai (desfoca e encolhe) enquanto
  // o novo entra por cima (foca e assenta), com uma faixa de luz passando.
  function abrir(nome, rotulo, ...conteudo) {
    const p = palco();
    const painel = el("div", { class: `painel painel-${nome}` }, el("div", { class: "varredura-luz" }), ...conteudo);
    for (const velho of p.querySelectorAll(".painel:not(.saindo)")) {
      velho.classList.add("saindo");
      setTimeout(() => velho.remove(), 750);
    }
    let r = p.querySelector(".painel-rotulo");
    if (!r) { r = el("div", { class: "painel-rotulo" }, el("b"), el("span")); p.prepend(r); }
    const texto = r.querySelector("span");
    if (texto.textContent !== rotulo) {
      r.classList.remove("trocando"); void r.offsetWidth; r.classList.add("trocando");
      setTimeout(() => { texto.textContent = rotulo; }, atual ? 220 : 0);
    }
    p.append(painel);
    document.body.classList.add("em-cena");
    document.body.dataset.cena = nome;   // a saudação usa o orbe grande dentro da cena
    if (typeof Orbe !== "undefined" && atual !== nome) Orbe.onda(0.5);
    atual = nome;
    requestAnimationFrame(() => contarNumeros(painel));
    return painel;
  }

  // Números grandes (3 compromissos, 5 e-mails...) sobem de 0 até o valor
  function contarNumeros(raiz) {
    for (const alvo of raiz.querySelectorAll(".pl-num, .cd-temp-num")) {
      const fim = Number(alvo.textContent);
      if (!Number.isFinite(fim) || fim <= 0) continue;
      const inicio = performance.now(), dur = 700 + Math.min(fim, 30) * 15;
      const passo = (t) => {
        const k = Math.min(1, (t - inicio) / dur);
        alvo.textContent = Math.round(fim * (1 - (1 - k) ** 3));
        if (k < 1 && alvo.isConnected) requestAnimationFrame(passo);
      };
      alvo.textContent = "0";
      requestAnimationFrame(passo);
    }
  }

  function fechar() {
    document.body.classList.remove("em-cena");
    delete document.body.dataset.cena;
    atual = null;
    setTimeout(() => { if (!atual) palco().replaceChildren(); }, 800);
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
        el("h1", {}, ...`${texto},`.split(" ").map((w, i) => el("span", { class: "palavra", style: `animation-delay:${0.1 + i * 0.12}s` }, w + " ")),
          el("em", { class: "palavra", style: `animation-delay:${0.1 + texto.split(" ").length * 0.12}s` }, nome)),
        el("p", {}, "Aqui está como anda o seu dia."),
        el("div", { class: "chips" }, chips.map((c, i) => { c.style.animationDelay = `${0.6 + i * 0.1}s`; return c; }))),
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

  // Mapa de satélite da Esri (grátis, sem chave), montado com quadradinhos (tiles).
  // Para ficar NÍTIDO durante o zoom, são várias camadas, uma para cada nível:
  // cada camada só é ampliada até 2x antes da próxima (mais detalhada) cobrir.
  // A camada final usa tiles de um zoom acima desenhados pela metade do tamanho
  // (128 px): o dobro de detalhe, igual tela "retina".
  const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
  const URL_BASE = (z, x, y) => `${ESRI}/World_Imagery/MapServer/tile/${z}/${y}/${x}`;
  const URL_RUAS = (z, x, y) => `${ESRI}/Reference/World_Transportation/MapServer/tile/${z}/${y}/${x}`;
  const URL_NOMES = (z, x, y) => `${ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/${z}/${y}/${x}`;
  const URL_NUVENS = (z, x, y) => `/api/mapa/clouds_new/${z}/${x}/${y}.png`;

  // Uma grade de tiles: zoom do tile (tz), tamanho na tela (ts) e quanto além da
  // área visível ela cobre (folga), para não aparecer borda enquanto cresce.
  function grade(destino, larg, alt, lat, lon, tz, ts, url, classe, folga = 1) {
    const centro = posicaoNoMosaico(lat, lon, tz);
    const meiaX = Math.ceil((larg * folga) / 2 / ts) + 1, meiaY = Math.ceil((alt * folga) / 2 / ts) + 1;
    const tx0 = Math.floor(centro.x), ty0 = Math.floor(centro.y), max = 2 ** tz;
    for (let dx = -meiaX; dx <= meiaX; dx++) {
      for (let dy = -meiaY; dy <= meiaY; dy++) {
        const x = (((tx0 + dx) % max) + max) % max, y = ty0 + dy;
        if (y < 0 || y >= max) continue;
        const estilo = `left:${(tx0 + dx - centro.x) * ts + larg / 2}px;top:${(y - centro.y) * ts + alt / 2}px;width:${ts}px;height:${ts}px`;
        destino.append(el("img", { class: classe, style: estilo, alt: "", decoding: "async", src: url(tz, x, y), onerror: classe === "base" ? null : "this.remove()" }));
      }
    }
  }

  // Lista de camadas do zoom: v = nível de zoom que a camada representa.
  function planoDoMapa(temBairro) {
    return temBairro
      ? { de: 11, ate: 15, camadas: [
          { v: 11, nitida: false, folga: 1, extras: [[URL_NOMES, "nomes"], [URL_NUVENS, "nuvens"]] },
          { v: 13, nitida: false, folga: 1.5, extras: [[URL_NOMES, "nomes"]] },
          { v: 15, nitida: true, folga: 1.2, extras: [[URL_RUAS, "ruas"], [URL_NOMES, "nomes"]] }] }
      : { de: 9, ate: 11, camadas: [
          { v: 9, nitida: false, folga: 1, extras: [[URL_NOMES, "nomes"]] },
          { v: 11, nitida: true, folga: 1.3, extras: [[URL_NOMES, "nomes"], [URL_NUVENS, "nuvens"]] }] };
  }

  function montarMapa(caixa, lat, lon, temBairro, tamanho) {
    const larg = tamanho?.larg || caixa.clientWidth || window.innerWidth * 0.78;
    const alt = tamanho?.alt || caixa.clientHeight || window.innerHeight * 0.61;
    const plano = planoDoMapa(temBairro);
    plano.elementos = plano.camadas.map((c) => {
      const camada = el("div", { class: "mapa-camada" });
      // base: retina (zoom+1 em 128 px) na camada final; normal nas outras
      if (c.nitida) grade(camada, larg, alt, lat, lon, c.v + 1, 128, URL_BASE, "base", c.folga);
      else grade(camada, larg, alt, lat, lon, c.v, 256, URL_BASE, "base", c.folga);
      // ruas e nomes sempre em 256 px (texto no tamanho certo)
      for (const [url, cls] of c.extras) grade(camada, larg, alt, lat, lon, c.v, 256, url, cls, c.folga);
      caixa.append(camada);
      return { ...c, camada };
    });
    return plano;
  }

  // Anima o zoom: z vai de "de" até "ate" com aceleração suave. Cada camada é
  // escalada por 2^(z - v) e aparece quando a anterior já estaria borrada.
  function animarZoom(plano, duracao = 3300) {
    const inicio = performance.now();
    const suave = (k) => (k < 0.5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2);
    return new Promise((fim) => {
      const passo = (t) => {
        const k = Math.min(1, (t - inicio) / duracao);
        const z = plano.de + (plano.ate - plano.de) * suave(k);
        plano.elementos.forEach((c, i) => {
          const escala = 2 ** (z - c.v);
          const opac = i === 0 ? 1 : Math.max(0, Math.min(1, (z - (c.v - 1.3)) / 0.9));
          c.camada.style.transform = `scale(${escala})`;
          c.camada.style.opacity = opac;
          // camada de baixo some quando a de cima já cobre tudo (economiza GPU)
          c.camada.style.visibility = escala > 6 ? "hidden" : "visible";
        });
        if (k < 1 && plano.elementos[0].camada.isConnected) requestAnimationFrame(passo); else fim();
      };
      requestAnimationFrame(passo);
    });
  }

  // Baixa os tiles antes da hora (cache do navegador): o escaneio já abre carregado
  let preCarregado = "";
  function preCarregarMapa(c) {
    const alvo = c && c.mapa && typeof c.mapa.lat === "number" ? c.mapa : (c && typeof c.lat === "number" ? { lat: c.lat, lon: c.lon } : null);
    if (!alvo) return;
    const chave = `${alvo.lat},${alvo.lon},${Boolean(c.mapa && c.mapa.nome)}`;
    if (chave === preCarregado) return;
    preCarregado = chave;
    montarMapa(el("div"), alvo.lat, alvo.lon, Boolean(c.mapa && c.mapa.nome),
      { larg: Math.min(window.innerWidth * 0.78, 1500), alt: window.innerHeight * 0.61 });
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
    const zoom = animarZoom(montarMapa(mapa, alvo.lat, alvo.lon, temBairro));
    await esperar(1900);
    local.classList.add("achou");
    status.textContent = `ALVO: ${(temBairro ? `${c.mapa.nome} · ${c.cidade}` : c.cidade).toUpperCase()}`;
    await zoom;
    await esperar(900);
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
  function agenda(a, dia = "hoje", destaque = null) {
    if (dia !== "hoje" && dia !== "amanha") return agendaDoDia(a, dia, destaque);
    const item = (e, i) => el("li", { class: `${e.agora ? "agora" : ""} ${destaque && e.id === destaque ? "novo" : ""}`, style: `animation-delay:${0.15 + i * 0.1}s` },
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
  function agendaDoDia(a, iso, destaque = null) {
    const [ano, mes, d] = iso.split("-").map(Number);
    const data = new Date(ano, mes - 1, d);
    const eventos = (a.dias || []).find((x) => x.data === iso)?.eventos;
    const nome = `${SEMANA[data.getDay()]}, ${String(d).padStart(2, "0")}/${String(mes).padStart(2, "0")}`;
    const item = (e, i) => el("li", { class: destaque && e.id === destaque ? "novo" : "", style: `animation-delay:${0.15 + i * 0.1}s` },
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

  // ------------------------------------------------- tarefas (Notion)
  function tarefas(d) {
    const abertas = d.tarefas || [];
    const fazendo = abertas.filter((t) => t.status.trim() === "Fazendo");
    abrir("tarefas", "Notion · lista de tarefas",
      el("div", { class: "painel-lista" },
        el("div", { class: "pl-lado" },
          el("div", { class: "pl-num" }, abertas.length),
          el("div", { class: "pl-legenda" }, abertas.length === 1 ? "tarefa aberta" : "tarefas abertas", el("br"),
            `${fazendo.length} em andamento · ${d.contagem?.feito ?? 0} feitas`)),
        abertas.length ? el("ul", { class: "pl-itens" }, abertas.slice(0, 6).map((t, i) =>
          el("li", { class: t.status.trim() === "Fazendo" ? "agora" : "", style: `animation-delay:${0.15 + i * 0.1}s` },
            el("div", { class: "quando" }, t.status.trim() === "Fazendo" ? "fazendo" : "a fazer"),
            el("div", {}, el("strong", {}, t.titulo)))))
          : el("p", { class: "vazio", style: "align-self:center;font-size:1.3rem" }, "Nenhuma tarefa aberta. Lista zerada!")));
  }

  // ------------------------------------------------- resposta da IA
  function resposta(pergunta, texto) {
    abrir("resposta", "Resposta",
      el("div", { class: "resposta" }, pergunta ? el("div", { class: "pergunta" }, pergunta) : null, el("p", {}, texto)));
  }

  return { preCarregarMapa, saudacao, clima, noticias, email, agenda, tarefas, resposta, fechar, get atual() { return atual; } };
})();
