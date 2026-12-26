"use strict";
// Raio-X: tela do app. Só mostra; a única ação sobre arquivos é "Mostrar no Explorer".

const $ = (s, el = document) => el.querySelector(s);
const tela = $("#tela");

const S = {
  tela: "inicio", pasta: 0, modo: "lista", cat: "", destaque: null,
  dupAba: "pastas", esconder: true, dupVer: 150, dupNova: false,
  termo: "", estado: null, cats: {}, pastaAtual: null, dupCache: null,
};

// ------------------------------------------------------------------ formatos
const fmtN = new Intl.NumberFormat("pt-BR");
const fmt1 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
function tam(b) {
  if (b == null) return "—";
  if (b < 1024) return fmtN.format(b) + " B";
  const u = ["KB", "MB", "GB", "TB", "PB"];
  let i = -1;
  do { b /= 1024; i++; } while (b >= 1024 && i < u.length - 1);
  return (b >= 100 ? fmtN.format(Math.round(b)) : fmt1.format(b)) + " " + u[i];
}
const data = (ts) => (ts ? new Date(ts * 1000).toLocaleDateString("pt-BR") : "—");
const dataHora = (ts) => (ts ? new Date(ts * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—");
const plural = (n, s, p) => fmtN.format(n) + " " + (n === 1 ? s : p);
const pct = (x) => Math.round(x * 100) + "%";
function duracao(seg) {
  seg = Math.max(0, Math.round(seg));
  if (seg < 60) return seg + " s";
  const m = Math.floor(seg / 60), s = seg % 60;
  if (m < 60) return m + " min " + String(s).padStart(2, "0") + " s";
  return Math.floor(m / 60) + " h " + String(m % 60).padStart(2, "0") + " min";
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const limpaCaminho = (p) => String(p || "").replace(/^\\\\\?\\UNC\\/, "\\\\").replace(/^\\\\\?\\/, "");
const corCat = (c) => (S.cats[c] ? S.cats[c].cor : "#6e7681");
const nomeCat = (c) => (S.cats[c] ? S.cats[c].nome : c);

// ------------------------------------------------------------------ ícones
const ICONES = {
  casa: '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5h4v5"/>',
  pasta: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5h4.6l2 2.2h8.4A1.5 1.5 0 0 1 21 8.7v9.8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z"/>',
  barras: '<path d="M4 6h16M4 12h11M4 18h6"/>',
  copia: '<rect x="8.5" y="8.5" width="12" height="12" rx="2"/><path d="M15.5 8.5V5a1.5 1.5 0 0 0-1.5-1.5H5A1.5 1.5 0 0 0 3.5 5v9A1.5 1.5 0 0 0 5 15.5h3.5"/>',
  pizza: '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5V12h8.5"/>',
  arquivo: '<path d="M6.5 3h7.5l4.5 4.5V20a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v4.5h4.5"/>',
  abrir: '<path d="M14 4h6v6"/><path d="M20 4 11 13"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  escudo: '<path d="M12 3 5 6v5.5c0 4.2 2.9 8 7 9.5 4.1-1.5 7-5.3 7-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
  lista: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  mapa: '<rect x="3.5" y="3.5" width="17" height="17" rx="1.5"/><path d="M12 3.5v17M12 11h8.5M3.5 14H12"/>',
  subir: '<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>',
  disco: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 14h.01M11 14h6"/>',
  relogio: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  recarregar: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
};
const ic = (n, cls = "i") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONES[n] || ""}</svg>`;

// ------------------------------------------------------------------ servidor
async function api(url, corpo) {
  const op = corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) };
  const r = await fetch(url, op);
  let j = {};
  try { j = await r.json(); } catch (e) { /* vazio */ }
  if (!r.ok) throw new Error(j.erro || "Algo deu errado (" + r.status + ")");
  return j;
}

function aviso(msg, tipo = "erro") {
  const el = $("#aviso");
  el.textContent = msg;
  el.className = "aviso " + tipo;
  el.hidden = false;
  clearTimeout(aviso.t);
  aviso.t = setTimeout(() => (el.hidden = true), 5200);
}

const setTitulo = (t) => { $("#titulo").textContent = t; document.title = t + " · Raio-X"; };
const analisePronta = () => S.estado && S.estado.analise && S.estado.analise.estado === "pronta";

// ------------------------------------------------------------------ navegação entre telas
async function ir(t, extra = {}) {
  Object.assign(S, extra);
  S.tela = t;
  await render();
  tela.scrollTop = 0;
}

function marcarMenu() {
  const pronta = analisePronta();
  document.querySelectorAll("#menu button").forEach((b) => {
    b.classList.toggle("ativo", b.dataset.tela === S.tela);
    b.disabled = b.hasAttribute("data-precisa") && !pronta;
  });
  $("#busca").disabled = !pronta;
}

async function render() {
  const a = S.estado && S.estado.analise;
  if (a && a.estado === "analisando") S.tela = "progresso";
  else if (S.tela === "progresso") S.tela = "inicio";
  if (S.tela !== "inicio" && S.tela !== "progresso" && !analisePronta()) S.tela = "inicio";
  marcarMenu();
  try {
    switch (S.tela) {
      case "progresso": return telaProgresso();
      case "navegar": return await telaNavegar();
      case "maiores": return await telaMaiores();
      case "duplicados": return await telaDuplicados();
      case "tipos": return await telaTipos();
      case "busca": return await telaBusca();
      default: return await telaInicio();
    }
  } catch (e) {
    tela.innerHTML = `<div class="vazio">${esc(e.message)}</div>`;
  }
}

// ------------------------------------------------------------------ lateral
function atualizarLateral() {
  const el = $("#info-analise");
  const a = S.estado && S.estado.analise;
  let html;
  if (!a) {
    html = `<div>Nenhuma análise aberta.</div><div class="fraco">Escolha um disco no Início.</div>`;
  } else if (a.estado === "analisando") {
    html = `<div>Analisando…</div><div class="raiz">${esc(a.raiz)}</div><div>${tam(a.bytes)} · ${plural(a.arquivos, "arquivo", "arquivos")}</div>`;
  } else if (a.estado === "pronta") {
    html = `<div>Análise aberta</div><div class="raiz">${esc(a.raiz)}</div>
      <div>${tam(a.bytes)} · ${plural(a.arquivos, "arquivo", "arquivos")}</div>
      <div class="fraco">Feita em ${dataHora(a.fim)}</div>
      <button class="btn pequeno" data-acao="analisar" ${alvoAnalise(a)}>${ic("recarregar", "i p")} Analisar de novo</button>`;
  } else {
    html = `<div>Análise ${a.estado === "cancelada" ? "cancelada" : "com erro"}.</div><div class="raiz">${esc(a.raiz)}</div>`;
  }
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
}

// Atributos do botão "Analisar de novo": um disco só, ou a lista dos discos analisados juntos.
const alvoAnalise = (a) => (a.raizes && a.raizes.length
  ? `data-raizes="${esc(JSON.stringify(a.raizes))}"`
  : `data-caminho="${esc(a.raiz)}"`);
const etiquetaDisco = (nome) => (nome ? `<span class="etiqueta disco">${esc(nome)}</span>` : "");

// ------------------------------------------------------------------ INÍCIO
async function telaInicio() {
  setTitulo("Início");
  tela.innerHTML = `
    <div class="faixa-segura">${ic("escudo")}<div><strong>Só visualização.</strong> O Raio-X não apaga, não move e não renomeia nada.
      Quando achar algo, clique em <em>Mostrar no Explorer</em> e decida você o que fazer.</div></div>
    <h2>Discos deste computador</h2>
    <div class="grade-discos" id="discos"><div class="carregando">Lendo os discos…</div></div>
    <div id="juntos"></div>
    <div class="linha-botoes"><button class="btn" data-acao="seletor">${ic("pasta")} Analisar uma pasta específica…</button></div>
    <h2>Análises anteriores</h2>
    <div id="recentes"><div class="carregando">…</div></div>`;
  const [d, r] = await Promise.all([api("/api/discos"), api("/api/recentes")]);
  $("#discos").innerHTML = d.discos.length ? d.discos.map((x) => cartaoDisco(x, d.discos.length > 1)).join("") : `<div class="vazio">Nenhum disco encontrado.</div>`;
  if (d.discos.length > 1) {
    $("#juntos").innerHTML = `<div class="linha-botoes"><button class="btn primario" data-acao="analisar-juntos">${ic("copia", "i p")} Analisar os marcados juntos</button></div>
      <p class="nota">Lê os discos marcados de uma vez, para achar o que está repetido de um disco para o outro.</p>`;
  }
  const aberta = analisePronta() ? S.estado.analise.raiz : null;
  $("#recentes").innerHTML = r.analises.length
    ? `<div class="lista-simples">${r.analises.slice(0, 8).map((x) => `
        <div class="item">${ic("relogio")}
          <div class="meio"><strong>${esc(x.raiz)}</strong><span class="suave">${tam(x.bytes)} · ${plural(x.arquivos, "arquivo", "arquivos")} · ${dataHora(x.data)}</span></div>
          ${x.raiz === aberta ? `<button class="btn pequeno" data-acao="tela" data-tela="navegar">Aberta</button>`
            : `<button class="btn pequeno" data-acao="abrir-salva" data-raiz="${esc(x.raiz)}">Abrir</button>`}
          <button class="btn pequeno" data-acao="analisar" ${alvoAnalise(x)}>Analisar de novo</button>
        </div>`).join("")}</div>
       <p class="nota">Abrir mostra a análise como estava naquele dia (é instantâneo). “Analisar de novo” lê o disco outra vez.</p>`
    : `<div class="explica">Nenhuma análise ainda. Escolha um disco acima. Um HD grande pode levar alguns minutos na primeira vez.</div>`;
}

function cartaoDisco(d, podeJuntar) {
  const uso = d.total ? d.usado / d.total : 0;
  const cls = uso > 0.95 ? "lotado" : uso > 0.85 ? "cheio" : "";
  const tipo = { local: "interno", removivel: "removível", rede: "rede" }[d.tipo] || d.tipo;
  return `<div class="cartao">
    <div class="disco-topo">${ic("disco")}<strong>${esc(d.nome)}</strong><span class="etiqueta">${tipo}</span></div>
    <div class="medidor ${cls}"><i style="width:${(uso * 100).toFixed(1)}%"></i></div>
    <div class="disco-info"><span>${tam(d.usado)} usados de ${tam(d.total)}</span><span>${tam(d.livre)} livres</span></div>
    <button class="btn primario" data-acao="analisar" data-caminho="${esc(d.caminho)}">Analisar este disco</button>
    ${podeJuntar ? `<label class="marcar juntar"><input type="checkbox" class="disco-juntar" value="${esc(d.caminho)}" ${d.tipo === "rede" ? "" : "checked"}> Comparar junto</label>` : ""}
  </div>`;
}

// ------------------------------------------------------------------ seletor de pasta
async function abrirSeletor(caminho) {
  const m = $("#modal");
  let r;
  try { r = await api("/api/navegar_pastas?caminho=" + encodeURIComponent(caminho)); }
  catch (e) { aviso(e.message); return; }
  m.innerHTML = `<div class="janela" role="dialog" aria-modal="true" aria-label="Escolher pasta">
    <header><h3>Escolha a pasta para analisar</h3><div class="caminho">${r.caminho ? esc(r.caminho) : "Discos"}</div></header>
    <div class="itens">${r.itens.length ? r.itens.map((x) => `<button data-sel="${esc(x.caminho)}"><span class="ic">${ic(r.caminho ? "pasta" : "disco")}</span>${esc(x.nome)}</button>`).join("")
      : `<div class="vazio">Sem subpastas aqui.</div>`}</div>
    <footer>
      ${r.caminho ? `<button class="btn esq" data-sel="${esc(r.pai || "")}">${ic("subir", "i p")} Voltar</button>` : ""}
      <button class="btn" data-fechar>Cancelar</button>
      <button class="btn primario" data-escolher="${esc(r.caminho)}" ${r.caminho ? "" : "disabled"}>Analisar esta pasta</button>
    </footer></div>`;
  m.hidden = false;
  const p = m.querySelector(".itens button");
  if (p) p.focus();
}
$("#modal").addEventListener("click", (e) => {
  const m = $("#modal");
  if (e.target === m || e.target.closest("[data-fechar]")) { m.hidden = true; return; }
  const s = e.target.closest("[data-sel]");
  if (s) return abrirSeletor(s.dataset.sel);
  const esc_ = e.target.closest("[data-escolher]");
  if (esc_ && esc_.dataset.escolher) { m.hidden = true; analisar(esc_.dataset.escolher); }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#modal").hidden) $("#modal").hidden = true;
});

async function analisar(alvo) {
  try {
    await api("/api/analisar", Array.isArray(alvo) ? { caminhos: alvo } : { caminho: alvo });
    S.pasta = 0; S.dupCache = null; S.destaque = null; S.cat = "";
    S.esperando = true;
    await ciclo();
  } catch (e) { aviso(e.message); }
}

// ------------------------------------------------------------------ PROGRESSO
function telaProgresso() {
  const a = S.estado.analise;
  setTitulo("Analisando");
  if (!$("#p-arq")) {
    tela.innerHTML = `<div class="progresso">
      <div class="radar"></div>
      <h2 id="p-raiz"></h2>
      <div class="numeros">
        <div><b id="p-arq">0</b><span>arquivos</span></div>
        <div><b id="p-tam">0</b><span>encontrados</span></div>
        <div><b id="p-pastas">0</b><span>pastas</span></div>
        <div><b id="p-tempo">0 s</b><span>tempo</span></div>
      </div>
      <div id="p-barra"></div>
      <div class="atual" id="p-atual"></div>
      <button class="btn" data-acao="cancelar">Cancelar</button>
      <p class="suave">O Raio-X está só lendo a lista de arquivos. Nada é aberto ou alterado.</p>
    </div>`;
  }
  $("#p-raiz").textContent = "Analisando " + a.raiz;
  $("#p-arq").textContent = fmtN.format(a.arquivos);
  $("#p-tam").textContent = tam(a.bytes);
  $("#p-pastas").textContent = fmtN.format(a.pastas);
  $("#p-tempo").textContent = duracao(Date.now() / 1000 - a.inicio);
  $("#p-atual").textContent = "\u200E" + limpaCaminho(a.atual);
  if (a.disco && a.disco.usado && /^([A-Za-z]:\\|\/)$/.test(a.raiz)) {
    const f = Math.min(1, a.bytes / a.disco.usado);
    $("#p-barra").innerHTML = `<div class="medidor"><i style="width:${(f * 100).toFixed(1)}%"></i></div><p class="nota">≈ ${pct(f)} do espaço usado do disco</p>`;
  }
}

// ------------------------------------------------------------------ NAVEGAR
async function telaNavegar() {
  const p = await api("/api/pasta?id=" + S.pasta);
  S.pastaAtual = p;
  setTitulo(p.id === 0 ? p.nome : p.nome);
  const migalhas = p.migalhas.map((m) => `<button data-acao="entrar" data-id="${m.id}" title="${esc(m.nome)}">${esc(m.nome)}</button>`).join('<span class="sep">›</span>');
  const total = p.tamanho || 1;
  const tipos = p.tipos.filter((t) => t.tamanho > 0);
  const barra = tipos.map((t) => `<i style="width:${(t.tamanho / total * 100).toFixed(2)}%;--c:${corCat(t.id)}" title="${esc(nomeCat(t.id))}: ${tam(t.tamanho)}"></i>`).join("");
  const legenda = tipos.slice(0, 7).map((t) => `<span><i class="ponto" style="--c:${corCat(t.id)}"></i>${esc(nomeCat(t.id))} ${tam(t.tamanho)}</span>`).join("");

  tela.innerHTML = `
    <div class="migalhas">${migalhas}</div>
    <div class="cabecalho-pasta">
      <div><div class="grande num">${tam(p.tamanho)}</div>
        <div class="suave">${plural(p.arquivos, "arquivo", "arquivos")} · ${plural(p.subpastas, "pasta", "pastas")} aqui dentro${p.modificado ? " · arquivo mais recente de " + data(p.modificado) : ""}</div></div>
      <div class="acoes">
        ${p.id !== 0 ? `<button class="btn" data-acao="entrar" data-id="${p.migalhas[p.migalhas.length - 2].id}">${ic("subir", "i p")} Subir</button>` : ""}
        <div class="segmentado" role="group" aria-label="Visualização">
          <button data-acao="modo" data-modo="lista" class="${S.modo === "lista" ? "ativo" : ""}">${ic("lista", "i p")} Lista</button>
          <button data-acao="modo" data-modo="mapa" class="${S.modo === "mapa" ? "ativo" : ""}">${ic("mapa", "i p")} Mapa</button>
        </div>
        ${p.id === 0 && (S.estado.analise.raizes || []).length ? "" : `<button class="btn" data-acao="mostrar" data-tipo="pasta" data-id="${p.id}">${ic("abrir", "i p")} Mostrar no Explorer</button>`}
      </div>
    </div>
    ${tipos.length ? `<div class="barra-tipos">${barra}</div><div class="legenda">${legenda}</div>` : ""}
    <div id="conteudo"></div>`;

  const cont = $("#conteudo");
  if (!p.itens.length) {
    cont.innerHTML = `<div class="vazio">Pasta vazia${p.id === 0 ? "" : " ou sem permissão de leitura"}.</div>`;
    return;
  }
  if (S.modo === "mapa") {
    cont.innerHTML = `<div class="mapa" id="mapa"></div><p class="nota">Cada bloco é proporcional ao tamanho. Clique numa pasta para entrar.</p>`;
    desenharMapa();
    return;
  }
  const maior = p.itens[0].tamanho || 1;
  let linhas = p.itens.map((it) => linhaItem(it, maior, total)).join("");
  if (p.nao_contado) {
    linhas += `<div class="linha info"><span class="ic">${ic("escudo")}</span><span class="nome">Sistema, lixeira e pastas sem acesso<small>espaço usado no disco que o Windows não deixa listar</small></span>
      <span class="barrinha"><i style="width:${Math.min(100, p.nao_contado / maior * 100).toFixed(1)}%;--c:#555"></i></span>
      <span class="tam">${tam(p.nao_contado)}</span><span class="qtd"></span><span class="data"></span><span></span></div>`;
  }
  cont.innerHTML = `<div class="tabela">
    <div class="linha cab"><span></span><span>Nome</span><span></span><span class="tam">Tamanho</span><span class="qtd">Arquivos</span><span class="data">Modificado</span><span></span></div>
    ${linhas}</div>
    ${p.total_itens > p.itens.length ? `<p class="nota">Mostrando os ${fmtN.format(p.itens.length)} maiores de ${fmtN.format(p.total_itens)} itens.</p>` : ""}`;
  if (S.destaque != null) {
    const d = cont.querySelector(`[data-arquivo="${S.destaque}"]`);
    if (d) { d.classList.add("destaque"); d.scrollIntoView({ block: "center" }); }
    S.destaque = null;
  }
}

function linhaItem(it, maior, total) {
  const larg = Math.max(0.4, (it.tamanho / maior) * 100).toFixed(1);
  const parte = total ? Math.round((it.tamanho / total) * 100) : 0;
  if (it.tipo === "pasta") {
    return `<div class="linha clicavel" role="button" tabindex="0" data-acao="entrar" data-id="${it.id}" title="${esc(it.nome)} · ${parte}% desta pasta">
      <span class="ic">${ic("pasta")}</span>
      <span class="nome">${esc(it.nome)}${it.sem_acesso ? '<small>sem permissão de leitura</small>' : ""}</span>
      <span class="barrinha"><i style="width:${larg}%"></i></span>
      <span class="tam">${tam(it.tamanho)}</span>
      <span class="qtd">${fmtN.format(it.arquivos)}</span>
      <span class="data">${data(it.modificado)}</span>
      <button class="mostrar" data-acao="mostrar" data-tipo="pasta" data-id="${it.id}" title="Mostrar no Explorer">${ic("abrir", "i p")}<span>Mostrar</span></button>
    </div>`;
  }
  return `<div class="linha" data-arquivo="${it.id}" title="${esc(it.nome)} · ${parte}% desta pasta">
    <span class="ic arq" style="--c:${corCat(it.cat)}">${ic("arquivo")}</span>
    <span class="nome">${esc(it.nome)}</span>
    <span class="barrinha"><i style="width:${larg}%;--c:${corCat(it.cat)}"></i></span>
    <span class="tam">${tam(it.tamanho)}</span>
    <span class="qtd"></span>
    <span class="data">${data(it.modificado)}</span>
    <button class="mostrar" data-acao="mostrar" data-tipo="arquivo" data-id="${it.id}" title="Mostrar no Explorer">${ic("abrir", "i p")}<span>Mostrar</span></button>
  </div>`;
}

// Mapa (treemap "squarified")
function quadricular(itens, x, y, w, h) {
  const saida = [];
  let resto = itens.slice();
  while (resto.length && w > 0 && h > 0) {
    const soma = resto.reduce((a, b) => a + b.v, 0);
    const escala = (w * h) / soma;
    const lado = Math.min(w, h);
    const pior = (lin) => {
      const areas = lin.map((z) => z.v * escala);
      const s = areas.reduce((a, b) => a + b, 0);
      const mx = Math.max(...areas), mn = Math.min(...areas);
      return Math.max((lado * lado * mx) / (s * s), (s * s) / (lado * lado * mn));
    };
    const linha = [resto[0]];
    let i = 1;
    while (i < resto.length && pior([...linha, resto[i]]) <= pior(linha)) { linha.push(resto[i]); i++; }
    const area = linha.reduce((a, b) => a + b.v * escala, 0);
    const grossura = area / lado;
    let off = 0;
    for (const it of linha) {
      const comp = (it.v * escala) / grossura;
      if (w >= h) saida.push({ it, x, y: y + off, w: grossura, h: comp });
      else saida.push({ it, x: x + off, y, w: comp, h: grossura });
      off += comp;
    }
    if (w >= h) { x += grossura; w -= grossura; } else { y += grossura; h -= grossura; }
    resto = resto.slice(i);
  }
  return saida;
}

function desenharMapa() {
  const el = $("#mapa");
  const p = S.pastaAtual;
  if (!el || !p) return;
  let lista = p.itens.filter((x) => x.tamanho > 0).map((x) => ({ ...x, v: x.tamanho }));
  const MAX = 90;
  if (lista.length > MAX) {
    const resto = lista.slice(MAX);
    const v = resto.reduce((a, b) => a + b.v, 0);
    lista = lista.slice(0, MAX);
    lista.push({ tipo: "resto", nome: plural(resto.length, "item menor", "itens menores"), v, tamanho: v });
    lista.sort((a, b) => b.v - a.v);
  }
  const W = el.clientWidth, H = el.clientHeight;
  let n = 0;
  el.innerHTML = quadricular(lista, 0, 0, W, H).map((r) => {
    const it = r.it;
    const tom = n++ % 5;
    const cor = it.tipo === "pasta" ? `hsl(${214 + tom * 6} ${58 - tom * 5}% ${50 - tom * 4}%)` : it.tipo === "resto" ? "#3f3f46" : corCat(it.cat);
    const texto = r.w > 64 && r.h > 32 ? `<span>${esc(it.nome)}</span><small>${tam(it.tamanho)}</small>` : "";
    const attrs = it.tipo === "pasta" ? `data-acao="entrar" data-id="${it.id}"` : "";
    return `<div class="bloco ${it.tipo}" ${attrs} style="left:${r.x.toFixed(1)}px;top:${r.y.toFixed(1)}px;width:${r.w.toFixed(1)}px;height:${r.h.toFixed(1)}px;--c:${cor}" title="${esc(it.nome)} · ${tam(it.tamanho)}">${texto}</div>`;
  }).join("");
}
let redim;
window.addEventListener("resize", () => { clearTimeout(redim); redim = setTimeout(() => { if (S.tela === "navegar" && S.modo === "mapa") desenharMapa(); }, 150); });

// Cabeçalho "Em: pasta" das telas que olham a pasta atual
function localAtual(p) {
  return `<div class="local-atual">${ic("pasta")}<span>Em</span><strong>${esc(p.caminho)}</strong>
    ${p.id !== 0 ? `<button class="link" data-acao="local-raiz">ver a análise toda</button>` : ""}
    <span class="fraco">· para olhar outra pasta, entre nela em Navegar</span></div>`;
}

// ------------------------------------------------------------------ MAIORES
async function telaMaiores() {
  setTitulo("Maiores arquivos");
  const [r, t] = await Promise.all([
    api(`/api/maiores?id=${S.pasta}&cat=${encodeURIComponent(S.cat)}&limite=300`),
    api(`/api/tipos?id=${S.pasta}`),
  ]);
  const chips = [`<button class="chip ${S.cat === "" ? "ativo" : ""}" data-acao="cat" data-cat="">Todos</button>`]
    .concat(t.categorias.map((c) => `<button class="chip ${S.cat === c.id ? "ativo" : ""}" data-acao="cat" data-cat="${c.id}"><i class="ponto" style="--c:${corCat(c.id)}"></i>${esc(nomeCat(c.id))}</button>`)).join("");
  const maior = r.arquivos.length ? r.arquivos[0].tamanho || 1 : 1;
  tela.innerHTML = `${localAtual(r.pasta)}
    <div class="chips">${chips}</div>
    ${r.arquivos.length ? `<div class="tabela">
      <div class="linha cab"><span></span><span>Arquivo e pasta onde está</span><span></span><span class="tam">Tamanho</span><span class="qtd"></span><span class="data">Modificado</span><span></span></div>
      ${r.arquivos.map((it) => `<div class="linha">
        <span class="ic arq" style="--c:${corCat(it.cat)}">${ic("arquivo")}</span>
        <span class="nome">${esc(it.nome)}<small><button class="link" data-acao="ir-arquivo" data-pasta="${it.pasta_id}" data-id="${it.id}" title="${esc(it.pasta)}">\u200E${esc(it.pasta)}</button></small></span>
        <span class="barrinha"><i style="width:${Math.max(0.5, it.tamanho / maior * 100).toFixed(1)}%;--c:${corCat(it.cat)}"></i></span>
        <span class="tam">${tam(it.tamanho)}</span><span class="qtd"></span>
        <span class="data">${data(it.modificado)}</span>
        <button class="mostrar" data-acao="mostrar" data-tipo="arquivo" data-id="${it.id}" title="Mostrar no Explorer">${ic("abrir", "i p")}<span>Mostrar</span></button>
      </div>`).join("")}</div>
      <p class="nota">Os ${fmtN.format(r.arquivos.length)} maiores${S.cat ? " deste tipo" : ""}.</p>`
    : `<div class="vazio">Nenhum arquivo aqui.</div>`}`;
}

// ------------------------------------------------------------------ TIPOS
async function telaTipos() {
  setTitulo("Tipos de arquivo");
  const t = await api(`/api/tipos?id=${S.pasta}`);
  const total = t.pasta.tamanho || 1;
  const maior = t.categorias.length ? t.categorias[0].tamanho || 1 : 1;
  tela.innerHTML = `${localAtual(t.pasta)}
    <div class="tabela">${t.categorias.map((c) => `<div class="linha-tipo">
      <i class="ponto" style="--c:${corCat(c.id)}"></i><strong>${esc(nomeCat(c.id))}</strong>
      <span class="barrinha"><i style="width:${Math.max(0.5, c.tamanho / maior * 100).toFixed(1)}%;--c:${corCat(c.id)}"></i></span>
      <span class="tam">${tam(c.tamanho)}</span><span class="qtd">${plural(c.quantidade, "arquivo", "arquivos")}</span><span class="pc">${pct(c.tamanho / total)}</span>
    </div>`).join("") || `<div class="vazio">Nenhum arquivo aqui.</div>`}</div>
    <h2>Por extensão</h2>
    <div class="tabela">${t.extensoes.map((e) => `<div class="linha-tipo">
      <i class="ponto" style="--c:${corCat(e.cat)}"></i><span>.${esc(e.ext)}</span>
      <span class="barrinha"><i style="width:${Math.max(0.5, e.tamanho / maior * 100).toFixed(1)}%;--c:${corCat(e.cat)}"></i></span>
      <span class="tam">${tam(e.tamanho)}</span><span class="qtd">${plural(e.quantidade, "arquivo", "arquivos")}</span><span class="pc">${pct(e.tamanho / total)}</span>
    </div>`).join("")}</div>
    <p class="nota">Clique em Maiores arquivos e escolha um tipo para ver quais são.</p>`;
}

// ------------------------------------------------------------------ BUSCA
async function telaBusca() {
  setTitulo("Busca: " + S.termo);
  tela.innerHTML = `<div class="carregando">Procurando…</div>`;
  const r = await api("/api/buscar?q=" + encodeURIComponent(S.termo));
  if (!r.itens.length) { tela.innerHTML = `<div class="vazio">Nada com “${esc(S.termo)}” no nome.</div>`; return; }
  const maior = Math.max(...r.itens.map((x) => x.tamanho), 1);
  tela.innerHTML = `<p class="suave">${plural(r.total_pastas, "pasta", "pastas")} e ${plural(r.total_arquivos, "arquivo", "arquivos")} com “${esc(S.termo)}” no nome${r.total_arquivos > 500 ? " (mostrando os 500 maiores arquivos)" : ""}.</p>
    <div class="tabela">${r.itens.map((it) => {
      const cor = it.tipo === "pasta" ? "var(--pasta)" : corCat(it.cat);
      const onde = it.tipo === "pasta" ? it.caminho : it.pasta;
      const acao = it.tipo === "pasta" ? `data-acao="entrar" data-id="${it.id}"` : `data-acao="ir-arquivo" data-pasta="${it.pasta_id}" data-id="${it.id}"`;
      return `<div class="linha clicavel" role="button" tabindex="0" ${acao}>
        <span class="ic ${it.tipo === "pasta" ? "" : "arq"}" style="--c:${cor}">${ic(it.tipo === "pasta" ? "pasta" : "arquivo")}</span>
        <span class="nome">${esc(it.nome)}<small>${esc(onde)}</small></span>
        <span class="barrinha"><i style="width:${Math.max(0.5, it.tamanho / maior * 100).toFixed(1)}%;--c:${cor}"></i></span>
        <span class="tam">${tam(it.tamanho)}</span>
        <span class="qtd">${it.tipo === "pasta" ? fmtN.format(it.arquivos) : ""}</span>
        <span class="data">${data(it.modificado)}</span>
        <button class="mostrar" data-acao="mostrar" data-tipo="${it.tipo}" data-id="${it.id}" title="Mostrar no Explorer">${ic("abrir", "i p")}<span>Mostrar</span></button>
      </div>`;
    }).join("")}</div>`;
}

// ------------------------------------------------------------------ DUPLICADOS
async function telaDuplicados() {
  setTitulo("Duplicados");
  const d = await api("/api/duplicados");
  const prog = d.progresso;
  if (prog && prog.estado === "buscando") return dupProgresso(prog);
  if (!prog || S.dupNova || prog.estado !== "pronta") return dupOpcoes(prog);
  S.dupCache = d.resultado;
  dupResultado();
}

function dupOpcoes(prog) {
  const a = S.estado.analise;
  const modo = (prog && prog.modo) || "rapido";
  const minimo = (prog && prog.minimo) || 1048576;
  const varios = (a.raizes || []).length > 1;
  const entre = prog ? prog.so_entre_discos : true;
  const opcoesMin = [[102400, "100 KB"], [1048576, "1 MB"], [10485760, "10 MB"], [104857600, "100 MB"], [1073741824, "1 GB"]];
  tela.innerHTML = `<div class="painel">
    <div class="local-atual">${ic("disco")}<span>Em</span><strong>${esc(a.raiz)}</strong><span class="fraco">(análise toda)</span></div>
    ${prog && prog.estado === "erro" ? `<div class="aviso-inline explica">A busca anterior deu erro: ${esc(prog.erro)}</div>` : ""}
    <div class="opcoes-modo">
      <label class="opcao"><input type="radio" name="modo" value="rapido" ${modo === "rapido" ? "checked" : ""}>
        <div><strong>Rápido: mesmo nome e mesmo tamanho</strong>
        <span>Instantâneo e não abre nenhum arquivo. Ótimo para achar trabalhos copiados duas ou três vezes.</span></div></label>
      <label class="opcao"><input type="radio" name="modo" value="conteudo" ${modo === "conteudo" ? "checked" : ""}>
        <div><strong>Pelo conteúdo: confere um pedaço de cada arquivo</strong>
        <span>Mais lento: lê o início, o meio e o fim dos arquivos que têm o mesmo tamanho (só leitura). Acha também cópias que foram renomeadas. Da segunda vez é bem mais rápido.</span></div></label>
    </div>
    ${varios ? `<label class="marcar"><input type="checkbox" id="dup-entre" ${entre ? "checked" : ""}> Só o que está em mais de um disco</label><br>` : ""}
    <label class="campo">Ignorar arquivos menores que
      <select id="dup-min">${opcoesMin.map(([v, t]) => `<option value="${v}" ${v === minimo ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    <div class="linha-botoes">
      <button class="btn primario" data-acao="dup-buscar">${ic("copia", "i p")} Procurar duplicados</button>
      ${prog && prog.estado === "pronta" ? `<button class="btn" data-acao="dup-voltar">Ver o resultado anterior</button>` : ""}
    </div>
  </div>`;
}

function dupProgresso(prog) {
  const f = prog.total ? prog.feito / prog.total : 0;
  const html = `<div class="progresso">
    <div class="radar"></div>
    <h2>${esc(prog.fase)}…</h2>
    ${prog.total ? `<div class="medidor"><i style="width:${(f * 100).toFixed(1)}%"></i></div>
      <p class="suave num">${fmtN.format(prog.feito)} de ${fmtN.format(prog.total)} arquivos conferidos · ${duracao(Date.now() / 1000 - prog.inicio)}</p>` : ""}
    <button class="btn" data-acao="cancelar">Cancelar</button>
    <p class="suave">Só leitura: nenhum arquivo é alterado.</p></div>`;
  tela.innerHTML = html;
}

function dupResultado() {
  const r = S.dupCache;
  const modo = r.modo === "conteudo" ? "pelo conteúdo" : "por nome e tamanho";
  const arquivos = S.esconder ? r.arquivos.filter((g) => !g.em_pasta_repetida) : r.arquivos;
  tela.innerHTML = `
    <div class="resumo-cartoes">
      <div class="cartao destaque"><span>Espaço ocupado por cópias</span><b>${tam(r.total_desperdicio)}</b><span>${r.so_entre_discos ? "somando as cópias nos discos comparados" : "é o que sobraria se cada arquivo existisse uma vez só"}</span></div>
      <div class="cartao"><span>Pastas repetidas</span><b>${fmtN.format(r.total_pastas)}</b><span>trabalhos copiados inteiros ou quase</span></div>
      <div class="cartao"><span>Arquivos com cópia</span><b>${fmtN.format(r.total_grupos)}</b><span>${plural(r.total_copias, "cópia a mais", "cópias a mais")}</span></div>
    </div>
    <div class="explica">${r.so_entre_discos ? "<strong>Só o que está em mais de um disco.</strong> A cópia no outro disco pode ser o seu único backup.<br>" : ""}Busca ${modo}, ignorando arquivos menores que ${tam(r.minimo)} (levou ${duracao(r.duracao)}).
      <strong>Antes de apagar qualquer coisa, abra as duas pastas</strong> e confira qual é a cópia: o Raio-X só aponta onde estão.
      ${r.sem_leitura ? `<br>${plural(r.sem_leitura, "arquivo não pôde ser lido", "arquivos não puderam ser lidos")} (sem permissão ou em uso).` : ""}
      <div class="linha-botoes"><button class="btn pequeno" data-acao="dup-nova">Nova busca</button></div></div>
    <div class="abas" role="tablist">
      <button data-acao="dup-aba" data-aba="pastas" class="${S.dupAba === "pastas" ? "ativo" : ""}">Pastas repetidas (${fmtN.format(r.total_pastas)})</button>
      <button data-acao="dup-aba" data-aba="arquivos" class="${S.dupAba === "arquivos" ? "ativo" : ""}">Arquivos repetidos (${fmtN.format(r.total_grupos)})</button>
    </div>
    <div id="dup-lista"></div>`;
  const el = $("#dup-lista");
  if (S.dupAba === "pastas") {
    el.innerHTML = r.pastas.length ? r.pastas.slice(0, S.dupVer).map(cartaoPastaDup).join("") + maisBotao(r.pastas.length)
      : `<div class="vazio">Nenhuma pasta repetida (com mais de 50 MB em comum).</div>`;
  } else {
    el.innerHTML = `<label class="marcar"><input type="checkbox" id="esconder" ${S.esconder ? "checked" : ""}> Esconder arquivos que já aparecem nas pastas repetidas</label>` +
      (arquivos.length ? arquivos.slice(0, S.dupVer).map(cartaoArquivoDup).join("") + maisBotao(arquivos.length)
        : `<div class="vazio">Nenhum arquivo repetido${S.esconder ? " fora das pastas repetidas" : ""}.</div>`) +
      (r.arquivos.length < r.total_grupos ? `<p class="nota">Mostrando os ${fmtN.format(r.arquivos.length)} grupos que mais ocupam espaço.</p>` : "");
  }
}

const maisBotao = (n) => (n > S.dupVer ? `<div class="linha-botoes"><button class="btn" data-acao="dup-mais">Mostrar mais (${fmtN.format(n - S.dupVer)} restantes)</button></div>` : "");

function lugarPasta(p, mostrarPct) {
  return `<div class="dup-lugar"><span class="ic">${ic("pasta")}</span>
    <div class="dup-caminho">${etiquetaDisco(p.disco)}<button class="link" data-acao="entrar" data-id="${p.id}" title="${esc(p.caminho)}">\u200E${esc(p.caminho)}</button>
      <small>${plural(p.arquivos, "arquivo", "arquivos")} · arquivo mais recente de ${data(p.modificado)}${mostrarPct ? ` · ${pct(p.pct)} dela tem cópia na outra` : ""}</small></div>
    <span class="tam">${tam(p.tamanho)}</span>
    <button class="mostrar" data-acao="mostrar" data-tipo="pasta" data-id="${p.id}">${ic("abrir", "i p")}<span>Mostrar</span></button></div>`;
}

function cartaoPastaDup(g) {
  if (g.tipo === "identicas") {
    return `<div class="cartao-dup"><div class="dup-topo"><span class="selo identicas">Cópia idêntica</span>
      <strong>${esc(g.pastas[0].rotulo)} · ${g.pastas.length} lugares · ${tam(g.comum)} cada</strong>
      <span class="desp">${tam(g.desperdicio)} em cópias</span></div>
      ${g.pastas.map((p) => lugarPasta(p, false)).join("")}</div>`;
  }
  return `<div class="cartao-dup"><div class="dup-topo"><span class="selo parecidas">Quase iguais</span>
    <strong>${esc(g.pastas[0].rotulo)} e ${esc(g.pastas[1].rotulo)} · ${tam(g.comum)} em comum</strong>
    <span class="desp">${tam(g.desperdicio)} repetidos</span></div>
    ${g.pastas.map((p) => lugarPasta(p, true)).join("")}</div>`;
}

function cartaoArquivoDup(g) {
  return `<div class="cartao-dup"><div class="dup-topo"><span class="selo arquivo"><i class="ponto" style="--c:${corCat(g.cat)}"></i> ${esc(nomeCat(g.cat))}</span>
    <strong>${esc(g.copias[0].nome)} · ${g.copias.length} cópias · ${tam(g.tamanho)} cada</strong>
    <span class="desp">${tam(g.desperdicio)} a mais</span></div>
    ${g.copias.map((c) => `<div class="dup-lugar"><span class="ic">${ic("arquivo")}</span>
      <div class="dup-caminho">${etiquetaDisco(c.disco)}<button class="link" data-acao="ir-arquivo" data-pasta="${c.pasta_id}" data-id="${c.id}" title="${esc(c.pasta)}">\u200E${esc(c.pasta)}</button>
        <small>${esc(c.nome)} · modificado em ${data(c.modificado)}</small></div>
      <span class="tam"></span>
      <button class="mostrar" data-acao="mostrar" data-tipo="arquivo" data-id="${c.id}">${ic("abrir", "i p")}<span>Mostrar</span></button></div>`).join("")}</div>`;
}

// ------------------------------------------------------------------ ações (cliques)
const ACOES = {
  tela: (d) => ir(d.tela),
  seletor: () => abrirSeletor(""),
  analisar: (d) => analisar(d.raizes ? JSON.parse(d.raizes) : d.caminho),
  "analisar-juntos": () => {
    const marcados = [...tela.querySelectorAll(".disco-juntar:checked")].map((c) => c.value);
    if (marcados.length < 2) return aviso("Marque pelo menos dois discos.");
    return analisar(marcados);
  },
  "abrir-salva": async (d) => {
    try {
      await api("/api/abrir_salva", { raiz: d.raiz });
      S.pasta = 0; S.dupCache = null; S.cat = "";
      await ciclo();
      await ir("navegar");
    } catch (e) { aviso(e.message); }
  },
  cancelar: async () => { try { await api("/api/cancelar", {}); } catch (e) { aviso(e.message); } },
  entrar: (d) => ir("navegar", { pasta: +d.id }),
  "ir-arquivo": (d) => ir("navegar", { pasta: +d.pasta, destaque: +d.id, modo: "lista" }),
  "local-raiz": () => ir(S.tela, { pasta: 0 }),
  modo: (d) => ir("navegar", { modo: d.modo }),
  cat: (d) => ir("maiores", { cat: d.cat }),
  mostrar: async (d) => {
    try { await api("/api/mostrar", { tipo: d.tipo, id: +d.id }); }
    catch (e) { aviso(e.message); }
  },
  "dup-buscar": async () => {
    const modo = (tela.querySelector('input[name="modo"]:checked') || {}).value || "rapido";
    const minimo = +$("#dup-min").value;
    const so_entre_discos = !!($("#dup-entre") && $("#dup-entre").checked);
    try {
      await api("/api/duplicados", { modo, minimo, so_entre_discos });
      S.dupNova = false; S.dupVer = 150;
      await render();
    } catch (e) { aviso(e.message); }
  },
  "dup-nova": () => { S.dupNova = true; render(); },
  "dup-voltar": () => { S.dupNova = false; render(); },
  "dup-aba": (d) => { S.dupAba = d.aba; S.dupVer = 150; dupResultado(); },
  "dup-mais": () => { S.dupVer += 300; const y = tela.scrollTop; dupResultado(); tela.scrollTop = y; },
};

tela.addEventListener("click", (e) => {
  const b = e.target.closest("[data-acao]");
  if (b && ACOES[b.dataset.acao]) { e.stopPropagation(); ACOES[b.dataset.acao](b.dataset, e); }
});
tela.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches(".linha.clicavel")) { e.preventDefault(); e.target.click(); }
  if (e.key === "Backspace" && S.tela === "navegar" && S.pastaAtual && S.pastaAtual.id !== 0 && !e.target.matches("input")) {
    const m = S.pastaAtual.migalhas;
    ir("navegar", { pasta: m[m.length - 2].id });
  }
});
tela.addEventListener("change", (e) => {
  if (e.target.id === "esconder") { S.esconder = e.target.checked; S.dupVer = 150; dupResultado(); }
});
$("#info-analise").addEventListener("click", (e) => {
  const b = e.target.closest("[data-acao]");
  if (b && ACOES[b.dataset.acao]) ACOES[b.dataset.acao](b.dataset, e);
});
$("#menu").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-tela]");
  if (!b || b.disabled) return;
  const extra = {};
  if (b.dataset.tela === "duplicados") extra.dupNova = false;
  ir(b.dataset.tela, extra);
});
$("#form-busca").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#busca").value.trim();
  if (q) ir("busca", { termo: q });
});

// ------------------------------------------------------------------ ciclo de atualização
let dupEstadoAnterior = null;
async function ciclo() {
  let est;
  try { est = await api("/api/estado"); } catch (e) { return; }
  const antes = S.estado && S.estado.analise ? S.estado.analise.estado : null;
  S.estado = est;
  atualizarLateral();
  const a = est.analise;
  const agora = a ? a.estado : null;
  if (agora === "analisando") {
    if (S.tela !== "progresso") await render(); else telaProgresso();
  } else if (antes === "analisando" || (S.esperando && agora !== "analisando")) {
    S.esperando = false;
    if (agora === "pronta") await ir("navegar", { pasta: 0 });
    else { await ir("inicio"); if (agora === "cancelada") aviso("Análise cancelada.", "ok"); }
  } else {
    marcarMenu();
  }
  const d = est.duplicados;
  const dEstado = d ? d.estado : null;
  if (S.tela === "duplicados") {
    if (dEstado === "buscando") dupProgresso(d);
    else if (dupEstadoAnterior === "buscando") await render();
  }
  dupEstadoAnterior = dEstado;
}

async function iniciar() {
  document.querySelectorAll("#menu button").forEach((b) => b.insertAdjacentHTML("afterbegin", ic(b.dataset.icone)));
  S.estado = await api("/api/estado");
  S.estado.categorias.forEach((c) => (S.cats[c.id] = c));
  atualizarLateral();
  await render();
  setInterval(ciclo, 800);
  // Sinal de vida: o app fecha sozinho quando esta janela fecha.
  const sinal = () => fetch("/api/sinal", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  sinal();
  setInterval(sinal, 15000);
  window.addEventListener("pagehide", () => navigator.sendBeacon("/api/tchau", new Blob(["{}"], { type: "text/plain" })));
}
iniciar().catch((e) => { tela.innerHTML = `<div class="vazio">Não consegui iniciar: ${esc(e.message)}</div>`; });
