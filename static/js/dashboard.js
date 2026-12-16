(function () {
  "use strict";

  function formatMoney(value) {
    return (
      "$" +
      Number(value).toLocaleString("es-MX", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    );
  }

  document.addEventListener("DOMContentLoaded", function () {
    var dataElement = document.getElementById("dashboard-data");
    if (!dataElement || typeof window.Chart === "undefined") {
      return;
    }

    var data = JSON.parse(dataElement.textContent);

    var amountCanvas = document.getElementById("chartAmount");
    if (amountCanvas) {
      new window.Chart(amountCanvas, {
        type: "bar",
        data: {
          labels: data.labels,
          datasets: [
            {
              label: "Monto pagado",
              data: data.monthly_amounts,
              backgroundColor: "#2563eb",
              borderRadius: 6,
              maxBarThickness: 36,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: "rgba(148, 163, 184, 0.2)" },
              ticks: {
                color: "#64748b",
                callback: function (value) {
                  return formatMoney(value);
                },
              },
            },
            x: {
              grid: { display: false },
              ticks: { color: "#64748b" },
            },
          },
        },
      });
    }

    var countCanvas = document.getElementById("chartCount");
    if (countCanvas) {
      new window.Chart(countCanvas, {
        type: "line",
        data: {
          labels: data.labels,
          datasets: [
            {
              label: "Cantidad de pagos",
              data: data.monthly_counts,
              borderColor: "#16a34a",
              backgroundColor: "rgba(22, 163, 74, 0.15)",
              fill: true,
              tension: 0.3,
              pointRadius: 3,
              pointBackgroundColor: "#16a34a",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: "rgba(148, 163, 184, 0.2)" },
              ticks: { color: "#64748b", precision: 0 },
            },
            x: {
              grid: { display: false },
              ticks: { color: "#64748b" },
            },
          },
        },
      });
    }
  });
})();
