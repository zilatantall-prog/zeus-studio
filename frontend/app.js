const chatEl = document.getElementById("chat");
const formEl = document.getElementById("composer");
const promptEl = document.getElementById("prompt");
const sendBtn = document.getElementById("send");

const history = [];
let busy = false;

function addBubble(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  chatEl.appendChild(div);
  chatEl.scrollTop = chatEl.scrollHeight;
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

    if (s.media && s.media.url) {
      if (s.media.type === "video") {
        const vid = document.createElement("video");
        vid.className = "scene-media";
        vid.src = s.media.url;
        vid.controls = true;
        vid.muted = true;
        vid.playsInline = true;
        vid.preload = "metadata";
        card.appendChild(vid);
      } else {
        const img = document.createElement("img");
        img.className = "scene-media";
        img.src = s.media.url;
        img.alt = s.visual_query || "média";
        card.appendChild(img);
      }
    }

    const narr = document.createElement("div");
    narr.className = "scene-narration";
    narr.textContent = s.narration || "";
    card.appendChild(narr);

    if (s.audio && s.audio.audio_url) {
      const audio = document.createElement("audio");
      audio.className = "scene-audio";
      audio.src = s.audio.audio_url;
      audio.controls = true;
      audio.preload = "metadata";
      card.appendChild(audio);
    }

    wrap.appendChild(card);
  });

  // Bouton de montage final
  const renderBtn = document.createElement("button");
  renderBtn.className = "render-btn";
  renderBtn.textContent = "🎬 Assembler la vidéo finale (9:16)";
  wrap.appendChild(renderBtn);

  const videoResultWrap = document.createElement("div");
  videoResultWrap.className = "video-result";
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
        throw new Error("Le serveur a planté pendant le montage (mémoire insuffisante). Réessaie avec moins de scènes.");
      }
      if (!res.ok) throw new Error(data.detail || "Erreur montage");
      const url = data.video.video_url;
      videoResultWrap.innerHTML = `
        <div class="final-video-box">
          <div class="scene-title">✅ Vidéo finale prête (${data.video.duration} s)</div>
          <video class="final-video" src="${url}" controls playsinline></video>
          <a class="download-link" href="${url}" download>Télécharger le MP4</a>
        </div>
      `;
      renderBtn.textContent = "✅ Vidéo générée";
    } catch (err) {
      renderBtn.disabled = false;
      renderBtn.textContent = "🎬 Réessayer le montage";
      videoResultWrap.innerHTML = `<div class="msg zeus">Erreur montage : ${err.message}</div>`;
    }
  });

  chatEl.appendChild(wrap);
  chatEl.scrollTop = chatEl.scrollHeight;
}

function addTyping() {
  return addBubble("zeus typing", "ZEUS réfléchit...");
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
  addBubble("user", prompt);
  promptEl.value = "";
  autoGrow();

  const typing = addTyping();

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, history }),
    });
    const data = await res.json();
    typing.remove();
    if (!res.ok) throw new Error(data.detail || "Erreur serveur");
    addBubble("zeus", data.text);
    if (data.scenes && data.scenes.length) {
      addScenes(data.scenes, prompt);
    }
    history.push({ role: "user", content: prompt });
    history.push({ role: "assistant", content: data.text });
  } catch (err) {
    typing.remove();
    addBubble("zeus", "Erreur : " + err.message);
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

addBubble("zeus", "Bonjour, je suis ZEUS. Pose-moi une question ou donne-moi un sujet de documentaire à créer.");

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.getRegistrations().then((regs) => {
    regs.forEach((r) => r.update());
  });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js?v=7").catch(() => {});
  });
}
