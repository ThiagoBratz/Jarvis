// JARVIS: orbe de partículas (esfera 3D desenhada num canvas 2D).
// Estados: parado (respira), pensando (gira rápido), falando (pulsa com a voz),
// ouvindo (contrai e solta ondas, quando o microfone ou a Alexa estão abertos).
"use strict";

const Orbe = (() => {
  const N = 1100;                       // partículas na superfície da esfera
  const pontos = [];
  // Esfera de Fibonacci: pontos bem espalhados, sem "polos" amontoados
  const ouro = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < N; i++) {
    const y = 1 - (i / (N - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const a = ouro * i;
    pontos.push({ x: Math.cos(a) * r, y, z: Math.sin(a) * r, fase: Math.random() * Math.PI * 2, tam: 0.6 + Math.random() * 1.1 });
  }
  // Fiapos que saem da esfera (as "antenas" do orbe do vídeo)
  const fios = Array.from({ length: 70 }, () => {
    const t = Math.random() * Math.PI * 2, u = Math.acos(2 * Math.random() - 1);
    return { x: Math.sin(u) * Math.cos(t), y: Math.cos(u), z: Math.sin(u) * Math.sin(t), comp: 0.08 + Math.random() * 0.2, fase: Math.random() * 6 };
  });

  const s = {
    estado: "parado",
    energia: 0.15, pulso: 0, giroY: 0, giroX: 0.35,
    ondas: [],            // ondas do modo "ouvindo": raio relativo (0..1)
    voz: 0,               // nível do microfone enquanto ouve (0..1)
    canvas: null, ctx: null,
  };

  function nivelDoEstado(t) {
    switch (s.estado) {
      case "pensando": return 0.5 + Math.sin(t / 180) * 0.08;
      case "falando": return 0.32 + s.pulso * 0.75;
      case "ouvindo": return 0.22 + Math.sin(t / 260) * 0.06 + s.voz * 0.6;
      default: return 0.12 + Math.sin(t / 1400) * 0.05;
    }
  }

  function quadro(t) {
    const c = s.canvas;
    const dpr = window.devicePixelRatio || 1;
    const lado = Math.round(c.clientWidth * dpr);
    if (!lado) return requestAnimationFrame(quadro);
    if (c.width !== lado) { c.width = lado; c.height = lado; }
    const ctx = s.ctx;
    const meio = lado / 2;
    const R = lado * 0.3;

    s.pulso *= 0.9;
    s.voz *= 0.85;
    s.energia += (nivelDoEstado(t) - s.energia) * 0.1;
    const e = s.energia;
    const ouvindo = s.estado === "ouvindo";
    s.giroY += s.estado === "pensando" ? 0.025 : 0.0035 + e * 0.006;

    ctx.clearRect(0, 0, lado, lado);
    ctx.globalCompositeOperation = "lighter";

    // Brilho do núcleo
    const cor = ouvindo ? "140, 235, 255" : "79, 190, 255";
    const nucleo = ctx.createRadialGradient(meio, meio, 0, meio, meio, R * (0.9 + e * 0.5));
    nucleo.addColorStop(0, `rgba(235, 250, 255, ${0.85})`);
    nucleo.addColorStop(0.12, `rgba(${cor}, ${0.75 + e * 0.2})`);
    nucleo.addColorStop(0.45, `rgba(30, 110, 255, ${0.16 + e * 0.15})`);
    nucleo.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = nucleo;
    ctx.beginPath(); ctx.arc(meio, meio, R * 1.6, 0, Math.PI * 2); ctx.fill();

    // Partículas da esfera, com rotação e perspectiva
    const cy = Math.cos(s.giroY), sy = Math.sin(s.giroY);
    const cx = Math.cos(s.giroX), sx = Math.sin(s.giroX);
    const escala = lado / 520;
    const contrai = ouvindo ? 0.9 : 1;
    for (const p of pontos) {
      // "respiração" das partículas: cada uma sai e volta da superfície
      const desloca = 1 + Math.sin(t / 700 + p.fase) * 0.025 * (1 + e * 4) + s.pulso * 0.05 * Math.sin(p.fase * 3);
      let x = p.x * desloca, y = p.y * desloca, z = p.z * desloca;
      [x, z] = [x * cy - z * sy, x * sy + z * cy];
      [y, z] = [y * cx - z * sx, y * sx + z * cx];
      const prof = (z + 1.6) / 2.6;            // 0 = fundo, 1 = frente
      const raio = R * contrai * (1 + e * 0.12);
      const px = meio + x * raio, py = meio + y * raio;
      const alfa = 0.12 + prof * prof * 0.8;
      ctx.fillStyle = ouvindo ? `rgba(190, 245, 255, ${alfa})` : `rgba(120, 205, 255, ${alfa})`;
      ctx.fillRect(px, py, p.tam * escala * (0.6 + prof), p.tam * escala * (0.6 + prof));
    }

    // Fiapos para fora (crescem quando fala)
    ctx.lineWidth = 1 * escala;
    for (const f of fios) {
      let x = f.x, y = f.y, z = f.z;
      [x, z] = [x * cy - z * sy, x * sy + z * cy];
      [y, z] = [y * cx - z * sx, y * sx + z * cx];
      if (z < -0.2) continue;
      const raio = R * contrai * (1 + e * 0.12);
      const comp = f.comp * (0.6 + e * 1.6 + Math.sin(t / 500 + f.fase) * 0.2);
      ctx.strokeStyle = `rgba(120, 210, 255, ${0.12 + (z + 1) * 0.18})`;
      ctx.beginPath();
      ctx.moveTo(meio + x * raio, meio + y * raio);
      ctx.lineTo(meio + x * raio * (1 + comp), meio + y * raio * (1 + comp));
      ctx.stroke();
    }

    // Anel fino em volta
    ctx.strokeStyle = `rgba(79, 216, 255, ${0.18 + e * 0.2})`;
    ctx.lineWidth = 1.2 * escala;
    ctx.beginPath(); ctx.arc(meio, meio, R * 1.32, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([4 * escala, 10 * escala]);
    ctx.beginPath(); ctx.arc(meio, meio, R * 1.42, s.giroY, s.giroY + Math.PI * 1.3); ctx.stroke();
    ctx.setLineDash([]);

    // Ondas do modo ouvindo
    if (ouvindo && (!s.ondas.length || s.ondas.at(-1) > 0.33)) s.ondas.push(0);
    s.ondas = s.ondas.map((o) => o + 0.012).filter((o) => o < 1);
    for (const o of s.ondas) {
      ctx.strokeStyle = `rgba(140, 235, 255, ${(1 - o) * 0.5})`;
      ctx.lineWidth = 2 * escala;
      ctx.beginPath(); ctx.arc(meio, meio, R * (1.05 + o * 0.6), 0, Math.PI * 2); ctx.stroke();
    }

    ctx.globalCompositeOperation = "source-over";
    requestAnimationFrame(quadro);
  }

  return {
    iniciar(canvas) {
      s.canvas = canvas;
      s.ctx = canvas.getContext("2d");
      requestAnimationFrame(quadro);
    },
    get estado() { return s.estado; },
    set estado(v) { s.estado = v; document.body.dataset.orbe = v; },
    pulsar() { s.pulso = 1; },
    ouvir(nivel) { s.voz = Math.max(s.voz, nivel); },
  };
})();
