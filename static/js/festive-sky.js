(() => {
  const layer = document.querySelector("[data-festive-sky]");
  if (!layer || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const now = new Date();
  const month = now.getMonth();
  const day = now.getDate();
  const festiveSeason = month === 11 || (month === 0 && day <= 6);
  if (!festiveSeason) return;

  const isHome = document.body.classList.contains("landing-page");
  const interval = isHome ? 12000 : 20000;
  const ornaments = ["🎄", "🎁", "❄️", "⭐", "🔔", "🦌", "🎅"];
  const balloonColors = ["teal", "coral", "blue"];
  const fireworkColors = ["teal", "coral", "blue"];

  const randomBetween = (min, max) => Math.random() * (max - min) + min;
  const place = (node) => {
    node.style.setProperty("--festive-x", `${randomBetween(4, 94)}vw`);
    node.style.setProperty("--festive-drift", `${randomBetween(-70, 70)}px`);
    node.style.setProperty("--festive-delay", `${randomBetween(0, 900)}ms`);
    node.style.setProperty("--festive-time", `${randomBetween(5.5, 7.2)}s`);
    node.addEventListener("animationend", () => node.remove(), { once: true });
    layer.append(node);
  };

  const sprinkle = () => {
    if (document.visibilityState !== "visible") return;
    const emojiCount = isHome ? 3 : 2;
    for (let i = 0; i < emojiCount; i += 1) {
      const emoji = document.createElement("span");
      emoji.className = "festive-fall";
      emoji.textContent = ornaments[Math.floor(Math.random() * ornaments.length)];
      place(emoji);
    }
    for (let i = 0; i < 2; i += 1) {
      const balloon = document.createElement("span");
      balloon.className = `festive-balloon festive-balloon--${balloonColors[Math.floor(Math.random() * balloonColors.length)]}`;
      place(balloon);
    }
  };

  const firework = () => {
    if (document.visibilityState === "visible") {
      const burst = document.createElement("span");
      burst.className = `festive-firework festive-firework--${fireworkColors[Math.floor(Math.random() * fireworkColors.length)]}`;
      burst.style.setProperty("--firework-x", `${randomBetween(14, 86)}vw`);
      burst.style.setProperty("--firework-y", `${randomBetween(18, 72)}vh`);
      const sparkCount = 14;
      for (let i = 0; i < sparkCount; i += 1) {
        const spark = document.createElement("i");
        spark.className = "festive-spark";
        spark.style.setProperty("--spark-angle", `${(360 / sparkCount) * i}deg`);
        spark.style.setProperty("--spark-delay", `${randomBetween(0, 100)}ms`);
        burst.append(spark);
      }
      layer.append(burst);
      window.setTimeout(() => burst.remove(), 1300);
    }
    const nextBurst = isHome ? randomBetween(26000, 38000) : randomBetween(42000, 56000);
    window.setTimeout(firework, nextBurst);
  };

  window.setTimeout(sprinkle, isHome ? 4500 : 8000);
  window.setInterval(sprinkle, interval);
  window.setTimeout(firework, isHome ? 11000 : 18000);
})();
