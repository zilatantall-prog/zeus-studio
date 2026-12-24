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
const btnSettings = document.getElementById("btn-settings");
const settingsModal = document.getElementById("settings-modal");
const settingsClose = document.getElementById("settings-close");

function getDeviceId() { let d = localStorage.getItem("zeus_device"); if (!d) { d = "dev_" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36); localStorage.setItem("zeus_device", d); } return d; }
function getCode() { return localStorage.getItem("zeus_code") || ""; }
function setCode(c) { localStorage.setItem("zeus_code", c); }
function clearCode() { localStorage.removeItem("zeus_code"); }
function authHeaders() { return { "X-Zeus-Code": getCode(), "X-Zeus-Device": getDeviceId() }; }

async function verifyCode(code) {
  const res = await fetch("/api/codes/verify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code, device_id: getDeviceId() }) });
  if (!res.ok) return null;
  return await res.json();
}

function showLogin(msg) { loginOverlay.classList.remove("hidden"); chatEl.style.display = "none"; document.querySelector(".mode-bar").style.display = "none"; formEl.style.display = "none"; if (msg) loginError.textContent = msg; loginInput.focus(); }
function hideLogin() { loginOverlay.classList.add("hidden"); chatEl.style.display = ""; document.querySelector(".mode-bar").style.display = ""; formEl.style.display = ""; loginError.textContent = ""; }

loginBtn.addEventListener("click", async () => {
  const code = loginInput.value.trim().toUpperCase();
  if (!code) return;
  loginBtn.disabled = true; loginError.textContent = "";
  try {
    const info = await verifyCode(code);
    if (!info || !info.ok) { loginError.textContent = "Code invalide ou déjà utilisé sur un autre appareil."; return; }
    setCode(code); hideLogin(); initApp();
  } catch (e) { loginError.textContent = "Erreur réseau. Réessaie."; } finally { loginBtn.disabled = false; }
});
loginInput.addEventListener("keydown", (e) => { if (e.key === "Enter") loginBtn.click(); });

const MODES = {
  discussion: { label: "Discussion", toast: "⚡ Mode Discussion", welcome: "Bonjour, je suis ZEUS. Pose-moi une question ou parlons librement." },
  video: { label: "Vidéo", toast: "🎬 Mode Vidéo", welcome: "Mode Vidéo prêt. Donne-moi un sujet de documentaire à créer." },
  securite: { label: "Sécurité", toast: "🛡️ Mode Sécurité", welcome: "Mode Sécurité (audit / défensif). Décris ta cible autorisée." },
  labo: { label: "Laboratoire", toast: "🔴 Mode Laboratoire", welcome: "Mode Laboratoire activé. Réservé aux tests sur tes appareils autorisés." }
};
const panes = { discussion: { html: "", history: [] }, video: { html: "", history: [] }, securite: { html: "", history: [] }, labo: { html: "", history: [] } };
let currentMode = "discussion"; let busy = false; let toastTimer = null; let started = false; let history = [];
let pendingImage = null; let ttsEnabled = localStorage.getItem("zeus_tts") !== "0"; let ttsVoiceGender = localStorage.getItem("zeus_tts_voice") || "H";

function md(text) { if (window.marked) { marked.setOptions({ breaks: true, gfm: true }); return marked.parse(text || ""); } return (text || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/\n/g, "<br>"); }
function scrollDown() { chatEl.scrollTop = chatEl.scrollHeight; }

function addUserBubble(text) { const div = document.createElement("div"); div.className = "msg user"; div.textContent = text; chatEl.appendChild(div); scrollDown(); }
function addUserPhotoBubble(text, imgData) { const div = document.createElement("div"); div.className = "msg user"; if (imgData && imgData.base64) { const im = document.createElement("img"); im.className = "user-photo"; im.src = `data:${imgData.mime || "image/jpeg"};base64,${imgData.base64}`; div.appendChild(im); } if (text && text.trim()) { const span = document.createElement("div"); span.textContent = text; div.appendChild(span); } chatEl.appendChild(div); scrollDown(); }

function addZeusMessage(text) {
  const div = document.createElement("div"); div.className = "msg zeus";
  const content = document.createElement("div"); content.innerHTML = md(text); div.appendChild(content);
  chatEl.appendChild(div); scrollDown();
  if (window.zeusAttachTts) window.zeusAttachTts(div, text);
  const copyBtn = document.createElement("button"); copyBtn.type = "button"; copyBtn.className = "speak-btn copy-btn"; copyBtn.textContent = "📋 Copier";
  copyBtn.addEventListener("click", async () => { try { await navigator.clipboard.writeText(text || ""); copyBtn.textContent = "✅ Copié"; copyBtn.classList.add("copied"); setTimeout(() => { copyBtn.textContent = "📋 Copier"; copyBtn.classList.remove("copied"); }, 1500); } catch (e) { copyBtn.textContent = "❌ Échec"; } });
  div.appendChild(copyBtn);
}
function addTyping() { const div = document.createElement("div"); div.className = "msg typing"; div.innerHTML = '<span class="dot"></span><span class="dot"></span><span class="dot"></span>'; chatEl.appendChild(div); scrollDown(); return div; }

function addScenes(scenes, topic) { /* ... (identique à la version précédente, garder le code) ... */ }

const SUGGESTIONS = {
  discussion: [ { text: "Explique-moi la photosynthèse en 3 phrases", label: "Discussion" }, { text: "Raconte-moi une anecdote historique surprenante", label: "Discussion" }, { text: "Analyse cette image (clique sur 📷 après)", label: "Discussion" } ],
  video: [ { text: "La modernisation de l'armée ivoirienne", label: "Vidéo" }, { text: "L'arrivée du Hongdu L-15 Falcon en Côte d'Ivoire", label: "Vidéo" }, { text: "L'histoire des pharaons d'Égypte", label: "Vidéo" } ],
  securite: [ { text: "Analyse les en-têtes de sécurité de mon-site.com", label: "Sécurité" }, { text: "Comment créer un mot de passe vraiment sûr ?", label: "Sécurité" }, { text: "Explique-moi le RGPD en 3 points", label: "Sécurité" } ],
  labo: [ { text: "Je veux scanner les ports de mon propre serveur", label: "Laboratoire" }, { text: "Quels outils pour tester mon APK ?", label: "Laboratoire" } ]
};

function initModePane(mode) {
  chatEl.innerHTML = ""; const welcome = document.createElement("div"); welcome.className = "msg zeus"; welcome.innerHTML = md(MODES[mode].welcome); chatEl.appendChild(welcome);
  const sugs = SUGGESTIONS[mode] || [];
  if (sugs.length) { const box = document.createElement("div"); box.className = "suggestions"; sugs.forEach((sg) => { const card = document.createElement("div"); card.className = `suggestion sug-${mode}`; card.innerHTML = `<div class="sug-label">${sg.label}</div><div class="sug-text">${sg.text}</div>`; card.addEventListener("click", () => { if (navigator.vibrate) try { navigator.vibrate(10); } catch (e) {} promptEl.value = sg.text; promptEl.dispatchEvent(new Event("input")); promptEl.focus(); }); box.appendChild(card); }); chatEl.appendChild(box); }
}

function showToast(text) { modeToast.textContent = text; modeToast.classList.add("show"); if (toastTimer) clearTimeout(toastTimer); toastTimer = setTimeout(() => modeToast.classList.remove("show"), 1600); }

function switchMode(newMode) {
  if (newMode === currentMode || busy) return;
  panes[currentMode].html = chatEl.innerHTML; panes[currentMode].history = history.slice();
  chatEl.classList.add("switching-out");
  setTimeout(() => {
    currentMode = newMode; document.body.dataset.mode = newMode;
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === newMode));
    if (panes[newMode].html) { chatEl.innerHTML = panes[newMode].html; history.length = 0; panes[newMode].history.forEach((h) => history.push(h)); } else { initModePane(newMode); history.length = 0; }
    chatEl.classList.remove("switching-out"); chatEl.classList.add("switching-in");
    requestAnimationFrame(() => requestAnimationFrame(() => { chatEl.classList.remove("switching-in"); scrollDown(); }));
    showToast(MODES[newMode].toast);
    promptEl.placeholder = newMode === "video" ? "Sujet du documentaire..." : newMode === "securite" ? "Cible autorisée à auditer..." : newMode === "labo" ? "Test sur appareil autorisé..." : "Message ZEUS...";
  }, 160);
}

function autoGrow() { promptEl.style.height = "auto"; promptEl.style.height = Math.min(promptEl.scrollHeight, 120) + "px"; }

function initApp() {
  if (started) return; started = true; history = panes[currentMode].history;
  promptEl.addEventListener("input", autoGrow);
  formEl.addEventListener("submit", async (e) => {
    e.preventDefault(); if (busy) return; const prompt = promptEl.value.trim(); if (!prompt && !pendingImage) return;
    busy = true; sendBtn.disabled = true;
    const outgoing = (currentMode === "video" && !prompt.toLowerCase().startsWith("/video")) ? "/video " + prompt : prompt;
    const _imgToShow = pendingImage;
    if (_imgToShow) addUserPhotoBubble(prompt, _imgToShow); else addUserBubble(prompt);
    promptEl.value = ""; autoGrow(); const typing = addTyping();
    try {
      const res = await fetch(currentMode === "securite" ? "/api/security/audit" : currentMode === "labo" ? "/api/labo/task" : pendingImage ? "/api/vision" : "/api/ask", { method: "POST", headers: { "Content-Type": "application/json", ...authHeaders() }, body: JSON.stringify(pendingImage ? { prompt: prompt || "Décris cette image en français, avec précision et concision.", image_base64: pendingImage.base64, mime: pendingImage.mime } : { prompt: outgoing, history }) });
      if (res.status === 401) { typing.remove(); clearCode(); showLogin("Session expirée."); return; }
      const data = await res.json(); typing.remove(); if (!res.ok) throw new Error(data.detail || "Erreur serveur");
      addZeusMessage(data.text || ""); if (data.scenes && data.scenes.length) addScenes(data.scenes, outgoing.replace(/^\/video\s+/i, ""));
      if (data.report) { const st = (data.report.verification && data.report.verification.status) || "needs_review"; let badge; if (st === "verified") badge = "✅ Tâche terminée — Vérifiée"; else if (st === "incoherent") badge = "❌ Tâche terminée — Incohérence détectée"; else badge = "⚠️ Tâche terminée — À vérifier"; addZeusMessage(badge); }
      history.push({ role: "user", content: prompt }); history.push({ role: "assistant", content: data.text || "" }); panes[currentMode].history = history.slice();
    } catch (err) { typing.remove(); addZeusMessage("Erreur : " + err.message); } finally { busy = false; sendBtn.disabled = false; promptEl.focus(); }
  });
  promptEl.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); formEl.requestSubmit(); } });
  document.querySelectorAll(".mode-btn").forEach((btn) => { btn.addEventListener("click", () => switchMode(btn.dataset.mode)); });
  newChatBtn.addEventListener("click", () => { panes[currentMode].html = ""; panes[currentMode].history = []; history.length = 0; initModePane(currentMode); showToast("Nouvelle conversation"); });
  if (btnSettings && settingsModal) { btnSettings.addEventListener("click", () => { settingsModal.classList.remove("hidden"); }); settingsClose.addEventListener("click", () => settingsModal.classList.add("hidden")); settingsModal.addEventListener("click", (e) => { if (e.target === settingsModal) settingsModal.classList.add("hidden"); }); }
  document.body.dataset.mode = currentMode; initModePane(currentMode);
  if ("serviceWorker" in navigator) { navigator.serviceWorker.getRegistrations().then((regs) => regs.forEach((r) => r.update())); window.addEventListener("load", () => { navigator.serviceWorker.register("/sw.js?v=28").catch(() => {}); }); }
}

async function boot() {
  const code = getCode(); if (!code) { showLogin(); return; }
  try { const info = await verifyCode(code); if (!info || !info.ok) { clearCode(); showLogin("Code invalide ou déjà utilisé sur un autre appareil."); return; } hideLogin(); initApp(); } catch (e) { showLogin("Connexion impossible. Réessaie."); }
}
boot();
