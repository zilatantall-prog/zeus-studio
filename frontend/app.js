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
    navigator.serviceWorker.register("/sw.js?v=4").catch(() => {});
  });
}
