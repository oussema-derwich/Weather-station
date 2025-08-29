document.addEventListener('DOMContentLoaded', function () {
  const applyFiltersButton = document.getElementById('apply-filters');
  const exportButton = document.getElementById('export-data');
  const dateRangeSelect = document.getElementById('date-range');
  const dataTypeSelect = document.getElementById('data-type');
  const startDateInput = document.getElementById('start-date');
  const endDateInput = document.getElementById('end-date');
  const tableBody = document.querySelector('.data-table tbody');

  applyFiltersButton.addEventListener('click', function () {
    const dateRange = dateRangeSelect.value;
    const dataType = dataTypeSelect.value;
    const startDate = startDateInput.value;
    const endDate = endDateInput.value;

    let queryParams = `date_range=${dateRange}&data_type=${dataType}`;
    if (dateRange === 'custom' && startDate && endDate) {
      queryParams += `&start_date=${startDate}&end_date=${endDate}`;
    }

    fetch(`/api/history?${queryParams}`)
      .then(response => response.json())
      .then(data => {
        tableBody.innerHTML = '';
        data.forEach(record => {
          const row = document.createElement('tr');
          row.innerHTML = `
            <td>${new Date(record.timestamp.$date).toLocaleDateString('fr-FR')}</td>
            <td>${new Date(record.timestamp.$date).toLocaleTimeString('fr-FR')}</td>
            <td>${record.temperature ? `${record.temperature.toFixed(1)}°C` : 'N/A'}</td>
            <td>${record.humidity ? `${record.humidity.toFixed(1)}%` : 'N/A'}</td>
            <td>${record.pressure ? `${record.pressure.toFixed(1)} hPa` : 'N/A'}</td>
            <td>${record.precipitation ? `${record.precipitation.toFixed(1)} mm` : 'N/A'}</td>
            <td>
              <button class="btn-icon" title="Voir détails">
                <i class="fas fa-eye"></i>
              </button>
              <button class="btn-icon" title="Exporter">
                <i class="fas fa-download"></i>
              </button>
            </td>
          `;
          tableBody.appendChild(row);
        });
      })
      .catch(error => console.error('Error fetching filtered data:', error));
  });

  exportButton.addEventListener('click', function () {
    let queryParams = `date_range=${dateRangeSelect.value}&data_type=${dataTypeSelect.value}`;
    if (dateRangeSelect.value === 'custom' && startDateInput.value && endDateInput.value) {
      queryParams += `&start_date=${startDateInput.value}&end_date=${endDateInput.value}`;
    }

    // Redirect to the export API endpoint
    window.location.href = `/api/export?${queryParams}`;
  });
});
