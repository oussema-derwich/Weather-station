document.addEventListener("DOMContentLoaded", () => {
  const chatbot = document.getElementById("chatbot");
  const toggleBtn = document.getElementById("chatbot-toggle-btn");
  const inputField = document.getElementById("chatbot-input-field");
  const sendBtn = document.getElementById("chatbot-send-btn");
  const messagesContainer = document.getElementById("chatbot-messages");
  const temperatureChartCanvas = document.getElementById('temperatureChart');
  const humidityPressureChartCanvas = document.getElementById('humidityPressureChart');
  
  // Chargement des messages sauvegardés du localStorage
  const savedMessages = loadMessages();
  if (savedMessages && savedMessages.length > 0) {
    savedMessages.forEach(msg => {
      addMessage(msg.text, msg.sender, false);
    });
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  } else {
    // Message d'accueil si pas d'historique
    addMessage("Bonjour ! Je suis votre assistant météo. Comment puis-je vous aider aujourd'hui ?", "bot", false);
  }

  toggleBtn.addEventListener("click", () => {
    chatbot.style.display = chatbot.style.display === "none" ? "flex" : "none";
    if (chatbot.style.display === "flex") {
      inputField.focus();
    }
  });

  sendBtn.addEventListener("click", sendMessage);
  
  // Ajouter la possibilité d'envoyer avec la touche Entrée
  inputField.addEventListener("keypress", (e) => {
    if (e.key === "Enter") {
      sendMessage();
    }
  });

  function sendMessage() {
    const userMessage = inputField.value.trim();
    if (userMessage) {
      // Add the user's message to the chat
      addMessage(userMessage, "user", true);

      // Clear the input field
      inputField.value = "";

      // Show a typing indicator
      const typingIndicator = document.createElement("div");
      typingIndicator.classList.add("chat-message", "bot", "typing-indicator");
      typingIndicator.innerHTML = `
        <div class="message-avatar">
          <img src="/static/icons/bot-icon.png" alt="Bot" class="message-icon">
        </div>
        <div class="typing-animation">
          <span></span>
          <span></span>
          <span></span>
        </div>
      `;
      messagesContainer.appendChild(typingIndicator);
      messagesContainer.scrollTop = messagesContainer.scrollHeight;

      // Simulate a delay for the bot's response
      setTimeout(() => {
        fetch(`/chatbot?query=${encodeURIComponent(userMessage)}`)
          .then((response) => {
            if (!response.ok) {
              throw new Error("Network response was not ok");
            }
            return response.text();
          })
          .then((botMessage) => {
            // Remove the typing indicator
            typingIndicator.remove();

            // Add the bot's response
            addMessage(botMessage, "bot", true);
          })
          .catch(() => {
            // Remove the typing indicator
            typingIndicator.remove();

            // Add an error message
            addMessage(
              "Je suis désolé, une erreur s'est produite. Veuillez réessayer plus tard.",
              "bot",
              true
            );
          });
      }, 1000); // Simulate a 1-second delay
    }
  }

  function addMessage(text, sender, save = true) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("chat-message", sender);

    if (sender === "bot") {
      // Bot message with avatar
      const avatarDiv = document.createElement("div");
      avatarDiv.classList.add("message-avatar");

      const botIcon = document.createElement("img");
      botIcon.src = "/static/icons/bot-icon.png";
      botIcon.alt = "Bot";
      botIcon.classList.add("message-icon");

      avatarDiv.appendChild(botIcon);
      messageDiv.appendChild(avatarDiv);

      const messageBubble = document.createElement("div");
      messageBubble.classList.add("message-bubble");

      // Format text with HTML if necessary
      if (text.includes("<") && text.includes(">")) {
        messageBubble.innerHTML = text;
      } else {
        const linkedText = text.replace(
          /(https?:\/\/[^\s]+)/g,
          '<a href="$1" target="_blank">$1</a>'
        );
        messageBubble.innerHTML = linkedText;
      }

      const timeSpan = document.createElement("span");
      timeSpan.classList.add("message-time");
      timeSpan.textContent = getCurrentTime();
      messageBubble.appendChild(timeSpan);

      messageDiv.appendChild(messageBubble);
    } else {
      // User message
      const messageBubble = document.createElement("div");
      messageBubble.classList.add("message-bubble");
      messageBubble.textContent = text;

      const timeSpan = document.createElement("span");
      timeSpan.classList.add("message-time");
      timeSpan.textContent = getCurrentTime();
      messageBubble.appendChild(timeSpan);

      messageDiv.appendChild(messageBubble);

      const avatarDiv = document.createElement("div");
      avatarDiv.classList.add("message-avatar", "user-avatar");
      avatarDiv.innerHTML = '<i class="fas fa-user"></i>';
      messageDiv.appendChild(avatarDiv);
    }

    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    if (save) {
      saveMessage(text, sender);
    }
  }
  
  // Obtenir l'heure actuelle formatée
  function getCurrentTime() {
    const now = new Date();
    return now.getHours().toString().padStart(2, '0') + ':' + 
           now.getMinutes().toString().padStart(2, '0');
  }
  
  // Fonctions pour gérer le localStorage
  function saveMessage(text, sender) {
    let messages = loadMessages() || [];
    messages.push({ text, sender, timestamp: new Date().getTime() });
    
    // Limiter à 50 messages maximum pour ne pas surcharger le localStorage
    if (messages.length > 50) {
      messages = messages.slice(messages.length - 50);
    }
    
    localStorage.setItem('chatHistory', JSON.stringify(messages));
  }
  
  function loadMessages() {
    const savedMessages = localStorage.getItem('chatHistory');
    return savedMessages ? JSON.parse(savedMessages) : null;
  }
  
  // Fonction pour effacer l'historique des messages
  window.clearChatHistory = function() {
    localStorage.removeItem('chatHistory');
    messagesContainer.innerHTML = '';
    addMessage("Historique effacé. Comment puis-je vous aider ?", "bot");
  };
  
  if (!temperatureChartCanvas || !humidityPressureChartCanvas) {
    console.error('Canvas elements for charts not found.');
  } else {
    console.log('Charts initialized successfully.');
  }

  const chatbotToggle = document.getElementById("chatbot-toggle");
  const chatbotContainer = document.querySelector(".chatbot-container");
  const chatbotClose = document.getElementById("chatbot-close");
  const chatbotMinimize = document.getElementById("chatbot-minimize");
  const chatbotSend = document.getElementById("chatbot-send");
  const chatbotQuery = document.getElementById("chatbot-query");
  const chatbotMessages = document.getElementById("chatbot-messages");

  chatbotToggle.addEventListener("click", () => {
    chatbotContainer.classList.toggle("collapsed");
  });

  chatbotClose.addEventListener("click", () => {
    chatbotContainer.classList.add("collapsed");
  });

  chatbotMinimize.addEventListener("click", () => {
    chatbotContainer.classList.toggle("minimized");
  });

  chatbotSend.addEventListener("click", sendChatbotMessage);
  chatbotQuery.addEventListener("keypress", (e) => {
    if (e.key === "Enter") sendChatbotMessage();
  });

  function sendChatbotMessage() {
    const query = chatbotQuery.value.trim();
    if (!query) return;

    addChatbotMessage(query, "user");
    chatbotQuery.value = "";

    // Add typing animation
    const typingIndicator = document.createElement("div");
    typingIndicator.className = "chatbot-message bot typing-animation";
    typingIndicator.innerHTML = "<span></span><span></span><span></span>";
    chatbotMessages.appendChild(typingIndicator);
    chatbotMessages.scrollTop = chatbotMessages.scrollHeight;

    // Simulate a delay for the bot's response
    setTimeout(() => {
      const response = getProfessionalResponse(query);
      typingIndicator.remove();
      addChatbotMessage(response, "bot");
    }, 1000);
  }

  function addChatbotMessage(text, sender) {
    const messageElement = document.createElement("div");
    messageElement.classList.add("chatbot-message", sender);
    messageElement.textContent = text;
    chatbotMessages.appendChild(messageElement);
    chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
  }

  function getProfessionalResponse(query) {
    const lowerQuery = query.toLowerCase();

    if (lowerQuery.includes("salut") || lowerQuery.includes("bonjour")) {
      return "Bonjour ! Comment puis-je vous aider aujourd'hui ?";
    } else if (lowerQuery.includes("température") || lowerQuery.includes("météo")) {
      return "Actuellement, il fait 18°C avec un ciel nuageux. Le vent souffle à 10 km/h.";
    } else if (lowerQuery.includes("aide")) {
      return "Je peux vous fournir des informations sur la météo, des recommandations vestimentaires ou répondre à vos questions sur les conditions extérieures.";
    } else {
      return "Je suis désolé, je ne comprends pas votre demande. Veuillez poser une question sur la météo, les vêtements ou les sorties.";
    }
  }
  
  // Frontend chatbot logic for user interaction.

  document.addEventListener("DOMContentLoaded", () => {
    const chatbotMessages = document.getElementById("chatbot-messages");
    const chatbotQuery = document.getElementById("chatbot-query");
    const chatbotSend = document.getElementById("chatbot-send");

    chatbotSend.addEventListener("click", sendMessage);
    chatbotQuery.addEventListener("keypress", (e) => {
      if (e.key === "Enter") sendMessage();
    });

    function sendMessage() {
      const userMessage = chatbotQuery.value.trim();
      if (!userMessage) return;

      addMessage(userMessage, "user");
      chatbotQuery.value = "";

      // Simulate bot response
      setTimeout(() => {
        fetch(`/chatbot?query=${encodeURIComponent(userMessage)}`)
          .then((response) => response.text())
          .then((botResponse) => {
            addMessage(botResponse, "bot");
          })
          .catch(() => {
            addMessage("Je suis désolé, une erreur s'est produite. Veuillez réessayer.", "bot");
          });
      }, 1000);
    }

    function addMessage(text, sender) {
      const messageDiv = document.createElement("div");
      messageDiv.classList.add("chatbot-message", sender);
      messageDiv.textContent = text;
      chatbotMessages.appendChild(messageDiv);
      chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
    }
  });
});