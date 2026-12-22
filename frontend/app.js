const chatEl = document.getElementById("chat");
const formEl = document.getElementById("composer");
const promptEl = document.getElementById("prompt");
const sendBtn = document.getElementById("send");
const newChatBtn = document.getElementById("new-chat");

const history = [];
let busy = false;
let currentMode = "discussion";
const MODE_INFO = {
  discussion: "Mode Discussion activé. Tu peux parler librement.",
  video: "Mode Vidéo activé. Écris ton sujet, ZEUS préparera le scénario et les scènes.",
  securite: "Mode Sécurité activé (audit / défensif). Décris la cible autorisée.",
  labo: "Mode Laboratoire (rouge) activé. Réservé aux tests sur tes appareils autorisés."
};
function setMode(mode) {
  currentMode = mode;
  document.body.dataset.mode = mode;
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
}

function md(text) {
  if (window.marked) {
    marked.setOptions({ breaks: true, gfm: true });
    return marked.parse(text || "");
  }
  return (text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\n/g, "<br>");
}

function scrollDown() {
  chatEl.scrollTop = chatEl.scrollHeight;
}

function addUserBubble(text) {
  const div = document.createElement("div");
  div.className = "msg user";
  div.textContent = text;
  chatEl.appendChild(div);
  scrollDown();
  return div;
}

function addZeusMessage(text) {
  const div = document.createElement("div");
  div.className = "msg zeus";
  div.innerHTML = md(text);
  chatEl.appendChild(div);
  scrollDown();
  return div;
}

function addTyping() {
  const div = document.createElement("div");
  div.className = "msg typing";
  div.textContent = "ZEUS réfléchit...";
  chatEl.appendChild(div);
  scrollDown();
  return div;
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
        vid.className = "scene-media";
        vid.src = s.media.url;
        vid.controls = true;
        vid.muted = true;
        vid.playsInline = true;
        vid.preload = "metadata";
        vid.addEventListener("click", () => {
          if (vid.requestFullscreen) vid.requestFullscreen();
        });
        card.appendChild(vid);
      } else {
        const img = document.createElement("img");
        img.className = "scene-media";
        img.src = s.media.url;
        img.alt = s.visual_query || "média";
        img.loading = "lazy";
        img.addEventListener("click", () => {
          if (img.requestFullscreen) img.requestFullscreen();
        });
        card.appendChild(img);
      }
    }

    const narr = document.createElement("div");
    narr.className = "scene-narration";
    narr.innerHTML = md(s.narration || "");
    card.appendChild(narr);

    if (s.audio && s.audio.audio_url) {
      const audio = document.createElement("audio");
      audio.className = "scene-audio";
      audio.src = s.audio.audio_url;
      audio.controls = true;
      audio.preload = "metadata";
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
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, num_scenes: scenes.length }),
      });
      const raw = await res.text();
      let data;
      try {
        data = JSON.parse(raw);
      } catch {
        throw new Error("Réponse serveur invalide (mémoire ou redéploiement). Réessaie.");
      }
      if (!res.ok) {
        const msg = typeof data.detail === "string"
          ? data.detail
          : (data.detail && data.detail.message) || "Erreur montage";
        if (data.detail && data.detail.qc && data.detail.qc.issues && data.detail.qc.issues.length) {
          const list = data.detail.qc.issues.map((i) => `scène ${i.scene}: ${i.type}`).join(" ; ");
          throw new Error(msg + " — " + list);
        }
        throw new Error(msg);
      }
      const url = data.video.video_url;
      videoResultWrap.innerHTML = `
        <div class="final-video-box">
          <div class="scene-title">✅ Vidéo finale prête (${data.video.duration} s)</div>
          <video class="final-video" src="${url}" controls playsinline></video>
          <a class="download-link" href="${url}" download>Télécharger le MP4</a>
        </div>
      `;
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

function autoGrow() {
  promptEl.style.height = "auto";
  promptEl.style.height = Math.min(promptEl.scrollHeight, 120) + "px";
}

promptEl.addEventListener("input", autoGrow);

formEl.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (busy) return;
  const prompt = promptEl.value.trim();
  if (!prompt) return;

  busy = true;
  sendBtn.disabled = true;
  const outgoing = (currentMode === "video" && !prompt.startsWith("/video")) ? "/video " + prompt : prompt;
  addUserBubble(prompt);
  promptEl.value = "";
  autoGrow();

  const typing = addTyping();

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: outgoing, history }),
    });
    const data = await res.json();
    typing.remove();
    if (!res.ok) throw new Error(data.detail || "Erreur serveur");
    addZeusMessage(data.text || "");
    if (data.scenes && data.scenes.length) {
      addScenes(data.scenes, prompt);
    }
    history.push({ role: "user", content: prompt });
    history.push({ role: "assistant", content: data.text || "" });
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
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    formEl.requestSubmit();
  }
});

document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    setMode(btn.dataset.mode);
    addZeusMessage(MODE_INFO[btn.dataset.mode] || ("Mode " + btn.dataset.mode));
  });
});

newChatBtn.addEventListener("click", () => {
  chatEl.innerHTML = "";
  history.length = 0;
  addZeusMessage("Nouvelle conversation. Pose-moi une question ou donne-moi un sujet de documentaire.");
});

addZeusMessage("Bonjour, je suis ZEUS. Pose-moi une question ou donne-moi un sujet de documentaire à créer.");

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.getRegistrations().then((regs) => {
    regs.forEach((r) => r.update());
  });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js?v=12").catch(() => {});
  });
}
