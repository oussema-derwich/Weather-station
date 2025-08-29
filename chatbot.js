// Unified and professional chatbot logic for weather queries.

function getProfessionalResponse(query) {
  const lowerQuery = query.toLowerCase();

  if (lowerQuery.includes("salut") || lowerQuery.includes("bonjour")) {
    return "Bonjour ! Comment puis-je vous aider aujourd'hui ?";
  } else if (lowerQuery.includes("température") || lowerQuery.includes("météo")) {
    return "Actuellement, il fait 18°C avec un ciel nuageux. Le vent souffle à 10 km/h.";
  } else if (lowerQuery.includes("prévisions") || lowerQuery.includes("demain")) {
    return "Demain, le temps sera ensoleillé avec une température maximale de 22°C.";
  } else if (lowerQuery.includes("alerte")) {
    return "Aucune alerte météo en cours pour votre région.";
  } else if (lowerQuery.includes("humidité")) {
    return "L'humidité actuelle est de 65%.";
  } else if (lowerQuery.includes("vent")) {
    return "La vitesse du vent est actuellement de 10 km/h.";
  } else if (lowerQuery.includes("pluie")) {
    return "Il n'y a pas de précipitations prévues pour aujourd'hui.";
  } else if (lowerQuery.includes("merci")) {
    return "Avec plaisir ! Si vous avez d'autres questions, n'hésitez pas à demander.";
  } else if (lowerQuery.includes("au revoir")) {
    return "Au revoir ! Passez une excellente journée.";
  } else {
    return "Je suis désolé, je ne comprends pas votre demande. Veuillez poser une question sur la météo, les prévisions ou les conditions actuelles.";
  }
}

module.exports = { getProfessionalResponse };