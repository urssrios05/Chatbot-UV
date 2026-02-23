const sendBtn = document.getElementById("send-btn");
const userInput = document.getElementById("user-input");
const chatBox = document.getElementById("chat-box");

// ===============================
//  UI helpers (pantalla completa)
// ===============================
function setChatHeight() {
  // Si en tu HTML tienes: #header y #input-bar (o similar), ajusta aquí:
  const header = document.getElementById("header");      // opcional
  const inputBar = document.getElementById("input-bar"); // opcional

  const headerH = header ? header.offsetHeight : 0;
  const inputH = inputBar ? inputBar.offsetHeight : 0;

  // 16px extra por padding/márgenes
  const h = window.innerHeight - headerH - inputH - 16;

  if (chatBox && h > 200) {
    chatBox.style.height = `${h}px`;
  }
}

window.addEventListener("resize", setChatHeight);

// ===============================
//  Chat rendering
// ===============================
function addMessage(text, sender) {
  const msg = document.createElement("div");
  msg.classList.add("message");
  msg.classList.add(sender === "user" ? "user-message" : "bot-message");
  msg.textContent = text;

  chatBox.appendChild(msg);
  chatBox.scrollTop = chatBox.scrollHeight;
}

function addTypingIndicator() {
  // Evita duplicados
  if (document.getElementById("typing-indicator")) return;

  const typing = document.createElement("div");
  typing.id = "typing-indicator";
  typing.classList.add("message", "bot-message", "typing");
  typing.textContent = "Asistente UV está escribiendo...";

  chatBox.appendChild(typing);
  chatBox.scrollTop = chatBox.scrollHeight;
}

function removeTypingIndicator() {
  const typing = document.getElementById("typing-indicator");
  if (typing) typing.remove();
}

// ===============================
//  Estado de envío (UX)
// ===============================
function setSending(isSending) {
  sendBtn.disabled = isSending;
  userInput.disabled = isSending;

  // Opcional: cambia texto del botón mientras responde
  // sendBtn.textContent = isSending ? "Enviando..." : "Enviar";
}

// ===============================
//  Backend call
// ===============================
let controller = null;

async function sendMessage() {
  const message = userInput.value.trim();
  if (!message) return;

  // Render usuario
  addMessage(message, "user");
  userInput.value = "";
  userInput.focus();

  // Estado + typing
  setSending(true);
  addTypingIndicator();

  // Cancela llamada anterior si existía (por si el usuario spamea)
  if (controller) controller.abort();
  controller = new AbortController();

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
      signal: controller.signal,
    });

    // Si el backend falla
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();

    removeTypingIndicator();
    addMessage(data.reply ?? "No recibí respuesta del servidor.", "bot");
  } catch (err) {
    removeTypingIndicator();

    // Abort no es “error real” para el usuario
    if (err.name === "AbortError") return;

    addMessage(
      "Ocurrió un error al comunicarme con el servidor. Revisa que Flask esté corriendo y vuelve a intentar.",
      "bot"
    );
    console.error(err);
  } finally {
    setSending(false);
  }
}

// Click del botón
sendBtn.addEventListener("click", sendMessage);

// Enter para enviar, Shift+Enter para salto de línea
userInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// ===============================
//  Bienvenida
// ===============================
async function loadWelcomeMessage() {
  try {
    const response = await fetch("/welcome");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    addMessage(data.reply ?? "¡Hola! Soy el Asistente UV. ¿En qué te ayudo?", "bot");
  } catch (err) {
    addMessage("¡Hola! Soy el Asistente UV. ¿En qué te ayudo?", "bot");
    console.error(err);
  }
}

window.addEventListener("DOMContentLoaded", () => {
  setChatHeight();
  loadWelcomeMessage();
});
