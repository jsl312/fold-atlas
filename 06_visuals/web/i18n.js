/* Language: English by default, Korean on request.
   The choice is kept in localStorage ("fa-lang"); ?lang=ko or ?lang=en in the address overrides it.
   L(ko, en) picks the text for the current language. Every other script is loaded after this one, so texts that are
   built once at load (diagrams, room names) come out in the chosen language; switching reloads the page and keeps the
   place in the walk. */
(function(){
  let lang = "en";
  try {
    const q = new URLSearchParams(location.search).get("lang");
    const s = localStorage.getItem("fa-lang");
    lang = q === "ko" || q === "en" ? q : (s === "ko" || s === "en" ? s : "en");
  } catch (e) {}
  window.LANG = lang;
  window.L = (ko, en) => lang === "ko" ? ko : en;
  document.documentElement.lang = lang;

  function setLang(next){
    if (next === lang) return;
    try {
      localStorage.setItem("fa-lang", next);
      sessionStorage.setItem("fa-y", String(Math.round(scrollY)));
    } catch (e) {}
    const u = new URL(location.href); u.searchParams.delete("lang");
    location.replace(u.href);
  }
  /* the switch: top right, above the walk, the scene view and the simulator */
  function mount(){
    const css = document.createElement("style");
    css.textContent = "#lang{position:fixed;right:28px;top:22px;z-index:40;display:flex;gap:2px;font-size:11.5px;letter-spacing:.08em;"
      + "text-shadow:0 1px 8px rgba(0,0,0,.5)}"
      + "#lang button{padding:4px 7px;color:rgba(245,241,234,.55);border-bottom:1px solid transparent;transition:color .2s}"
      + "#lang button:hover{color:#f5f1ea}#lang button.on{color:#f5f1ea;border-bottom-color:#f5f1ea}"
      + "@media (max-width:760px){#lang{right:14px;top:14px}}";
    document.head.appendChild(css);
    const box = document.createElement("div"); box.id = "lang"; box.setAttribute("role", "group"); box.setAttribute("aria-label", "Language");
    for (const [code, label] of [["en", "EN"], ["ko", "한국어"]]){
      const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.lang = code;
      b.className = code === lang ? "on" : ""; b.setAttribute("aria-pressed", code === lang ? "true" : "false");
      b.addEventListener("click", e => { e.stopPropagation(); setLang(code); });
      box.appendChild(b);
    }
    document.body.appendChild(box);
  }
  if (document.body) mount(); else document.addEventListener("DOMContentLoaded", mount);
})();
