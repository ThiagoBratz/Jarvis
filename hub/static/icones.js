// JARVIS: ícones do clima desenhados aqui (SVG), no lugar das imagens do
// OpenWeatherMap. Recebe o código do OpenWeatherMap ("01d", "10n", "11d"...)
// e devolve uma imagem (data:image/svg+xml) para usar no <img src>.
//
// Códigos: 01 céu limpo · 02 poucas nuvens · 03 nuvens · 04 nublado ·
// 09 chuva forte/garoa · 10 chuva · 11 temporal · 13 neve · 50 neblina.
// "d" = dia (sol), "n" = noite (lua). As animações são leves e lentas.
"use strict";

const IconesClima = (() => {
  const COR = {
    sol: "#FFC94D", solBrilho: "#FFE69A", lua: "#E3EEFF", estrela: "#CFE6FF",
    nuvem: "#DCEAF7", nuvemSombra: "#9FB6CC", nuvemEscura: "#6F859C",
    chuva: "#4FD8FF", raio: "#FFD84D", neve: "#FFFFFF", neblina: "#B9CCDD",
  };

  // Nuvem padrão (caixa 64x64), posicionada com translate/scale
  const NUVEM = "M15 47h32a10 10 0 0 0 1.6-19.9A13.5 13.5 0 0 0 22.6 24.3 9.6 9.6 0 0 0 15 47z";
  const nuvem = (cor, x = 0, y = 0, s = 1, deriva = true) => `
    <g transform="translate(${x} ${y}) scale(${s})">
      <g>${deriva ? `<animateTransform attributeName="transform" type="translate" values="0 0;1.2 0;0 0" dur="6s" repeatCount="indefinite"/>` : ""}
        <path d="${NUVEM}" fill="${cor}"/>
        <path d="${NUVEM}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1"/>
      </g>
    </g>`;

  const sol = (cx = 32, cy = 32, r = 11) => {
    const raios = Array.from({ length: 8 }, (_, i) => {
      const a = (i * Math.PI) / 4;
      const p = (d) => [cx + Math.cos(a) * d, cy + Math.sin(a) * d].map((n) => n.toFixed(2));
      const [x1, y1] = p(r + 4), [x2, y2] = p(r + 9);
      return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
    }).join("");
    return `
      <circle cx="${cx}" cy="${cy}" r="${r + 6}" fill="${COR.sol}" opacity="0.18">
        <animate attributeName="r" values="${r + 5};${r + 8};${r + 5}" dur="4s" repeatCount="indefinite"/>
      </circle>
      <g stroke="${COR.sol}" stroke-width="3" stroke-linecap="round">${raios}
        <animateTransform attributeName="transform" type="rotate" from="0 ${cx} ${cy}" to="360 ${cx} ${cy}" dur="24s" repeatCount="indefinite"/>
      </g>
      <circle cx="${cx}" cy="${cy}" r="${r}" fill="${COR.sol}"/>
      <circle cx="${cx - r * 0.3}" cy="${cy - r * 0.3}" r="${r * 0.45}" fill="${COR.solBrilho}" opacity="0.7"/>`;
  };

  let idMascara = 0;
  const lua = (cx = 32, cy = 32, r = 13, estrelas = true) => {
    const id = `m${idMascara++}`;
    return `
      <defs><mask id="${id}"><rect width="64" height="64" fill="#fff"/>
        <circle cx="${cx + r * 0.55}" cy="${cy - r * 0.35}" r="${r * 0.85}" fill="#000"/></mask></defs>
      <circle cx="${cx}" cy="${cy}" r="${r + 5}" fill="${COR.lua}" opacity="0.12"/>
      <circle cx="${cx}" cy="${cy}" r="${r}" fill="${COR.lua}" mask="url(#${id})"/>
      ${estrelas ? [[50, 14, 1.6, "0s"], [56, 28, 1.1, "1.2s"], [44, 6, 1.0, "2.1s"]].map(([x, y, rr, atraso]) => `
        <circle cx="${x}" cy="${y}" r="${rr}" fill="${COR.estrela}">
          <animate attributeName="opacity" values="1;0.2;1" dur="3s" begin="${atraso}" repeatCount="indefinite"/>
        </circle>`).join("") : ""}`;
  };

  const astro = (noite, cx, cy, r) => (noite ? lua(cx, cy, r, false) : sol(cx, cy, r));

  const gotas = (xs, y0 = 46, cor = COR.chuva) => xs.map((x, i) => `
    <line x1="${x}" y1="${y0}" x2="${x - 2}" y2="${y0 + 7}" stroke="${cor}" stroke-width="2.6" stroke-linecap="round">
      <animate attributeName="opacity" values="0;1;0" dur="1s" begin="${(i * 0.33).toFixed(2)}s" repeatCount="indefinite"/>
      <animateTransform attributeName="transform" type="translate" values="0 -3;-1.5 6" dur="1s" begin="${(i * 0.33).toFixed(2)}s" repeatCount="indefinite"/>
    </line>`).join("");

  const flocos = (xs, y0 = 49) => xs.map((x, i) => `
    <g transform="translate(${x} ${y0})"><g>
      <animateTransform attributeName="transform" type="translate" values="0 -3;1 7" dur="2.4s" begin="${(i * 0.8).toFixed(1)}s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;1;0" dur="2.4s" begin="${(i * 0.8).toFixed(1)}s" repeatCount="indefinite"/>
      <g stroke="${COR.neve}" stroke-width="1.6" stroke-linecap="round">
        <line x1="-3.5" y1="0" x2="3.5" y2="0"/><line x1="-1.75" y1="-3" x2="1.75" y2="3"/><line x1="-1.75" y1="3" x2="1.75" y2="-3"/>
      </g></g></g>`).join("");

  const raio = `
    <path d="M33 41 L26 53 H32 L28 62 L40 48 H34 L38 41 Z" fill="${COR.raio}" stroke="#fff6c7" stroke-width="0.8" stroke-linejoin="round">
      <animate attributeName="opacity" values="1;1;0.15;1;0.3;1;1" keyTimes="0;0.55;0.6;0.65;0.7;0.75;1" dur="3s" repeatCount="indefinite"/>
    </path>`;

  const neblina = [20, 30, 40, 50].map((y, i) => `
    <line x1="${12 + (i % 2) * 4}" y1="${y}" x2="${52 - ((i + 1) % 2) * 4}" y2="${y}" stroke="${COR.neblina}" stroke-width="3.2" stroke-linecap="round" opacity="${0.95 - i * 0.12}">
      <animateTransform attributeName="transform" type="translate" values="0 0;${i % 2 ? -3 : 3} 0;0 0" dur="${5 + i}s" repeatCount="indefinite"/>
    </line>`).join("");

  function desenho(cod) {
    const tipo = String(cod || "").slice(0, 2);
    const noite = String(cod || "").endsWith("n");
    switch (tipo) {
      case "01": return noite ? lua(30, 34, 15) : sol(32, 32, 12);
      case "02": return astro(noite, 24, 22, noite ? 11 : 9) + nuvem(COR.nuvem, 6, 8, 0.9);
      case "03": return nuvem(COR.nuvem, 0, -2, 1);
      case "04": return nuvem(COR.nuvemSombra, 0, -9, 0.78, false) + nuvem(COR.nuvem, 7, 1, 0.88);
      case "09": return nuvem(COR.nuvemSombra, 0, -11, 0.75, false) + nuvem(COR.nuvem, 6, -5, 0.88) + gotas([22, 30, 38, 46], 44);
      case "10": return astro(noite, 22, 18, noite ? 10 : 8) + nuvem(COR.nuvem, 4, -4, 0.95) + gotas([24, 34, 44], 45);
      case "11": return nuvem(COR.nuvemEscura, 0, -11, 0.78, false) + nuvem(COR.nuvemSombra, 6, -6, 0.88) + gotas([22, 46], 44) + raio;
      case "13": return nuvem(COR.nuvem, 2, -6, 0.95) + flocos([22, 33, 44], 50);
      case "50": return neblina;
      default: return noite ? lua(30, 34, 15) : sol(32, 32, 12);
    }
  }

  const cache = new Map();
  function url(cod) {
    if (!cache.has(cod)) {
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="128" height="128">${desenho(cod)}</svg>`;
      cache.set(cod, `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`);
    }
    return cache.get(cod);
  }

  return { url, desenho };
})();

// Mesmo nome e mesmos parâmetros de antes: quem chama não muda ("tam" não importa mais, é vetor)
const iconeClima = (cod, tam) => IconesClima.url(cod);
