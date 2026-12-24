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

  let typingDone = false;
  let voiceDone = false;
  let dismissed = false;
  let startedAt = Date.now();
  const MAX_DURATION = 40000; // fallback si la voix ne démarre jamais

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

  // Ferme quand TOUT est fini : texte + voix + pause de 4 s
  function tryClose() {
    if (dismissed) return;
    if (typingDone && voiceDone) {
      setTimeout(dismiss, 4000);
    } else if (Date.now() - startedAt > MAX_DURATION) {
      dismiss();
    } else {
      setTimeout(tryClose, 500);
    }
  }

  // --- Voix grave et lente ---
  function speak() {
    if (!("speechSynthesis" in window)) { voiceDone = true; return; }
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
      u.onend = () => { voiceDone = true; };
      u.onerror = () => { voiceDone = true; };
      speechSynthesis.speak(u);
    } catch (e) { voiceDone = true; }
  }
  function startVoice() {
    if (!("speechSynthesis" in window)) { voiceDone = true; return; }
    if (speechSynthesis.getVoices().length === 0) {
      speechSynthesis.onvoiceschanged = () => {
        speechSynthesis.onvoiceschanged = null;
        setTimeout(speak, 400);
      };
      // Si aucun voice jamais, fallback après 3s
      setTimeout(() => { if (!voiceDone) { voiceDone = true; } }, 3000);
    } else {
      setTimeout(speak, 900);
    }
  }

  // --- Machine à écrire LENTE ---
  let li = 0;
  let ci = 0;
  let out = "";

  function type() {
    if (li >= LINES.length) {
      typingDone = true;
      tryClose();
      return;
    }
    const line = LINES[li];
    if (ci < line.length) {
      out += line[ci];
      ci++;
      textEl.textContent = out;
      setTimeout(type, 60); // 60 ms/caractère = plus lent
    } else {
      out += "\n";
      textEl.textContent = out;
      li++;
      ci = 0;
      setTimeout(type, 700); // 700 ms de pause entre chaque ligne
    }
  }

  setTimeout(type, 900);
  startVoice();
  setTimeout(tryClose, 2000);

  splash.addEventListener("click", dismiss);
})();
