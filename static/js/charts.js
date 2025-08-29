fetch('/api/history')
  .then(res => res.json())
  .then(data => {
    const labels = data.map(d => new Date(d.timestamp.$date).toLocaleTimeString());
    const temps = data.map(d => d.temperature || 0);
    const hums = data.map(d => d.humidity || 0);
    const press = data.map(d => d.pressure || 0);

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
          easing: 'easeOutQuart',
          duration: 1200
        },
        scales: {
          y: {
            beginAtZero: false
          }
        },
        plugins: {
          tooltip: {
            mode: 'index',
            intersect: false
          }
        }
      }
    });
  })
  .catch(error => console.error('Error fetching history data:', error));
