// =========================================================
// Asistente Virtual UV — lógica de la interfaz de chat
// Contrato con el backend (app.py):
//   POST /chat  { message: string }  ->  { reply: string }
// =========================================================

(function () {
  "use strict";

  // ---------- Modo claro / oscuro ----------
  const THEME_KEY = "uv-chat-theme";
  const themeToggle = document.getElementById("themeToggle");

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    if (themeToggle) {
      const isDark = theme === "dark";
      themeToggle.setAttribute("aria-pressed", String(isDark));
      themeToggle.setAttribute(
        "aria-label",
        isDark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"
      );
    }
  }

  function getStoredTheme() {
    try {
      return localStorage.getItem(THEME_KEY);
    } catch (err) {
      return null;
    }
  }

  function storeTheme(theme) {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (err) {
      // Si el almacenamiento no está disponible, el tema simplemente
      // no persistirá entre visitas; no afecta el resto de la app.
    }
  }

  const systemPrefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initialTheme = getStoredTheme() || (systemPrefersDark ? "dark" : "light");
  applyTheme(initialTheme);

  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const next =
        document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      storeTheme(next);
    });
  }

  const messagesEl = document.getElementById("messages");
  const composer = document.getElementById("composer");
  const input = document.getElementById("input");
  const sendBtn = composer.querySelector(".send-btn");
  const suggestionsEl = document.getElementById("suggestions");

  const WELCOME_TEXT =
    "¡Hola! Soy el Asistente Virtual UV. Puedo ayudarte con becas, trámites, servicios escolares y normativa institucional. ¿En qué te ayudo hoy?";

  function timeNow() {
    return new Date().toLocaleTimeString("es-MX", {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  // Convierte URLs sueltas del texto de respuesta en enlaces clicables,
  // sin depender de que el backend devuelva HTML.
  function linkify(text) {
    const escaped = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    return escaped.replace(
      /(https?:\/\/[^\s]+)/g,
      (url) => `<a href="${url}" target="_blank" rel="noopener">${url}</a>`
    );
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addUserMessage(text) {
    const wrap = document.createElement("div");
    wrap.className = "msg user";
    wrap.innerHTML = `
      <div class="bubble"></div>
      <span class="msg-time">${timeNow()}</span>
    `;
    wrap.querySelector(".bubble").textContent = text;
    messagesEl.appendChild(wrap);
    scrollToBottom();
  }

  function addBotMessage(text, { isError = false } = {}) {
    const wrap = document.createElement("div");
    wrap.className = "msg bot";
    wrap.innerHTML = `
      <div class="bubble${isError ? " error" : ""}">${linkify(text)}</div>
      <span class="msg-time">${timeNow()}</span>
      ${isError ? "" : renderFeedbackHTML()}
    `;
    messagesEl.appendChild(wrap);

    if (!isError) {
      const feedback = wrap.querySelector(".feedback");
      bindFeedback(feedback);
    }

    scrollToBottom();
  }

  function renderFeedbackHTML() {
    return `
      <div class="feedback" aria-label="¿Te fue útil esta respuesta?">
        <button type="button" data-vote="up" aria-label="Respuesta útil">👍</button>
        <button type="button" data-vote="down" aria-label="Respuesta no útil">👎</button>
      </div>
    `;
  }

  function bindFeedback(feedbackEl) {
    if (!feedbackEl) return;
    feedbackEl.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-vote]");
      if (!btn) return;

      const up = feedbackEl.querySelector('[data-vote="up"]');
      const down = feedbackEl.querySelector('[data-vote="down"]');
      up.classList.remove("active-up");
      down.classList.remove("active-down");

      if (btn.dataset.vote === "up") {
        btn.classList.add("active-up");
      } else {
        btn.classList.add("active-down");
      }
      // Nota: esto solo cambia el estado visual. Si en el futuro se agrega
      // un endpoint como POST /feedback, aquí se podría enviar el voto.
    });
  }

  let typingEl = null;

  function showTyping() {
    typingEl = document.createElement("div");
    typingEl.className = "msg bot";
    typingEl.innerHTML = `
      <div class="typing" aria-label="El asistente está escribiendo">
        <span></span><span></span><span></span>
      </div>
    `;
    messagesEl.appendChild(typingEl);
    scrollToBottom();
  }

  function hideTyping() {
    if (typingEl) {
      typingEl.remove();
      typingEl = null;
    }
  }

  async function sendMessage(text) {
    const trimmed = text.trim();
    if (!trimmed) return;

    addUserMessage(trimmed);
    input.value = "";
    setBusy(true);
    showTyping();

    try {
      const res = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: trimmed }),
      });

      hideTyping();

      if (!res.ok) {
        addBotMessage(
          "No pude conectar con el servidor del asistente. Intenta de nuevo en unos momentos.",
          { isError: true }
        );
        return;
      }

      const data = await res.json();
      addBotMessage(data.reply || "No obtuve una respuesta. Intenta reformular tu pregunta.");
    } catch (err) {
      hideTyping();
      addBotMessage(
        "Hubo un problema de conexión. Verifica tu red e intenta de nuevo.",
        { isError: true }
      );
    } finally {
      setBusy(false);
      input.focus();
    }
  }

  function setBusy(isBusy) {
    sendBtn.disabled = isBusy;
    input.disabled = isBusy;
  }

  composer.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(input.value);
  });

  suggestionsEl.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    sendMessage(chip.dataset.q);
  });

  // Mensaje de bienvenida al cargar
  addBotMessage(WELCOME_TEXT);
  input.focus();
})();
