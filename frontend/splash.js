(function () {
  if (sessionStorage.getItem("zeus_splash_seen") === "1") return;
  sessionStorage.setItem("zeus_splash_seen", "1");

  const splash = document.getElementById("splash");
  const canvas = document.getElementById("splash-canvas");
  const textEl = document.getElementById("splash-text");
  if (!splash || !canvas) return;

  splash.classList.remove("hidden");

  const ctx = canvas.getContext("2d");
  function resize() {
    canvas.width = window.innerWidth * window.devicePixelRatio;
    canvas.height = window.innerHeight * window.devicePixelRatio;
    canvas.style.width = window.innerWidth + "px";
    canvas.style.height = window.innerHeight + "px";
  }
  resize();
  window.addEventListener("resize", resize);

  function makeBolt(x1, y1, x2, y2) {
    const pts = [[x1, y1]];
    const segs = 10;
    for (let i = 1; i < segs; i++) {
      const t = i / segs;
      const nx = x1 + (x2 - x1) * t + (Math.random() - 0.5) * 100;
      const ny = y1 + (y2 - y1) * t + (Math.random() - 0.5) * 100;
      pts.push([nx, ny]);
    }
    pts.push([x2, y2]);
    return pts;
  }

  const bolts = [];
  let flash = 0;
  let lastSpawn = 0;
  let spawnInterval = 280;

  function spawn() {
    const w = canvas.width, h = canvas.height;
    const startX = w * (0.2 + Math.random() * 0.6);
    const endX = startX + (Math.random() - 0.5) * w * 0.5;
    bolts.push({ pts: makeBolt(startX, 0, endX, h), life: 1.0 });
    if (Math.random() > 0.5) {
      const mid = bolts[bolts.length - 1].pts[Math.floor(Math.random() * 6) + 2];
      bolts.push({
        pts: makeBolt(mid[0], mid[1], mid[0] + (Math.random() - 0.5) * 200, mid[1] + h * 0.3),
        life: 0.8
      });
    }
    flash = 1.0;
  }

  function draw(now) {
    ctx.fillStyle = "rgba(2, 6, 23, 0.28)";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (flash > 0) {
      ctx.fillStyle = `rgba(96, 165, 250, ${flash * 0.22})`;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      flash -= 0.06;
    }
    for (let i = bolts.length - 1; i >= 0; i--) {
      const b = bolts[i];
      ctx.strokeStyle = `rgba(191, 219, 254, ${Math.max(0, b.life)})`;
      ctx.lineWidth = (2 + Math.random() * 2) * window.devicePixelRatio;
      ctx.shadowBlur = 30;
      ctx.shadowColor = "#60a5fa";
      ctx.beginPath();
      ctx.moveTo(b.pts[0][0], b.pts[0][1]);
      for (let j = 1; j < b.pts.length; j++) ctx.lineTo(b.pts[j][0], b.pts[j][1]);
      ctx.stroke();
      b.life -= 0.045;
      if (b.life <= 0) bolts.splice(i, 1);
    }
    ctx.shadowBlur = 0;
    if (now - lastSpawn > spawnInterval) {
      spawn();
      lastSpawn = now;
      spawnInterval = 230 + Math.random() * 650;
    }
    requestAnimationFrame(draw);
  }
  spawn();
  requestAnimationFrame(draw);

  const HEADER = "⚡ ZEUS STUDIO ⚡\n\n";
  const WARNING_TEXT =
    "⚠️  AVERTISSEMENT\n\n" +
    "Outil professionnel réservé aux adultes avertis.\n" +
    "INTERDIT AUX ENFANTS.\n\n" +
    "Ce système utilise une intelligence artificielle non filtrée\n" +
    "et donne accès à des outils de cybersécurité\n" +
    "ainsi qu'à des contenus potentiellement sensibles.\n\n" +
    "En continuant, vous confirmez être majeur(e)\n" +
    "et utiliser ZEUS sous votre entière responsabilité.";
  const FULL = HEADER + WARNING_TEXT;

  const VOICE_TEXT =
    "Attention. Outil professionnel interdit aux enfants. " +
    "En continuant, vous confirmez être majeur et responsable.";

  function speak() {
    if (!("speechSynthesis" in window)) return;
    try {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(VOICE_TEXT);
      u.lang = "fr-FR";
      u.rate = 1.0;
      u.pitch = 0.5;
      u.volume = 1;
      const voices = speechSynthesis.getVoices();
      const fr = voices.find(v => /^fr/i.test(v.lang) && /thomas|rémy|remy|henri|male|homme/i.test(v.name))
              || voices.find(v => /^fr/i.test(v.lang));
      if (fr) u.voice = fr;
      speechSynthesis.speak(u);
    } catch (e) {}
  }
  function startVoice() {
    if (!("speechSynthesis" in window)) return;
    if (speechSynthesis.getVoices().length === 0) {
      speechSynthesis.onvoiceschanged = () => {
        speechSynthesis.onvoiceschanged = null;
        speak();
      };
    } else speak();
  }

  let i = 0;
  function type() {
    if (i > FULL.length) {
      setTimeout(dismiss, 3500);
      return;
    }
    textEl.textContent = FULL.slice(0, i);
    const ch = FULL[i] || "";
    i++;
    setTimeout(type, ch === "\n" ? 110 : 14);
  }
  setTimeout(type, 400);
  setTimeout(startVoice, 900);

  let dismissed = false;
  function dismiss() {
    if (dismissed) return;
    dismissed = true;
    splash.classList.add("fade-out");
    setTimeout(() => {
      splash.classList.add("hidden");
      splash.classList.remove("fade-out");
    }, 600);
  }
  splash.addEventListener("click", dismiss);
})();
