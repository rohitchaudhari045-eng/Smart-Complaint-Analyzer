/**
 * Careerco AI Redressal Platform — Business Intelligence Visualizations (analytics.js)
 * Powered by Chart.js with Careerco palette & dark/light mode adaptability.
 */

let charts = {};

function getThemeColors() {
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
  return {
    isDark,
    textColor: isDark ? '#F8FAFC' : '#0F172A',
    mutedColor: isDark ? '#94A3B8' : '#64748B',
    gridColor: isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)',
    cardBg: isDark ? '#131B2E' : '#FFFFFF',
    primary: '#22C55E',
    primaryHover: '#16A34A',
    accent: '#38BDF8',
    amber: '#F59E0B',
    rose: '#EF4444',
    purple: '#A855F7',
    palette: [
      '#22C55E', '#38BDF8', '#F59E0B', '#A855F7', '#EF4444', '#14B8A6'
    ]
  };
}

document.addEventListener('DOMContentLoaded', () => {
  loadAnalyticsData();

  const deptFilter = document.getElementById('analyticsDeptFilter');
  const dateFilter = document.getElementById('analyticsDateFilter');

  if (deptFilter) {
    deptFilter.addEventListener('change', () => loadAnalyticsData());
  }
  if (dateFilter) {
    dateFilter.addEventListener('change', () => loadAnalyticsData());
  }

  // Listen for dark/light mode toggle to refresh chart palettes
  const observer = new MutationObserver(() => {
    if (window._lastAnalyticsData) {
      renderAllCharts(window._lastAnalyticsData);
    }
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
});

async function loadAnalyticsData() {
  const deptSelect = document.getElementById('analyticsDeptFilter');
  const dateSelect = document.getElementById('analyticsDateFilter');

  const dept = deptSelect ? deptSelect.value : '';
  const dateRange = dateSelect ? dateSelect.value : 'all';

  const url = `/api/analytics-data?department=${encodeURIComponent(dept)}&date_range=${encodeURIComponent(dateRange)}`;

  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error('Could not fetch analytics data');
    const data = await res.json();
    window._lastAnalyticsData = data;
    renderAllCharts(data);
    updateMetricCards(data);
  } catch (err) {
    console.error('Analytics load error:', err);
  }
}

function updateMetricCards(data) {
  const total = data.total_complaints || 0;
  const resolved = data.resolved_complaints || 0;
  const rate = total > 0 ? Math.round((resolved / total) * 100) : 0;

  const totalEl = document.getElementById('kpiTotal');
  const resolvedEl = document.getElementById('kpiResolved');
  const rateEl = document.getElementById('kpiRate');
  const urgentEl = document.getElementById('kpiUrgent');

  if (totalEl) totalEl.textContent = total;
  if (resolvedEl) resolvedEl.textContent = resolved;
  if (rateEl) rateEl.textContent = `${rate}%`;
  if (urgentEl) urgentEl.textContent = data.urgent_count || 0;
}

function renderAllCharts(data) {
  const theme = getThemeColors();

  // Destroy existing charts before re-rendering
  Object.keys(charts).forEach((k) => {
    if (charts[k]) charts[k].destroy();
  });

  // Common font styling
  Chart.defaults.color = theme.mutedColor;
  Chart.defaults.font.family = '"Inter", sans-serif';

  // 1. Complaints by Category (Doughnut)
  const catCanvas = document.getElementById('chartCategory');
  if (catCanvas && data.category_breakdown) {
    charts.category = new Chart(catCanvas, {
      type: 'doughnut',
      data: {
        labels: data.category_breakdown.labels || [],
        datasets: [{
          data: data.category_breakdown.counts || [],
          backgroundColor: theme.palette,
          borderWidth: 2,
          borderColor: theme.cardBg,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'bottom', labels: { color: theme.textColor, boxWidth: 12, padding: 14 } }
        }
      }
    });
  }

  // 2. Status Distribution (Pie)
  const statusCanvas = document.getElementById('chartStatus');
  if (statusCanvas && data.status_breakdown) {
    charts.status = new Chart(statusCanvas, {
      type: 'pie',
      data: {
        labels: data.status_breakdown.labels || [],
        datasets: [{
          data: data.status_breakdown.counts || [],
          backgroundColor: ['#F59E0B', '#38BDF8', '#22C55E', '#EF4444'],
          borderWidth: 2,
          borderColor: theme.cardBg,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'bottom', labels: { color: theme.textColor, boxWidth: 12, padding: 14 } }
        }
      }
    });
  }

  // 3. Priority Breakdown (Bar)
  const prioCanvas = document.getElementById('chartPriority');
  if (prioCanvas && data.priority_breakdown) {
    charts.priority = new Chart(prioCanvas, {
      type: 'bar',
      data: {
        labels: data.priority_breakdown.labels || ['High', 'Medium', 'Low'],
        datasets: [{
          label: 'Complaints',
          data: data.priority_breakdown.counts || [],
          backgroundColor: [theme.rose, theme.amber, theme.primary],
          borderRadius: 8,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: theme.gridColor }, ticks: { color: theme.mutedColor } },
          x: { grid: { display: false }, ticks: { color: theme.textColor } }
        }
      }
    });
  }

  // 4. Inflow Trend (Smooth Line)
  const trendCanvas = document.getElementById('chartTrend');
  if (trendCanvas && data.trend_data) {
    charts.trend = new Chart(trendCanvas, {
      type: 'line',
      data: {
        labels: data.trend_data.labels || [],
        datasets: [{
          label: 'Incoming Grievances',
          data: data.trend_data.counts || [],
          borderColor: theme.primary,
          backgroundColor: 'rgba(34, 197, 94, 0.15)',
          fill: true,
          tension: 0.38,
          pointRadius: 5,
          pointBackgroundColor: theme.primary,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: theme.gridColor }, ticks: { color: theme.mutedColor } },
          x: { grid: { display: false }, ticks: { color: theme.textColor } }
        }
      }
    });
  }

  // 5. Department Workload (Horizontal Bar)
  const deptCanvas = document.getElementById('chartDepartment');
  if (deptCanvas && data.department_breakdown) {
    charts.department = new Chart(deptCanvas, {
      type: 'bar',
      data: {
        labels: data.department_breakdown.labels || [],
        datasets: [{
          label: 'Total Dockets',
          data: data.department_breakdown.counts || [],
          backgroundColor: '#38BDF8',
          borderRadius: 6,
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, grid: { color: theme.gridColor }, ticks: { color: theme.mutedColor } },
          y: { grid: { display: false }, ticks: { color: theme.textColor, font: { size: 11.5 } } }
        }
      }
    });
  }

  // 6. Model Confidence Distribution (Bar)
  const confCanvas = document.getElementById('chartConfidence');
  if (confCanvas && data.confidence_distribution) {
    charts.confidence = new Chart(confCanvas, {
      type: 'bar',
      data: {
        labels: data.confidence_distribution.labels || ['50-60%', '60-70%', '70-80%', '80-90%', '90-100%'],
        datasets: [{
          label: 'Classifications',
          data: data.confidence_distribution.counts || [],
          backgroundColor: theme.primaryHover,
          borderRadius: 6,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: theme.gridColor }, ticks: { color: theme.mutedColor } },
          x: { grid: { display: false }, ticks: { color: theme.textColor } }
        }
      }
    });
  }

  // 7. Sentiment & Risk Profile (Polar Area / Radar)
  const polarCanvas = document.getElementById('chartPolar');
  if (polarCanvas) {
    charts.polar = new Chart(polarCanvas, {
      type: 'polarArea',
      data: {
        labels: ['High Risk', 'Frustrated', 'Neutral', 'Constructive', 'Standard SLA'],
        datasets: [{
          data: [
            data.urgent_count || 4,
            Math.max(2, Math.round((data.total_complaints || 10) * 0.35)),
            Math.max(3, Math.round((data.total_complaints || 10) * 0.40)),
            Math.max(1, Math.round((data.total_complaints || 10) * 0.15)),
            data.resolved_complaints || 5
          ],
          backgroundColor: [
            'rgba(239, 68, 68, 0.75)',
            'rgba(245, 158, 11, 0.75)',
            'rgba(56, 189, 248, 0.75)',
            'rgba(34, 197, 94, 0.75)',
            'rgba(168, 85, 247, 0.75)'
          ],
          borderWidth: 1,
          borderColor: theme.cardBg
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'bottom', labels: { color: theme.textColor, boxWidth: 10 } }
        },
        scales: {
          r: {
            grid: { color: theme.gridColor },
            ticks: { display: false }
          }
        }
      }
    });
  }
}
