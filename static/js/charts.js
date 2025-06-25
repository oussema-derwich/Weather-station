fetch('/api/history')
  .then(res => res.json())
  .then(data => {
    const labels = data.map(d => new Date(d.timestamp.$date).toLocaleTimeString());
    const temps = data.map(d => d.temperature);
    const hums = data.map(d => d.humidity);
    const press = data.map(d => d.pressure);

    const ctx = document.getElementById('historyChart').getContext('2d');
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels.reverse(),
        datasets: [
          {
            label: 'Température (°C)',
            data: temps.reverse(),
            borderColor: 'red',
            fill: false
          },
          {
            label: 'Humidité (%)',
            data: hums.reverse(),
            borderColor: 'blue',
            fill: false
          },
          {
            label: 'Pression (hPa)',
            data: press.reverse(),
            borderColor: 'green',
            fill: false
          }
        ]
      },
      options: {
        responsive: true,
        animation: {
          easing: 'easeOutQuart',  // smoother easing
          duration: 1200
        },
        scales: {
          y: {
            beginAtZero: false
          }
        }
      }
    });
  });
