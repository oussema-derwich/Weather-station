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
            borderColor: '#4A90E2',
            backgroundColor: 'rgba(74, 144, 226, 0.1)',
            fill: true,
            tension: 0.4
          },
          {
            label: 'Humidité (%)',
            data: hums.reverse(),
            borderColor: '#50E3C2',
            backgroundColor: 'rgba(80, 227, 194, 0.1)',
            fill: true,
            tension: 0.4
          },
          {
            label: 'Pression (hPa)',
            data: press.reverse(),
            borderColor: '#F5A623',
            backgroundColor: 'rgba(245, 166, 35, 0.1)',
            fill: true,
            tension: 0.4
          }
        ]
      },
      options: {
        responsive: true,
        plugins: {
          title: {
            display: true,
            text: 'Données météorologiques récentes',
            font: {
              family: 'Montserrat, sans-serif',
              size: 16,
              weight: 'bold'
            },
            padding: {
              top: 10,
              bottom: 20
            }
          },
          legend: {
            position: 'top'
          },
          tooltip: {
            mode: 'index',
            intersect: false
          }
        },
        animation: {
          easing: 'easeOutQuart',
          duration: 1200
        },
        scales: {
          y: {
            beginAtZero: false,
            title: {
              display: true,
              text: 'Valeurs'
            }
          },
          x: {
            title: {
              display: true,
              text: 'Heure'
            }
          }
        }
      }
    });
  });
