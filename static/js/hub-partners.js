(() => {
  const toggle = document.querySelector("[data-prospect-toggle]");
  const track = document.querySelector(".hub-prospect-track");
  if (!toggle || !track || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    toggle?.remove();
    return;
  }

  toggle.addEventListener("click", () => {
    const paused = track.classList.toggle("is-paused");
    toggle.setAttribute("aria-pressed", String(paused));
    toggle.textContent = paused ? "Resume logo movement" : "Pause logo movement";
  });
})();
