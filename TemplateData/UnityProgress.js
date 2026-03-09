(function () {
  var TIPS = [
    "Get ready to roll...",
    "Tip: Tilt left & right to steer",
    "Tip: The faster you go, the harder it gets",
    "Tip: Dodge the red blocks — they end your run",
    "Tip: Fall off the edge = game over",
    "Tip: Beat your personal best score",
    "Tip: Stay centred — the slope curves fast",
    "Loading neon shaders...",
    "Tip: React quickly — the track speeds up",
    "Premium Edition — neon theme active"
  ];

  window.UnityProgress = function UnityProgress(gameInstance, progress) {
    if (!gameInstance || !gameInstance.container) return;

    var p = progress === "complete" ? 1 : Math.max(0, Math.min(1, Number(progress) || 0));

    if (!gameInstance.loadingOverlay) {
      var overlay = document.createElement("div");
      overlay.className = "loading-overlay";

      var card = document.createElement("div");
      card.className = "loading-card";

      var title = document.createElement("div");
      title.className = "loading-title";
      title.textContent = "Slope™: Premium Edition";

      var sub = document.createElement("div");
      sub.className = "loading-subtitle";
      sub.textContent = TIPS[0];

      var track = document.createElement("div");
      track.className = "loading-track";

      var fill = document.createElement("div");
      fill.className = "loading-fill";
      track.appendChild(fill);

      var pct = document.createElement("div");
      pct.className = "loading-percent";
      pct.textContent = "0%";

      card.appendChild(title);
      card.appendChild(sub);
      card.appendChild(track);
      card.appendChild(pct);
      overlay.appendChild(card);
      gameInstance.container.appendChild(overlay);

      gameInstance.loadingOverlay = overlay;
      gameInstance.loadingFill    = fill;
      gameInstance.loadingPercent = pct;
      gameInstance._loadingTipEl  = sub;
      gameInstance._tipIndex      = 0;

      // Cycle tips every 3.5 s with a fade crossfade
      gameInstance._tipTimer = setInterval(function () {
        if (!gameInstance._loadingTipEl) return;
        var el = gameInstance._loadingTipEl;
        el.style.transition = "opacity 0.35s ease";
        el.style.opacity = "0";
        setTimeout(function () {
          gameInstance._tipIndex = (gameInstance._tipIndex + 1) % TIPS.length;
          el.textContent = TIPS[gameInstance._tipIndex];
          el.style.opacity = "1";
        }, 370);
      }, 3500);
    }

    var pct = Math.round(p * 100);
    gameInstance.loadingFill.style.width    = pct + "%";
    gameInstance.loadingPercent.textContent = pct + "%";

    if (p >= 1) {
      if (gameInstance._tipTimer) {
        clearInterval(gameInstance._tipTimer);
        gameInstance._tipTimer = null;
      }
      // Signal the HTML shell that the game runtime is ready
      if (typeof window.onGameLoaded === 'function') window.onGameLoaded();
      gameInstance.loadingOverlay.classList.add("is-hidden");
      setTimeout(function () {
        if (gameInstance.loadingOverlay) {
          gameInstance.loadingOverlay.style.display = "none";
        }
      }, 300);
    }
  };
}());
