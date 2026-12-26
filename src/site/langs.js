/* The language menu, on both pages. It opens by itself (<details>); this closes it, by a press anywhere else or Escape. */
const langs = document.querySelector(".langs");
addEventListener("pointerdown", e => { if (!langs.contains(e.target)) langs.open = false; });
langs.addEventListener("keydown", e => { if (e.key === "Escape" && langs.open) { langs.open = false; langs.firstElementChild.focus(); } });
