/* 本地 KaTeX 渲染及错误计数。 */
(function () {
  var errors = 0;

  function renderMath() {
    if (typeof renderMathInElement !== "function") return;
    renderMathInElement(document.body, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "\\[", right: "\\]", display: true },
        { left: "$", right: "$", display: false },
        { left: "\\(", right: "\\)", display: false }
      ],
      throwOnError: true,
      errorCallback: function () { errors += 1; },
      strict: false,
      trust: false,
      maxExpand: 10000,
      macros: {
        "\\R": "\\mathbb{R}",
        "\\N": "\\mathbb{N}",
        "\\E": "\\mathbb{E}",
        "\\d": "\\mathrm{d}"
      }
    });
  }

  function go() {
    if (typeof renderMathInElement !== "function") return;
    renderMath();
    document.documentElement.dataset.mathErrors = String(errors);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", go);
    window.addEventListener("load", go);
  } else {
    go();
  }
})();
