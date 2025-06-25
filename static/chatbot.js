document.addEventListener("DOMContentLoaded", () => {
  const chatbot = document.getElementById("chatbot");
  const toggleBtn = document.getElementById("chatbot-toggle-btn");
  const inputField = document.getElementById("chatbot-input-field");
  const sendBtn = document.getElementById("chatbot-send-btn");
  const messagesContainer = document.getElementById("chatbot-messages");

  toggleBtn.addEventListener("click", () => {
    chatbot.style.display = chatbot.style.display === "none" ? "flex" : "none";
  });

  sendBtn.addEventListener("click", () => {
    const userMessage = inputField.value.trim();
    if (userMessage) {
      addMessage(userMessage, "user");
      fetch(`/chatbot?query=${encodeURIComponent(userMessage)}`)
        .then((response) => response.text())
        .then((botMessage) => {
          addMessage(botMessage, "bot");
        })
        .catch(() => {
          addMessage("Sorry, I couldn't process your request.", "bot");
        });
      inputField.value = "";
    }
  });

  function addMessage(text, sender) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("chat-message", sender);
    if (sender === "bot") {
      const botIcon = document.createElement("img");
      botIcon.src = "/static/icons/bot-icon.png";
      botIcon.alt = "Bot";
      botIcon.classList.add("message-icon");
      messageDiv.appendChild(botIcon);
    }
    messageDiv.appendChild(document.createTextNode(text));
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }
});
