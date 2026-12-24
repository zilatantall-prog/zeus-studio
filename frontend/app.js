const chatEl = document.getElementById("chat");
const formEl = document.getElementById("composer");
const promptEl = document.getElementById("prompt");
const sendBtn = document.getElementById("send");
const newChatBtn = document.getElementById("new-chat");
const modeBadge = document.getElementById("mode-badge");
const modeToast = document.getElementById("mode-toast");
const loginOverlay = document.getElementById("login-overlay");
const loginInput = document.getElementById("login-code");
const loginBtn = document.getElementById("login-btn");
const loginError = document.getElementById("login-error");

function getDeviceId() {
  let d = localStorage.getItem("zeus_device");
  if (!d) {
    d = "dev_" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
    localStorage.setItem("zeus_device", d);
  }
  return d;
}
function getCode() { return localStorage.getItem("zeus_code") || ""; }
function setCode(c) { localStorage.setItem("zeus_code", c); }
function clearCode() { localStorage.removeItem("zeus_code"); }

function authHeaders() {
  return {
    "X-Zeus-Code": getCode(),
    "X-Zeus-Device": getDeviceId(),
  };
}

async function verifyCode(code) {
  const res = await fetch("/api/codes/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, device_id: getDeviceId() }),
  });
  if (!res.ok) return null;
  return await res.json();
}

function showLogin(msg) {
  loginOverlay.classList.remove("hidden");
  chatEl.style.display = "none";
  document.querySelector(".mode-bar").style.display = "none";
  formEl.style.display = "none";
  if (msg) loginError.textContent = msg;
  loginInput.focus();
}
function hideLogin() {
  loginOverlay.classList.add("hidden");
  chatEl.style.display = "";
  document.querySelector(".mode-bar").style.display = "";
  formEl.style.display = "";
  loginError.textContent = "";
}

loginBtn.addEventListener("click", async () => {
  const code = loginInput.value.trim().toUpperCase();
  if (!code) return;
  loginBtn.disabled = true;
  loginError.textContent = "";
  try {
    const info = await verifyCode(code);
    if (!info || !info.ok) {
      loginError.textContent = "Code invalide ou déjà utilisé sur un autre appareil.";
      return;
    }
    setCode(code);
    hideLogin();
    initApp();
  } catch (e) {
    loginError.textContent = "Erreur réseau. Réessaie.";
  } finally {
    loginBtn.disabled = false;
  }
});

loginInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") loginBtn.click();
});

// ---------- App ----------
const MODES = {
  discussion: { label: "Discussion", toast: "⚡ Mode Discussion", welcome: "Bonjour, je suis ZEUS. Pose-moi une question ou parlons librement." },
  video:      { label: "Vidéo",      toast: "🎬 Mode Vidéo",      welcome: "Mode Vidéo prêt. Donne-moi un sujet de documentaire à créer." },
  securite:   { label: "Sécurité",   toast: "🛡️ Mode Sécurité",   welcome: "Mode Sécurité (audit / défensif). Décris ta cible autorisée." },
  labo:       { label: "Laboratoire",toast: "🔴 Mode Laboratoire",welcome: "Mode Laboratoire activé. Réservé aux tests sur tes appareils autorisés." }
};
const panes = {
  discussion: { html: "", history: [] },
  video:      { html: "", history: [] },
  securite:   { html: "", history: [] },
  labo:       { html: "", history: [] }
};
let currentMode = "discussion";
let busy = false;
let toastTimer = null;
let started = false;
let history = [];
let pendingImage = null;
const photoBtn = document.getElementById("btn-photo");
const photoInput = document.getElementById("photo-input");
const photoPreview = document.getElementById("photo-preview");
const photoPreviewImg = document.getElementById("photo-preview-img");
const photoRemove = document.getElementById("photo-remove");

function attachPhoto(file) {
  if (!file) return;
  const img = new Image();
  img.onload = () => {
    const maxSide = 1024;
    let w = img.width, h = img.height;
    if (w > maxSide || h > maxSide) {
      if (w > h) { h = Math.round(h * maxSide / w); w = maxSide; }
      else { w = Math.round(w * maxSide / h); h = maxSide; }
    }
    const canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    canvas.getContext("2d").drawImage(img, 0, 0, w, h);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
    const b64 = dataUrl.split(",")[1];
    pendingImage = { base64: b64, mime: "image/jpeg" };
    photoPreviewImg.src = dataUrl;
    photoPreview.classList.remove("hidden");
  };
  img.src = URL.createObjectURL(file);
}

if (photoBtn) photoBtn.addEventListener("click", () => photoInput.click());
if (photoInput) photoInput.addEventListener("change", (e) => {
  if (e.target.files && e.target.files[0]) attachPhoto(e.target.files[0]);
  photoInput.value = "";
});
if (photoRemove) photoRemove.addEventListener("click", () => {
  pendingImage = null;
  photoPreview.classList.add("hidden");
  photoPreviewImg.src = "";
});

function md(text) {
  if (window.marked) { marked.setOptions({ breaks: true, gfm: true }); return marked.parse(text || ""); }
  return (text || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/\n/g, "<br>");
}
function scrollDown() { chatEl.scrollTop = chatEl.scrollHeight; }

function addUserPhotoBubble(text, imgData) {
  const div = document.createElement("div");
  div.className = "msg user";
  if (imgData && imgData.base64) {
    const im = document.createElement("img");
    im.className = "user-photo";
    im.src = `data:${imgData.mime || "image/jpeg"};base64,${imgData.base64}`;
    div.appendChild(im);
  }
  if (text && text.trim()) {
    const span = document.createElement("div");
    span.textContent = text;
    div.appendChild(span);
  }
  chatEl.appendChild(div);
  scrollDown();
}

function addUserBubble(text) {
  const div = document.createElement("div");
  div.className = "msg user"; div.textContent = text;
  chatEl.appendChild(div); scrollDown();
}
function addZeusMessage(text) {
  const div = document.createElement("div");
  div.className = "msg zeus";
  const content = document.createElement("div");
  content.innerHTML = md(text);
  div.appendChild(content);
  chatEl.appendChild(div);
  scrollDown();
  if (window.zeusAttachTts) window.zeusAttachTts(div, text);
  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "speak-btn copy-btn";
  copyBtn.textContent = "📋 Copier";
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text || "");
      copyBtn.textContent = "✅ Copié";
      copyBtn.classList.add("copied");
      setTimeout(() => { copyBtn.textContent = "📋 Copier"; copyBtn.classList.remove("copied"); }, 1500);
    } catch (e) {
      copyBtn.textContent = "❌ Échec";
    }
  });
  div.appendChild(copyBtn);
}
function addTyping() {
  const div = document.createElement("div");
  div.className = "msg typing"; div.textContent = "ZEUS réfléchit...";
  chatEl.appendChild(div); scrollDown(); return div;
}

function addScenes(scenes, topic) {
  const wrap = document.createElement("div");
  wrap.className = "scenes";
  scenes.forEach((s) => {
    const card = document.createElement("div");
    card.className = "scene-card";
    const title = document.createElement("div");
    title.className = "scene-title";
    title.textContent = `Scène ${s.scene || ""} — ${s.visual_query || ""}`;
    card.appendChild(title);

    if (s.media && s.media.is_illustration) {
      const badge = document.createElement("div");
      badge.className = "badge-illus";
      badge.textContent = "Illustration technique générée — non photographique";
      card.appendChild(badge);
    }
    if (s.media && s.media.url) {
      if (s.media.type === "video") {
        const vid = document.createElement("video");
        vid.className = "scene-media"; vid.src = s.media.url;
        vid.controls = true; vid.muted = true; vid.playsInline = true; vid.preload = "metadata";
        vid.addEventListener("click", () => { if (vid.requestFullscreen) vid.requestFullscreen(); });
        card.appendChild(vid);
      } else {
        const img = document.createElement("img");
        img.className = "scene-media"; img.src = s.media.url;
        img.alt = s.visual_query || "média"; img.loading = "lazy";
        img.addEventListener("click", () => { if (img.requestFullscreen) img.requestFullscreen(); });
        card.appendChild(img);
      }
    }
    const narr = document.createElement("div");
    narr.className = "scene-narration"; narr.innerHTML = md(s.narration || "");
    card.appendChild(narr);

    if (s.audio && s.audio.audio_url) {
      const audio = document.createElement("audio");
      audio.className = "scene-audio"; audio.src = s.audio.audio_url;
      audio.controls = true; audio.preload = "metadata";
      card.appendChild(audio);
    }
    if (s.media && s.media.source) {
      const srcEl = document.createElement("div");
      srcEl.className = "scene-query";
      srcEl.textContent = "Source média : " + s.media.source;
      card.appendChild(srcEl);
    }
    wrap.appendChild(card);
  });

  const renderBtn = document.createElement("button");
  renderBtn.className = "render-btn";
  renderBtn.textContent = "🎬 Assembler la vidéo finale (9:16)";
  wrap.appendChild(renderBtn);
  const videoResultWrap = document.createElement("div");
  wrap.appendChild(videoResultWrap);

  renderBtn.addEventListener("click", async () => {
    renderBtn.disabled = true;
    renderBtn.textContent = "⏳ Montage en cours (30 à 90 s)...";
    videoResultWrap.innerHTML = "";
    try {
      const res = await fetch("/api/video", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ topic, num_scenes: scenes.length }),
      });
      if (res.status === 401) { clearCode(); showLogin("Session expirée."); return; }
      const raw = await res.text();
      let data;
      try { data = JSON.parse(raw); } catch { throw new Error("Réponse serveur invalide. Réessaie."); }
      if (!res.ok) {
        const msg = typeof data.detail === "string" ? data.detail : (data.detail && data.detail.message) || "Erreur montage";
        throw new Error(msg);
      }
      const url = data.video.video_url;
      videoResultWrap.innerHTML = `
        <div class="final-video-box">
          <div class="scene-title">✅ Vidéo finale prête (${data.video.duration} s)</div>
          <video class="final-video" src="${url}" controls playsinline></video>
          <a class="download-link" href="${url}" download>Télécharger le MP4</a>
        </div>`;
      renderBtn.textContent = "✅ Vidéo générée";
      scrollDown();
    } catch (err) {
      renderBtn.disabled = false;
      renderBtn.textContent = "🎬 Réessayer le montage";
      const errEl = document.createElement("div");
      errEl.className = "msg zeus";
      errEl.textContent = "Erreur montage : " + err.message;
      videoResultWrap.appendChild(errEl);
    }
  });

  chatEl.appendChild(wrap);
  scrollDown();
}

function showToast(text) {
  modeToast.textContent = text;
  modeToast.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => modeToast.classList.remove("show"), 1600);
}

const SUGGESTIONS = {
  discussion: [
    { text: "Explique-moi la photosynthèse en 3 phrases", label: "Discussion" },
    { text: "Raconte-moi une anecdote historique surprenante", label: "Discussion" },
    { text: "Analyse cette image (clique sur 📷 après)", label: "Discussion" }
  ],
  video: [
    { text: "La modernisation de l'armée ivoirienne", label: "Vidéo" },
    { text: "L'arrivée du Hongdu L-15 Falcon en Côte d'Ivoire", label: "Vidéo" },
    { text: "L'histoire des pharaons d'Égypte", label: "Vidéo" }
  ],
  securite: [
    { text: "Analyse les en-têtes de sécurité de mon-site.com", label: "Sécurité" },
    { text: "Comment créer un mot de passe vraiment sûr ?", label: "Sécurité" },
    { text: "Explique-moi le RGPD en 3 points", label: "Sécurité" }
  ],
  labo: [
    { text: "Je veux scanner les ports de mon propre serveur", label: "Laboratoire" },
    { text: "Quels outils pour tester mon APK ?", label: "Laboratoire" }
  ]
};

function initModePane(mode) {
  chatEl.innerHTML = "";
  const welcome = document.createElement("div");
  welcome.className = "msg zeus";
  welcome.innerHTML = md(MODES[mode].welcome);
  chatEl.appendChild(welcome);

  const sugs = SUGGESTIONS[mode] || [];
  if (sugs.length) {
    const box = document.createElement("div");
    box.className = "suggestions";
    sugs.forEach((sg) => {
      const card = document.createElement("div");
      card.className = `suggestion sug-${mode}`;
      card.innerHTML = `<div class="sug-label">${sg.label}</div><div class="sug-text">${sg.text}</div>`;
      card.addEventListener("click", () => {
        if (navigator.vibrate) try { navigator.vibrate(10); } catch (e) {}
        promptEl.value = sg.text;
        promptEl.dispatchEvent(new Event("input"));
        promptEl.focus();
      });
      box.appendChild(card);
    });
    chatEl.appendChild(box);
  }
}

function switchMode(newMode) {
  if (newMode === currentMode || busy) return;
  panes[currentMode].html = chatEl.innerHTML;
  panes[currentMode].history = history.slice();

  modeBadge.classList.add("pulse");
  chatEl.classList.add("switching-out");

  setTimeout(() => {
    currentMode = newMode;
    document.body.dataset.mode = newMode;
    modeBadge.textContent = MODES[newMode].label;
    modeBadge.classList.remove("pulse");

    document.querySelectorAll(".mode-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.mode === newMode);
    });

    if (panes[newMode].html) {
      chatEl.innerHTML = panes[newMode].html;
      history.length = 0;
      panes[newMode].history.forEach((h) => history.push(h));
    } else {
      initModePane(newMode);
      history.length = 0;
    }

    chatEl.classList.remove("switching-out");
    chatEl.classList.add("switching-in");
    requestAnimationFrame(() => requestAnimationFrame(() => {
      chatEl.classList.remove("switching-in");
      scrollDown();
    }));

    showToast(MODES[newMode].toast);
    promptEl.placeholder =
      newMode === "video" ? "Sujet du documentaire..." :
      newMode === "securite" ? "Cible autorisée à auditer..." :
      newMode === "labo" ? "Test sur appareil autorisé..." :
      "Message ZEUS...";
  }, 160);
}

function autoGrow() {
  promptEl.style.height = "auto";
  promptEl.style.height = Math.min(promptEl.scrollHeight, 120) + "px";
}

function initApp() {
  if (started) return;
  started = true;
  history = panes[currentMode].history;

  promptEl.addEventListener("input", autoGrow);

  formEl.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (busy) return;
    const prompt = promptEl.value.trim();
    if (!prompt && !pendingImage) return;
    busy = true;
    sendBtn.disabled = true;

    const outgoing = (currentMode === "video" && !prompt.toLowerCase().startsWith("/video"))
      ? "/video " + prompt : prompt;

    const _imgToShow = pendingImage;
    if (_imgToShow) addUserPhotoBubble(prompt, _imgToShow); else addUserBubble(prompt);
    promptEl.value = "";
    autoGrow();
    const typing = addTyping();

    try {
      let endpoint, bodyObj;
      const currentImg = pendingImage;
      if (pendingImage) {
        endpoint = "/api/vision";
        bodyObj = { prompt: prompt || "Décris cette image en français, avec précision et concision.", image_base64: pendingImage.base64, mime: pendingImage.mime };
        pendingImage = null;
        photoPreview.classList.add("hidden");
        photoPreviewImg.src = "";
      } else {
        endpoint = currentMode === "securite" ? "/api/security/audit" :
                   currentMode === "labo" ? "/api/labo/task" : "/api/ask";
        bodyObj = { prompt: outgoing, history };
      }
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(bodyObj),
      });
      if (res.status === 401) { typing.remove(); clearCode(); showLogin("Session expirée."); return; }
      const data = await res.json();
      typing.remove();
      if (!res.ok) throw new Error(data.detail || "Erreur serveur");
      addZeusMessage(data.text || "");
      if (data.report) {
        const st = (data.report.verification && data.report.verification.status) || "needs_review";
        let badge;
        if (st === "verified") badge = "✅ Tâche terminée — Vérifiée";
        else if (st === "incoherent") badge = "❌ Tâche terminée — Incohérence détectée";
        else badge = "⚠️ Tâche terminée — À vérifier";
        const sk = data.report.verification && data.report.verification.skeptical;
        let skTxt = "";
        if (sk && typeof sk.score === "number") {
          skTxt = "\n\nAudit sceptique : fiable=" + (sk.fiable ? "oui" : "non") + ", score=" + sk.score.toFixed(2);
        }
        addZeusMessage(badge + skTxt + "\n\nRapport enregistré : `" + data.report.id + "`. Ouvre **Rapports** en haut pour le détail.");
      }
      if (data.scenes && data.scenes.length) {
        addScenes(data.scenes, outgoing.replace(/^\/video\s+/i, ""));
      }
      history.push({ role: "user", content: prompt || (_imgToShow ? "Décris cette image." : "") });
      history.push({ role: "assistant", content: data.text || "" });
      panes[currentMode].history = history.slice();
    } catch (err) {
      typing.remove();
      addZeusMessage("Erreur : " + err.message);
    } finally {
      busy = false;
      sendBtn.disabled = false;
      promptEl.focus();
    }
  });

  promptEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); formEl.requestSubmit(); }
  });

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchMode(btn.dataset.mode));
  });

  newChatBtn.addEventListener("click", () => {
    panes[currentMode].html = "";
    panes[currentMode].history = [];
    history.length = 0;
    initModePane(currentMode);
    showToast("Nouvelle conversation");
  });

  document.body.dataset.mode = currentMode;
  modeBadge.textContent = MODES[currentMode].label;
  initModePane(currentMode);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.getRegistrations().then((regs) => regs.forEach((r) => r.update()));
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js?v=14").catch(() => {});
    });
  }
}

async function boot() {
  const code = getCode();
  if (!code) { showLogin(); return; }
  try {
    const info = await verifyCode(code);
    if (!info || !info.ok) {
      clearCode();
      showLogin("Code invalide ou déjà utilisé sur un autre appareil.");
      return;
    }
    hideLogin();
    initApp();
  } catch (e) {
    showLogin("Connexion impossible. Réessaie.");
  }
}
boot();


const reportsOverlay = document.getElementById("reports-overlay");
const reportsList = document.getElementById("reports-list");
const reportDetail = document.getElementById("report-detail");
const btnReports = document.getElementById("btn-reports");
const reportsClose = document.getElementById("reports-close");

async function openReports() {
  reportsOverlay.classList.remove("hidden");
  reportsList.innerHTML = "<p style='color:#9b9b9b'>Chargement...</p>";
  reportDetail.innerHTML = "";
  try {
    const res = await fetch("/api/reports", { headers: authHeaders() });
    if (res.status === 401) { reportsOverlay.classList.add("hidden"); clearCode(); showLogin("Session expirée."); return; }
    const data = await res.json();
    const reports = data.reports || [];
    if (!reports.length) {
      reportsList.innerHTML = "<p style='color:#9b9b9b'>Aucun rapport pour l’instant.</p>";
      return;
    }
    reportsList.innerHTML = reports.map((r) => {
      let badge;
      if (r.verification === "verified") badge = '<span class="badge-ok">✅ Vérifié</span>';
      else if (r.verification === "incoherent") badge = '<span class="badge-bad">❌ Incohérent</span>';
      else badge = '<span class="badge-warn">⚠️ À vérifier</span>';
      return `<div class="report-card ${r.mode}" data-id="${r.id}">
        <div class="report-title">${r.title}</div>
        <div class="report-meta">${r.mode} · ${r.created_at} · ${r.findings_count} constat(s)</div>
        ${badge}
      </div>`;
    }).join("");
    reportsList.querySelectorAll(".report-card").forEach((card) => {
      card.addEventListener("click", () => showReport(card.dataset.id));
    });
  } catch (e) {
    reportsList.innerHTML = "<p style='color:#f87171'>Erreur chargement rapports.</p>";
  }
}

async function showReport(id) {
  reportDetail.innerHTML = "<p style='color:#9b9b9b'>Chargement du rapport...</p>";
  try {
    const res = await fetch("/api/reports/" + id, { headers: authHeaders() });
    const r = await res.json();
    if (!res.ok) throw new Error(r.detail || "Erreur");
    const checks = (r.verification && r.verification.checks || [])
      .map((c) => `${c.ok ? "✅" : "⚠️"} ${c.name} — ${c.detail}`).join("<br>");
    const findings = (r.findings || []).map((f) => `
      <div class="report-finding">
        <strong>[${f.severity}] ${f.title}</strong><br>
        <span>${f.detail || ""}</span><br>
        <em style="color:#9b9b9b">Conseil : ${f.recommendation || ""}</em>
      </div>`).join("");
    const raw = r.raw_logs ? `<details style="margin-top:8px"><summary>Sortie brute</summary><pre style="white-space:pre-wrap;font-size:0.75rem">${r.raw_logs.slice(0, 2000)}</pre></details>` : "";
    reportDetail.innerHTML = `
      <h3 style="margin:0 0 6px">${r.title}</h3>
      <div class="report-meta">Mode : ${r.mode} · Cible : ${r.target || "non spécifiée"}</div>
      <p>${r.summary || ""}</p>
      <div><strong>Vérification :</strong><br>${checks || "Aucune"}</div>
      <div style="margin-top:10px"><strong>Constats :</strong>${findings || "<p>Aucun</p>"}</div>
      ${raw}
    `;
  } catch (e) {
    reportDetail.innerHTML = "<p style='color:#f87171'>Erreur : " + e.message + "</p>";
  }
}

if (btnReports) btnReports.addEventListener("click", openReports);
if (reportsClose) reportsClose.addEventListener("click", () => reportsOverlay.classList.add("hidden"));
if (reportsOverlay) reportsOverlay.addEventListener("click", (e) => { if (e.target === reportsOverlay) reportsOverlay.classList.add("hidden"); });


// ---------- Dictée vocale (Web Speech API) ----------
(function initMicButton() {
  const micBtn = document.getElementById("btn-mic");
  if (!micBtn) return;
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { micBtn.style.display = "none"; return; }
  let recognition = null;
  let active = false;

  function stop() {
    active = false;
    micBtn.classList.remove("mic-active");
    try { if (recognition) recognition.stop(); } catch (e) {}
  }

  function start() {
    if (!recognition) {
      recognition = new SR();
      recognition.lang = "fr-FR";
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.onresult = (e) => {
        let txt = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          txt += e.results[i][0].transcript;
        }
        promptEl.value = txt;
        promptEl.dispatchEvent(new Event("input"));
      };
      recognition.onerror = () => { stop(); };
      recognition.onend = () => { stop(); };
    }
    try {
      recognition.start();
      active = true;
      micBtn.classList.add("mic-active");
    } catch (e) { stop(); }
  }

  micBtn.addEventListener("click", () => { if (active) stop(); else start(); });
})();


// ---------- TTS paramètres (lecture à voix haute) ----------
(function zeusTts() {
  const LS_AUTO = "zeus_tts_auto", LS_VOICE = "zeus_tts_voice", LS_SPEED = "zeus_tts_speed";
  let auto = localStorage.getItem(LS_AUTO) !== "0";
  let voice = localStorage.getItem(LS_VOICE) || "M";
  let speed = localStorage.getItem(LS_SPEED) || "normal";
  let currentBtn = null;

  const indicator = document.createElement("div");
  indicator.className = "tts-indicator";
  indicator.innerHTML = '<span class="dot"></span>Lecture en cours';
  document.body.appendChild(indicator);

  function refresh() {
    const a=document.getElementById("set-tts-auto"), m=document.getElementById("set-voice-m"), f=document.getElementById("set-voice-f");
    const sl=document.getElementById("set-speed-slow"), sn=document.getElementById("set-speed-normal"), sf=document.getElementById("set-speed-fast");
    if (a){a.textContent=auto?"Activée":"Coupée"; a.classList.toggle("on",auto);}
    if (m) m.classList.toggle("active", voice==="M");
    if (f) f.classList.toggle("active", voice==="F");
    if (sl) sl.classList.toggle("active", speed==="slow");
    if (sn) sn.classList.toggle("active", speed==="normal");
    if (sf) sf.classList.toggle("active", speed==="fast");
  }

  function speak(text, btn) {
    if (!("speechSynthesis" in window)) return;
    const clean=(text||"").replace(/[*#`_>]/g,"").trim();
    if (!clean) return;
    speechSynthesis.cancel();
    if (currentBtn) currentBtn.classList.remove("tts-playing");
    currentBtn = btn||null;
    if (currentBtn) currentBtn.classList.add("tts-playing");
    indicator.classList.add("visible");
    const u = new SpeechSynthesisUtterance(clean);
    u.lang="fr-FR"; u.rate = speed==="slow"?0.85:speed==="fast"?1.25:1.05;
    u.pitch = voice==="M"?0.7:1.15;
    const voices=speechSynthesis.getVoices();
    const fr=voices.find(v=>/^fr/i.test(v.lang)&&(voice==="M"?/thomas|rémy|remy|henri|male|homme/i.test(v.name):/denise|amélie|amelie|female|femme|claire/i.test(v.name)))||voices.find(v=>/^fr/i.test(v.lang));
    if (fr) u.voice=fr;
    u.onend=u.onerror=()=>{indicator.classList.remove("visible"); if(currentBtn){currentBtn.classList.remove("tts-playing"); currentBtn=null;}};
    speechSynthesis.speak(u);
  }

  window.zeusAttachTts = function(div, text) {
    const btn = document.createElement("button");
    btn.type="button"; btn.className="speak-btn"; btn.textContent="🔊 Lire";
    btn.addEventListener("click", () => speak(text, btn));
    div.appendChild(btn);
    if (auto && text && !text.toLowerCase().startsWith("erreur")) speak(text, btn);
  };
  window.zeusSpeak = speak;

  const modal=document.getElementById("settings-modal"), bset=document.getElementById("btn-settings"), bclose=document.getElementById("settings-close");
  if (bset&&modal) bset.addEventListener("click", () => {modal.classList.remove("hidden"); refresh();});
  if (bclose) bclose.addEventListener("click", () => modal.classList.add("hidden"));
  if (modal) modal.addEventListener("click", (e)=>{ if(e.target===modal) modal.classList.add("hidden"); });
  const a=document.getElementById("set-tts-auto"), m=document.getElementById("set-voice-m"), f=document.getElementById("set-voice-f");
  const sl=document.getElementById("set-speed-slow"), sn=document.getElementById("set-speed-normal"), sf=document.getElementById("set-speed-fast");
  if (a) a.addEventListener("click",()=>{auto=!auto;localStorage.setItem(LS_AUTO,auto?"1":"0");refresh();});
  if (m) m.addEventListener("click",()=>{voice="M";localStorage.setItem(LS_VOICE,"M");refresh();});
  if (f) f.addEventListener("click",()=>{voice="F";localStorage.setItem(LS_VOICE,"F");refresh();});
  if (sl) sl.addEventListener("click",()=>{speed="slow";localStorage.setItem(LS_SPEED,"slow");refresh();});
  if (sn) sn.addEventListener("click",()=>{speed="normal";localStorage.setItem(LS_SPEED,"normal");refresh();});
  if (sf) sf.addEventListener("click",()=>{speed="fast";localStorage.setItem(LS_SPEED,"fast");refresh();});
  refresh();
})();


// ---------- Scroll-bottom flottant ----------
(function zeusScrollBottom() {
  const btn = document.getElementById("scroll-bottom");
  if (!btn) return;
  chatEl.addEventListener("scroll", () => {
    const atBottom = chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight < 120;
    btn.classList.toggle("hidden", atBottom);
  });
  btn.addEventListener("click", () => {
    chatEl.scrollTo({ top: chatEl.scrollHeight, behavior: "smooth" });
  });
})();

// ---------- Statut en ligne / hors ligne ----------
(function zeusOnOffline() {
  const dot = document.getElementById("stat-dot");
  if (!dot) return;
  function refresh() {
    const off = !navigator.onLine;
    dot.classList.toggle("offline", off);
    dot.title = off ? "Hors ligne" : "En ligne";
  }
  window.addEventListener("online", refresh);
  window.addEventListener("offline", refresh);
  refresh();
})();

// ---------- Thème étendu (rose, forêt, auto) ----------
(function zeusThemeExt() {
  const LS = "zeus_theme";
  const mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function resolve(th) {
    if (th === "auto") {
      if (mq && !mq.matches) return "dark"; // auto + light -> thème clair simplifié (dark par défaut)
      return "night";
    }
    return th;
  }
  function apply(th) {
    const real = resolve(th);
    if (!real || real === "dark") document.body.removeAttribute("data-theme");
    else document.body.setAttribute("data-theme", real);
    document.querySelectorAll('[id^="set-theme-"]').forEach(b => b.classList.remove("active"));
    const btn = document.getElementById("set-theme-" + th);
    if (btn) btn.classList.add("active");
    // Meta theme-color dynamique
    const tc = document.querySelector('meta[name="theme-color"]');
    if (tc) {
      const map = { dark: "#0d0d0d", night: "#050a15", amber: "#120d07", rose: "#0f0512", forest: "#051309", auto: "#050a15" };
      tc.setAttribute("content", map[th] || "#0d0d0d");
    }
  }
  apply(localStorage.getItem(LS) || "dark");
  ["dark","night","amber","rose","forest","auto"].forEach(id => {
    const btn = document.getElementById("set-theme-" + id);
    if (btn) btn.addEventListener("click", () => { localStorage.setItem(LS, id); apply(id); });
  });
  if (mq) mq.addEventListener("change", () => {
    if ((localStorage.getItem(LS) || "dark") === "auto") apply("auto");
  });
})();

// ---------- Install prompt (PWA) ----------
(function zeusInstallPrompt() {
  let deferred = null;
  const btn = document.getElementById("btn-install");
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e;
    if (btn) { btn.style.display = "inline-block"; }
  });
  if (btn) {
    btn.addEventListener("click", async () => {
      if (!deferred) { btn.textContent = "Déjà installée"; return; }
      deferred.prompt();
      const choice = await deferred.userChoice;
      if (choice.outcome === "accepted") btn.textContent = "✅ Installée";
      deferred = null;
    });
  }
})();

// ---------- Haptique sur les boutons importants ----------
document.addEventListener("click", (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (navigator.vibrate) try { navigator.vibrate(8); } catch (err) {}
});
