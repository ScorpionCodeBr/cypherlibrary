// Índice do livro: montado no navegador a partir dos títulos que o
// próprio livro traz (partes e capítulos). Sem JavaScript, a página
// continua sendo só o livro, inteiro e legível. Nada é enviado para
// lugar nenhum: isto roda só na sua máquina.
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
  function vale(texto, livro, autor, anterior) {
    if (!texto || texto.length > 160) return false;
    if (/^[.\s·—–-]+$/.test(texto)) return false;
    var d = dobrar(texto);
    if (!d || d === "por" || d === "by") return false;
    if (d.indexOf("project gutenberg") !== -1) return false;
    if (d === livro || d === autor || d === anterior) return false;
    return true;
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
    var titulos = wrap.querySelectorAll("h2, h3, h4");
    for (var i = 0; i < titulos.length; i++) {
      var h = titulos[i];
      if (h.closest && h.closest("details.fonte")) continue;
      var texto = limpar(h.textContent);
      if (!vale(texto, livro, autor, anterior)) continue;
      anterior = dobrar(texto);
      if (!h.id) h.id = "liv-cap-" + (entradas.length + 1);
      entradas.push({ id: h.id, texto: texto,
                      nivel: parseInt(h.tagName.slice(1), 10) });
    }
    if (entradas.length < 3) return; // livro curto não precisa

    var estilo = document.createElement("style");
    estilo.textContent =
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
      "box-shadow:0 2px 10px rgba(11,61,42,.35)}";
    document.head.appendChild(estilo);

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

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { limpar: limpar, dobrar: dobrar, vale: vale };
  }
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", montar);
    } else {
      montar();
    }
  }
})();
