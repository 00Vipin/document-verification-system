const stats = JSON.parse(document.getElementById("stats").textContent);

new Chart(document.getElementById("categoryChart"), {
  type: "doughnut",
  data: {
    labels: Object.keys(stats.categories),
    datasets: [{ data: Object.values(stats.categories) }],
  },
  options: { maintainAspectRatio: false, animation: false,
             plugins: { legend: { position: "right" }, colors: { forceOverride: true } } },
});

new Chart(document.getElementById("monthChart"), {
  type: "bar",
  data: { labels: stats.months, datasets: [{ label: "Uploads", data: stats.monthly }] },
  options: { maintainAspectRatio: false, animation: false,
             scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
});
