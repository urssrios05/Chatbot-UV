const sendBtn = document.getElementById("send-btn");
const userInput = document.getElementById("user-input");
const chatBox = document.getElementById("chat-box");

// Añadir mensajes al chat
function addMessage(text, sender) {
    const msg = document.createElement("div");
    msg.classList.add("message");
    msg.classList.add(sender === "user" ? "user-message" : "bot-message");
    msg.textContent = text;
    chatBox.appendChild(msg);
    chatBox.scrollTop = chatBox.scrollHeight;
}

// Añadir indicador de "escribiendo..."
function addTypingIndicator() {
    const typing = document.createElement("div");
    typing.id = "typing-indicator";
    typing.classList.add("bot-message", "typing");
    typing.textContent = "Asistente UV está escribiendo...";
    chatBox.appendChild(typing);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function removeTypingIndicator() {
    const typing = document.getElementById("typing-indicator");
    if (typing) typing.remove();
}

// Función para enviar mensaje al backend
async function sendMessage() {
    const message = userInput.value.trim();
    if (message === "") return;

    addMessage(message, "user");
    userInput.value = "";

    // Mostrar "typing..."
    addTypingIndicator();

    const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
    });

    const data = await response.json();

    // Remover typing
    removeTypingIndicator();

    addMessage(data.reply, "bot");
}

// Evento click del botón
sendBtn.addEventListener("click", sendMessage);

// Enviar con Enter
userInput.addEventListener("keypress", function (e) {
    if (e.key === "Enter") sendMessage();
});

// ===============================
//    MENSAJE DE BIENVENIDA
// ===============================
async function loadWelcomeMessage() {
    const response = await fetch("/welcome");
    const data = await response.json();
    addMessage(data.reply, "bot");
}

// Ejecutar bienvenida al abrir
window.onload = loadWelcomeMessage;
