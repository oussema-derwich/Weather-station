document.addEventListener("DOMContentLoaded", () => {
  const chatbotContainer = document.querySelector(".chatbot-container");
  const chatbotToggle = document.getElementById("chatbot-toggle");
  const chatbotClose = document.getElementById("chatbot-close");
  const chatbotMinimize = document.getElementById("chatbot-minimize");
  const chatbotMessages = document.getElementById("chatbot-messages");
  const chatbotQuery = document.getElementById("chatbot-query");
  const chatbotSend = document.getElementById("chatbot-send");

  chatbotToggle.addEventListener("click", () => {
    chatbotContainer.classList.toggle("collapsed");
  });

  chatbotClose.addEventListener("click", () => {
    chatbotContainer.classList.add("collapsed");
  });

  chatbotMinimize.addEventListener("click", () => {
    chatbotContainer.classList.toggle("minimized");
  });

  chatbotSend.addEventListener("click", sendMessage);
  chatbotQuery.addEventListener("keypress", (e) => {
    if (e.key === "Enter") sendMessage();
  });

  function sendMessage() {
    const userMessage = chatbotQuery.value.trim();
    if (!userMessage) return;

    addMessage(userMessage, "user");
    chatbotQuery.value = "";

    setTimeout(() => {
      const botResponse = generateBotResponse(userMessage);
      addMessage(botResponse, "bot");
    }, 1000);
  }

  function addMessage(text, sender) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("chatbot-message", sender);

    const messageBubble = document.createElement("div");
    messageBubble.classList.add("message-bubble");
    messageBubble.textContent = text;

    messageDiv.appendChild(messageBubble);
    chatbotMessages.appendChild(messageDiv);
    chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
  }

  function generateBotResponse(query) {
    const lowerQuery = query.toLowerCase();
    if (lowerQuery.includes("salut") || lowerQuery.includes("bonjour")) {
      return "Bonjour ! Je suis votre assistant météo. Posez-moi vos questions.";
    } else if (
      lowerQuery.includes("la température actuelle") ||
      lowerQuery.includes("température actuelle") ||
      lowerQuery.includes("température")
    ) {
      return "Actuellement, il fait 18°C avec un ciel nuageux. Si vous avez besoin d'autres informations, n'hésitez pas à demander.";
    } else if (lowerQuery.includes("prévisions") || lowerQuery.includes("demain")) {
      return "Demain, le temps sera ensoleillé avec une température maximale de 22°C.";
    } else if (lowerQuery.includes("alerte")) {
      return "Aucune alerte météo en cours pour votre région.";
    } else if (lowerQuery.includes("humidité")) {
      return "L'humidité actuelle est de 65%.";
    } else if (lowerQuery.includes("vent")) {
      return "La vitesse du vent est actuellement de 10 km/h.";
    } else if (lowerQuery.includes("merci")) {
      return "Avec plaisir ! Si vous avez d'autres questions, n'hésitez pas à demander.";
    } else if (lowerQuery.includes("au revoir")) {
      return "Au revoir ! Passez une excellente journée.";
    } else {
      return "Je suis désolé, je ne comprends pas votre demande. Veuillez poser une question sur la météo, les prévisions ou les conditions actuelles.";
    }
  }
});
