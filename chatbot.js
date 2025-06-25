// This file implements a simple chatbot for weather queries.

// Dummy weather data function: replace with actual API integration as needed.
function getCurrentWeather() {
    // Example dummy weather data
    return {
        temperature: 18,
        condition: 'Cloudy', // Options: 'Sunny', 'Rainy', 'Cloudy', 'Snowy'
        windSpeed: 10
    };
}

// Provides clothing recommendation based on temperature.
function getClothingRecommendation(weather) {
    if (weather.temperature < 10) {
        return 'It is quite cold. Wear a coat, and maybe a scarf!';
    } else if (weather.temperature < 20) {
        return 'It is a bit chilly. Consider a light jacket.';
    } else {
        return 'It is warm outside. A t-shirt and shorts should be fine.';
    }
}

// Determines if it is a good time to go outside.
function canGoOut(weather) {
    if (weather.condition === 'Rainy' || weather.condition === 'Snowy') {
        return false;
    }
    return true;
}

// Analyzes user query and returns an appropriate response.
function answerQuery(query) {
    const lowerQuery = query.toLowerCase();
    const weather = getCurrentWeather();

    if(lowerQuery.includes('weather')) {
        return `The current weather is ${weather.condition} with a temperature of ${weather.temperature}°C and wind speed of ${weather.windSpeed} km/h.`;
    } else if(lowerQuery.includes('clothes') || lowerQuery.includes('wear')) {
        const recommendation = getClothingRecommendation(weather);
        return `Clothing recommendation: ${recommendation}`;
    } else if(lowerQuery.includes('go out')) {
        return canGoOut(weather)
            ? 'Yes, it is a good time to go out!'
            : 'It might be better to stay indoors due to unfavorable weather conditions.';
    } else {
        return 'Sorry, I did not understand your question. Please ask about weather, clothing recommendations, or going out.';
    }
}

module.exports = { answerQuery };