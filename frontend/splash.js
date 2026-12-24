(function () {
  if (sessionStorage.getItem("zeus_splash_seen") === "1") return;
  sessionStorage.setItem("zeus_splash_seen", "1");

  const splash = document.getElementById("splash");
  const textEl = document.getElementById("splash-text");
  if (!splash || !textEl) return;

  splash.classList.remove("hidden");

  const LINES = [
    "Ce système utilise une intelligence",
    "artificielle NON FILTRÉE.",
    "",
    "Il donne accès à des outils de",
    "cybersécurité et à des contenus",
    "potentiellement sensibles.",
    "",
    "⛔  INTERDIT AUX ENFANTS  ⛔",
    "",
    "En continuant, vous confirmez",
    "être majeur(e) et utiliser ZEUS",
    "sous votre entière responsabilité."
  ];

  const VOICE_TEXT =
    "Attention. Ce système utilise une intelligence artificielle non filtrée. " +
    "Il donne accès à des outils de cybersécurité et à des contenus potentiellement sensibles. " +
    "Interdit aux enfants. " +
    "En continuant, vous confirmez être majeur et utiliser ZEUS sous votre entière responsabilité.";

  // --- Voix grave et lente ---
  function speak() {
    if (!("speechSynthesis" in window)) return;
    try {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(VOICE_TEXT);
      u.lang = "fr-FR";
      u.rate = 0.72;
      u.pitch = 0.35;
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
        setTimeout(speak, 300);
      };
    } else {
      setTimeout(speak, 900);
    }
  }

  // --- Machine à écrire ligne par ligne avec pauses ---
  let li = 0;
  let ci = 0;
  let out = "";
  let finished = false;

  function type() {
    if (li >= LINES.length) {
      finished = true;
      // Pause finale avant fermeture auto
      setTimeout(dismiss, 5000);
      return;
    }
    const line = LINES[li];
    if (ci < line.length) {
      out += line[ci];
      ci++;
      textEl.textContent = out;
      setTimeout(type, 32);
    } else {
      out += "\n";
      textEl.textContent = out;
      li++;
      ci = 0;
      setTimeout(type, 520); // pause entre les lignes pour laisser lire
    }
  }

  // --- Fermer ---
  let dismissed = false;
  function dismiss() {
    if (dismissed) return;
    dismissed = true;
    try { if ("speechSynthesis" in window) speechSynthesis.cancel(); } catch (e) {}
    splash.classList.add("fade-out");
    setTimeout(() => {
      splash.classList.add("hidden");
      splash.classList.remove("fade-out");
    }, 700);
  }

  // Démarre
  setTimeout(type, 900);
  startVoice();

  // Tap pour passer
  splash.addEventListener("click", dismiss);
})();
