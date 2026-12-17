const promptEl = document.getElementById("prompt");
const btn = document.getElementById("generate");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");
const outputEl = document.getElementById("output");

btn.addEventListener("click", async () => {
  const prompt = promptEl.value.trim();
  if (!prompt) { statusEl.textContent = "Entre un sujet."; return; }
  btn.disabled = true;
  statusEl.textContent = "Génération en cours...";
  resultEl.classList.add("hidden");
  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur serveur");
    outputEl.textContent = `Modèle : ${data.model}\n\n${data.text}`;
    resultEl.classList.remove("hidden");
    statusEl.textContent = "Terminé.";
  } catch (e) {
    statusEl.textContent = "Erreur : " + e.message;
  } finally {
    btn.disabled = false;
  }
});

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
