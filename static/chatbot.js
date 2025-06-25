document.addEventListener("DOMContentLoaded", () => {
  const chatbot = document.getElementById("chatbot");
  const toggleBtn = document.getElementById("chatbot-toggle-btn");
  const inputField = document.getElementById("chatbot-input-field");
  const sendBtn = document.getElementById("chatbot-send-btn");
  const messagesContainer = document.getElementById("chatbot-messages");
  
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
      // Ajouter le message de l'utilisateur
      addMessage(userMessage, "user", true);
      
      // Effacer le champ de saisie
      inputField.value = "";
      
      // Afficher l'indicateur "en train d'écrire"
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
      
      // Faire la requête
      fetch(`/chatbot?query=${encodeURIComponent(userMessage)}`)
        .then((response) => response.text())
        .then((botMessage) => {
          // Supprimer l'indicateur de frappe
          const typingIndicators = document.querySelectorAll('.typing-indicator');
          typingIndicators.forEach(indicator => indicator.remove());
          
          // Ajouter la réponse du bot
          addMessage(botMessage, "bot", true);
        })
        .catch(() => {
          // Supprimer l'indicateur de frappe
          const typingIndicators = document.querySelectorAll('.typing-indicator');
          typingIndicators.forEach(indicator => indicator.remove());
          
          // Afficher un message d'erreur
          addMessage("Désolé, je n'ai pas pu traiter votre demande.", "bot", true);
        });
    }
  }

  function addMessage(text, sender, save = true) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("chat-message", sender);
    
    // Créer la structure du message
    if (sender === "bot") {
      // Message du bot avec avatar
      const avatarDiv = document.createElement("div");
      avatarDiv.classList.add("message-avatar");
      
      const botIcon = document.createElement("img");
      botIcon.src = "/static/icons/bot-icon.png";
      botIcon.alt = "Bot";
      botIcon.classList.add("message-icon");
      
      avatarDiv.appendChild(botIcon);
      messageDiv.appendChild(avatarDiv);
      
      // Bulle de message
      const messageBubble = document.createElement("div");
      messageBubble.classList.add("message-bubble");
      
      // Formatage du texte avec HTML si nécessaire
      if (text.includes("<") && text.includes(">")) {
        messageBubble.innerHTML = text;
      } else {
        // Détection automatique des URLs
        const linkedText = text.replace(
          /(https?:\/\/[^\s]+)/g, 
          '<a href="$1" target="_blank">$1</a>'
        );
        messageBubble.innerHTML = linkedText;
      }
      
      // Ajouter l'heure
      const timeSpan = document.createElement("span");
      timeSpan.classList.add("message-time");
      timeSpan.textContent = getCurrentTime();
      messageBubble.appendChild(timeSpan);
      
      messageDiv.appendChild(messageBubble);
    } else {
      // Message de l'utilisateur
      const messageBubble = document.createElement("div");
      messageBubble.classList.add("message-bubble");
      messageBubble.textContent = text;
      
      // Ajouter l'heure
      const timeSpan = document.createElement("span");
      timeSpan.classList.add("message-time");
      timeSpan.textContent = getCurrentTime();
      messageBubble.appendChild(timeSpan);
      
      messageDiv.appendChild(messageBubble);
      
      // Avatar utilisateur (initiales ou icône)
      const avatarDiv = document.createElement("div");
      avatarDiv.classList.add("message-avatar", "user-avatar");
      avatarDiv.innerHTML = '<i class="fas fa-user"></i>';
      messageDiv.appendChild(avatarDiv);
    }
    
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    
    // Sauvegarder le message dans le localStorage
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
});
