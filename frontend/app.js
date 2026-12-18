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

function addScenes(scenes) {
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
      audio.preload = "none";
      card.appendChild(audio);
    }

    if (s.visual_query) {
      const q = document.createElement("div");
      q.className = "scene-query";
      q.textContent = "Requête média : " + s.visual_query;
      card.appendChild(q);
    }

    wrap.appendChild(card);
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
      addScenes(data.scenes);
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
    navigator.serviceWorker.register("/sw.js?v=6").catch(() => {});
  });
}
