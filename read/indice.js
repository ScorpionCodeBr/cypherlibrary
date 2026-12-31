// Índice do livro e "continuar de onde você parou": montados no
// navegador a partir dos títulos que o próprio livro traz (partes e
// capítulos). Sem JavaScript, a página continua sendo só o livro,
// inteiro e legível. Nada é enviado para lugar nenhum: isto roda só
// na sua máquina, e o ponto de leitura fica guardado só neste
// navegador (localStorage), um por livro.
(function () {
  "use strict";

  function limpar(texto) {
    return (texto || "").replace(/\s+/g, " ").trim();
  }
  function dobrar(texto) {
    return limpar(texto).toLowerCase()
      .normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }

  // Um título entra no índice se diz alguma coisa: fora o bloco
  // "Fonte e direitos", sem repetir o título do livro nem o nome do
  // autor da folha de rosto, sem linhas de pontos nem a licença.
  // Título igual ao anterior só é repetição da folha de rosto
  // quando está perto dele. Medido nas páginas reais: as
  // repetições de frontispício (A Capital Federal) têm no
  // máximo 831 caracteres de texto entre os títulos; capítulos
  // legítimos com o mesmo número (o segundo III de Fradique
  // Mendes, os IV de O Primo Basílio, o 1889 de Memorial de
  // Aires) têm mais de 20 mil. Abaixo do limiar, deduplica;
  // acima, são capítulos de verdade e os dois entram.
  var PERTO = 2000;

  function vale(texto, livro, autor, anterior, entre) {
    if (!texto || texto.length > 160) return false;
    if (/^[.\s·—–-]+$/.test(texto)) return false;
    var d = dobrar(texto);
    if (!d || d === "por" || d === "by") return false;
    if (d.indexOf("project gutenberg") !== -1) return false;
    if (d === livro || d === autor) return false;
    if (d === anterior && !(entre >= PERTO)) return false;
    return true;
  }

  // Quantos caracteres de texto há entre dois títulos, no DOM.
  // Se não der para medir, devolve 0: o comportamento antigo
  // (deduplicar) vale, nunca um índice quebrado.
  function textoEntre(a, b) {
    try {
      var r = document.createRange();
      r.setStartAfter(a);
      r.setEndBefore(b);
      return r.toString().replace(/\s+/g, " ").trim().length;
    } catch (e) { return 0; }
  }

  // ---- Continuar de onde você parou ------------------------------
  // Abaixo disto a pessoa ainda está na capa/índice, não lendo:
  // nem guardamos, nem oferecemos retomar. Voltar ao topo também
  // não apaga o ponto guardado — só ler de novo, passando daqui,
  // é que o substitui pelo ponto novo.
  var MINIMO = 600;

  // Uma chave por livro, estável: o caminho da página. O mesmo
  // livro noutro espelho é outro navegador/origem, e tudo bem —
  // isto é uma marca de leitura local, não uma conta.
  function chaveLivro(caminho) {
    return caminho ? "liv-leitura:" + caminho : "";
  }

  // O que volta do localStorage é texto que qualquer coisa pode ter
  // escrito: só vale se for exatamente o formato que guardamos.
  function progressoValido(bruto) {
    var p;
    try { p = JSON.parse(bruto); } catch (e) { return null; }
    if (!p || typeof p !== "object") return null;
    if (!isFinite(p.y) || !isFinite(p.fracao)) return null;
    if (p.y <= MINIMO || p.fracao <= 0) return null;
    return {
      y: Math.round(p.y),
      fracao: Math.min(1, Math.max(0, p.fracao)),
      capitulo: typeof p.capitulo === "string"
        ? limpar(p.capitulo).slice(0, 160) : ""
    };
  }

  function percentual(fracao) {
    var pct = Math.round(fracao * 100);
    return pct < 1 ? "menos de 1% do livro" : pct + "% do livro";
  }

  function textoParada(p) {
    return p.capitulo
      ? "Você parou em “" + p.capitulo + "” — " +
          percentual(p.fracao) + "."
      : "Você parou a " + percentual(p.fracao) + ".";
  }

  // Retomar pela fração, não pelos pixels guardados: outra largura
  // de janela ou outro tamanho de letra mudam a altura da página,
  // mas 42% do livro continua sendo 42% do livro. É uma posição de
  // rolagem, não uma marca na frase exata — pode cair a algumas
  // linhas de onde você estava.
  function destino(p, maximo) {
    if (!(maximo > 0)) return p.y;
    return Math.min(maximo, Math.round(p.fracao * maximo));
  }

  // O capítulo onde a pessoa está: o último título do índice que
  // já passou do topo da tela (com uma folga, para o título que
  // você está vendo contar como o capítulo atual).
  function capituloAtual(entradas, y) {
    var atual = "";
    for (var i = 0; i < entradas.length; i++) {
      var topo = entradas[i].el.getBoundingClientRect().top + y;
      if (topo > y + 100) break;
      atual = entradas[i].texto;
    }
    return atual;
  }

  // localStorage pode lançar exceção (modo privado, cookies
  // bloqueados, cota): guardar o ponto é um conforto, nunca pode
  // quebrar o livro.
  function lerProgresso(chave) {
    try {
      return progressoValido(window.localStorage.getItem(chave));
    } catch (e) { return null; }
  }
  function guardarProgresso(chave, p) {
    try {
      window.localStorage.setItem(chave, JSON.stringify(p));
    } catch (e) { /* sem marca de leitura; o livro segue */ }
  }

  function maximoRolagem() {
    var doc = document.documentElement;
    return Math.max(0, (doc ? doc.scrollHeight : 0) -
      (window.innerHeight || 0));
  }

  function montarRetomada(entradas, inserir) {
    var chave = chaveLivro(window.location && window.location.pathname);
    if (!chave) return;

    var pendente = null;
    function guardarAgora() {
      pendente = null;
      var y = window.scrollY || 0;
      var maximo = maximoRolagem();
      if (y <= MINIMO || !(maximo > 0)) return;
      guardarProgresso(chave, {
        v: 1,
        y: Math.round(y),
        fracao: Math.min(1, y / maximo),
        capitulo: capituloAtual(entradas, y)
      });
    }
    // Ao rolar, no máximo uma gravação a cada meio segundo; ao
    // sair ou esconder a aba, grava já, que é quando importa.
    window.addEventListener("scroll", function () {
      if (pendente === null) pendente = setTimeout(guardarAgora, 500);
    }, { passive: true });
    window.addEventListener("pagehide", guardarAgora);
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden") guardarAgora();
    });

    // Quem chegou por um link de capítulo (#...) já sabe onde quer
    // estar; a faixa só atrapalharia, e mexeria na posição da âncora.
    if (window.location.hash) return;
    var p = lerProgresso(chave);
    if (!p) return;

    // A faixa oferece; quem rola é o clique. Nunca restauramos a
    // posição sozinhos — abrir um livro e ser atirado para o meio
    // dele sem pedir é sequestrar a página.
    var faixa = document.createElement("div");
    faixa.className = "retomar";
    faixa.setAttribute("role", "region");
    faixa.setAttribute("aria-label", "Continuar a leitura");
    var texto = document.createElement("p");
    texto.textContent = textoParada(p); // textContent, nunca HTML
    var nota = document.createElement("span");
    nota.className = "nota";
    nota.textContent = " Guardado só neste navegador.";
    texto.appendChild(nota);
    faixa.appendChild(texto);

    var continuar = document.createElement("button");
    continuar.type = "button";
    continuar.className = "continuar";
    continuar.textContent = "Continuar";
    continuar.addEventListener("click", function () {
      // Tira a faixa antes de medir: a altura dela não entra na conta.
      if (faixa.parentNode) faixa.parentNode.removeChild(faixa);
      window.scrollTo(0, destino(p, maximoRolagem()));
    });
    faixa.appendChild(continuar);

    var dispensar = document.createElement("button");
    dispensar.type = "button";
    dispensar.className = "dispensar";
    dispensar.textContent = "Agora não";
    dispensar.setAttribute("aria-label",
      "Fechar o aviso e ficar no começo do livro");
    // Dispensar fecha o aviso desta visita e NÃO apaga o ponto
    // guardado: "agora não" não é "esqueça onde eu estava". O ponto
    // só muda quando você lê de novo e passa do começo.
    dispensar.addEventListener("click", function () {
      if (faixa.parentNode) faixa.parentNode.removeChild(faixa);
    });
    faixa.appendChild(dispensar);

    inserir(faixa);
  }

  function estilo() {
    var s = document.createElement("style");
    s.textContent =
      "details.indice{border:1px solid #0b3d2a;border-top:3px solid #c9a959;" +
      "border-radius:.4rem;padding:.8rem 1rem;margin:0 0 2rem;background:#ffffff}" +
      "details.indice summary{cursor:pointer;color:#0b3d2a;font-size:1.05rem}" +
      "details.indice input{width:100%;box-sizing:border-box;margin:.8rem 0 .4rem;" +
      "padding:.5rem .7rem;border:1px solid #0b3d2a;border-radius:.3rem;" +
      "font:inherit;font-size:.95rem;background:#ffffff;color:#14201a}" +
      "details.indice .conta{color:#43534a;font-size:.9rem;margin:.2rem 0}" +
      "details.indice ul{list-style:none;margin:.4rem 0 0;padding:0;" +
      "max-height:60vh;overflow:auto}" +
      "details.indice li{margin:.15rem 0}" +
      "details.indice li.n3{padding-left:1.2rem}" +
      "details.indice li.n4{padding-left:2.4rem}" +
      "details.indice a{color:#0b3d2a;text-decoration:none}" +
      "details.indice a:hover{text-decoration:underline}" +
      "a.voltar-indice{position:fixed;right:1rem;bottom:1rem;display:none;" +
      "background:#0b3d2a;color:#ffffff;text-decoration:none;" +
      "border-radius:2rem;padding:.55rem 1rem;font-size:.95rem;" +
      "box-shadow:0 2px 10px rgba(11,61,42,.35)}" +
      ".retomar{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem;" +
      "border:1px solid #0b3d2a;border-top:3px solid #c9a959;" +
      "border-radius:.4rem;padding:.8rem 1rem;margin:0 0 1.2rem;background:#ffffff}" +
      ".retomar p{flex:1 1 16rem;margin:0;text-align:left;color:#14201a}" +
      ".retomar .nota{color:#43534a;font-size:.88rem}" +
      ".retomar button{font:inherit;font-size:.95rem;cursor:pointer;" +
      "border-radius:.3rem;padding:.45rem 1rem}" +
      ".retomar .continuar{background:#0b3d2a;border:1px solid #0b3d2a;color:#ffffff}" +
      ".retomar .continuar:hover{background:#123528}" +
      ".retomar .dispensar{background:#ffffff;border:1px solid #0b3d2a;color:#0b3d2a}" +
      ".retomar .dispensar:hover{text-decoration:underline}" +
      ".retomar button:focus-visible,details.indice summary:focus-visible," +
      "details.indice a:focus-visible,a.voltar-indice:focus-visible{" +
      "outline:2px solid #c9a959;outline-offset:2px}";
    document.head.appendChild(s);
  }

  function montarIndice(entradas) {
    var caixa = document.createElement("details");
    caixa.className = "indice";
    caixa.id = "indice-livro";
    var resumo = document.createElement("summary");
    resumo.textContent = "Índice do livro · " + entradas.length +
      " partes e capítulos";
    caixa.appendChild(resumo);
    var nota = document.createElement("p");
    nota.className = "conta";
    nota.textContent = "Montado dos títulos que esta edição traz; " +
      "algumas edições antigas marcam só parte dos capítulos.";
    caixa.appendChild(nota);

    var busca = document.createElement("input");
    busca.type = "search";
    busca.placeholder = "Procurar no índice (ex.: Capitú, capítulo X)";
    busca.setAttribute("aria-label", "Procurar no índice do livro");
    caixa.appendChild(busca);
    var conta = document.createElement("p");
    conta.className = "conta";
    caixa.appendChild(conta);

    var lista = document.createElement("ul");
    var itens = [];
    entradas.forEach(function (e) {
      var li = document.createElement("li");
      li.className = "n" + e.nivel;
      var a = document.createElement("a");
      a.href = "#" + e.id;
      a.textContent = e.texto;
      li.appendChild(a);
      lista.appendChild(li);
      itens.push({ li: li, dobrado: dobrar(e.texto) });
    });
    caixa.appendChild(lista);

    function filtrar() {
      var q = dobrar(busca.value);
      var vistos = 0;
      itens.forEach(function (it) {
        var mostra = !q || it.dobrado.indexOf(q) !== -1;
        it.li.style.display = mostra ? "" : "none";
        if (mostra) vistos++;
      });
      conta.textContent = q
        ? (vistos ? vistos + " de " + itens.length +
             " partes e capítulos batem com a busca."
           : "Nada no índice bate com essa busca.")
        : "";
    }
    busca.addEventListener("input", filtrar);
    return caixa;
  }

  function montar() {
    var wrap = document.querySelector(".wrap");
    if (!wrap) return;
    var h1 = wrap.querySelector("h1");
    var autorP = wrap.querySelector(".author");
    var livro = dobrar(h1 ? h1.textContent : "");
    var autor = dobrar(autorP
      ? autorP.textContent.split("·")[0] : "");
    var entradas = [];
    var anterior = "";
    var anteriorEl = null;
    var titulos = wrap.querySelectorAll("h2, h3, h4");
    for (var i = 0; i < titulos.length; i++) {
      var h = titulos[i];
      if (h.closest && h.closest("details.fonte")) continue;
      var texto = limpar(h.textContent);
      var entre = (anteriorEl && dobrar(texto) === anterior)
        ? textoEntre(anteriorEl, h) : 0;
      if (!vale(texto, livro, autor, anterior, entre)) continue;
      anterior = dobrar(texto);
      anteriorEl = h;
      if (!h.id) h.id = "liv-cap-" + (entradas.length + 1);
      entradas.push({ id: h.id, texto: texto, el: h,
                      nivel: parseInt(h.tagName.slice(1), 10) });
    }

    estilo();

    // Livro curto não precisa de índice, mas continuar de onde
    // parou serve para qualquer livro.
    var caixa = null;
    if (entradas.length >= 3) {
      caixa = montarIndice(entradas);
      if (autorP && autorP.parentNode) {
        autorP.parentNode.insertBefore(caixa, autorP.nextSibling);
      } else {
        wrap.insertBefore(caixa, wrap.firstChild);
      }
      var voltar = document.createElement("a");
      voltar.className = "voltar-indice";
      voltar.href = "#indice-livro";
      voltar.textContent = "Índice";
      voltar.setAttribute("aria-label", "Voltar ao índice do livro");
      voltar.addEventListener("click", function () { caixa.open = true; });
      document.body.appendChild(voltar);
      function aoRolar() {
        voltar.style.display =
          (window.scrollY || 0) > 600 ? "block" : "none";
      }
      window.addEventListener("scroll", aoRolar, { passive: true });
      aoRolar();
    }

    montarRetomada(entradas, function (faixa) {
      if (caixa && caixa.parentNode) {
        caixa.parentNode.insertBefore(faixa, caixa);
      } else if (autorP && autorP.parentNode) {
        autorP.parentNode.insertBefore(faixa, autorP.nextSibling);
      } else {
        wrap.insertBefore(faixa, wrap.firstChild);
      }
    });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { limpar: limpar, dobrar: dobrar, vale: vale, PERTO: PERTO,
      chaveLivro: chaveLivro, progressoValido: progressoValido,
      textoParada: textoParada, destino: destino,
      capituloAtual: capituloAtual };
  }
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", montar);
    } else {
      montar();
    }
  }
})();
