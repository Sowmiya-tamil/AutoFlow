/** Multi-Branch Analytics dashboard controller connected to /api/v1/analytics/*. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatLabel, formatCurrency, showAlert } = window.AutoFlowUI;

  if (!window.AutoFlowUI.hasRole("admin", "branch_manager")) {
    showAlert("Analytics is restricted to Administrators and Branch Managers.", "warning");
    document.getElementById("branchAnalyticsBody").innerHTML =
      `<tr><td colspan="6" class="af-empty">Access restricted.</td></tr>`;
    return;
  }

  let revenueChart = null;
  let methodsChart = null;

  async function loadAnalytics() {
    const period = document.getElementById("trendPeriod").value;
    try {
      const [sumRes, brRes, trendRes, methodRes, svcRes] = await Promise.all([
        window.AutoFlowAPI.get("/analytics/summary"),
        window.AutoFlowAPI.get("/analytics/branches"),
        window.AutoFlowAPI.get(`/analytics/revenue-trend?period=${period}&days=90`),
        window.AutoFlowAPI.get("/analytics/payment-methods"),
        window.AutoFlowAPI.get("/analytics/service-metrics"),
      ]);

      const s = sumRes.data;
      document.getElementById("anInvoices").textContent = s.total_invoices;
      document.getElementById("anInvoiced").textContent = formatCurrency(s.total_invoiced);
      document.getElementById("anCollected").textContent = formatCurrency(s.total_collected);
      document.getElementById("anOutstanding").textContent = formatCurrency(s.outstanding_amount);
      document.getElementById("anPending").textContent = s.pending_payments;
      document.getElementById("anCompleted").textContent = s.total_completed_services;

      // Revenue Trend Chart
      const series = trendRes.data.series || [];
      const revCanvas = document.getElementById("revenueChart");
      const revEmpty = document.getElementById("revenueEmpty");
      if (!series.length) {
        revCanvas.classList.add("d-none");
        revEmpty.classList.remove("d-none");
      } else {
        revCanvas.classList.remove("d-none");
        revEmpty.classList.add("d-none");
        if (revenueChart) revenueChart.destroy();
        if (window.Chart) {
          revenueChart = new Chart(revCanvas, {
            type: "line",
            data: {
              labels: series.map((x) => x.period),
              datasets: [
                {
                  label: "Revenue Collected",
                  data: series.map((x) => Number(x.revenue)),
                  borderColor: "#2563eb",
                  backgroundColor: "rgba(37, 99, 235, 0.1)",
                  fill: true,
                  tension: 0.25,
                },
              ],
            },
            options: { responsive: true, plugins: { legend: { display: false } } },
          });
        }
      }

      // Payment Methods Chart
      const methods = (methodRes.data || []).filter((m) => Number(m.amount) > 0);
      const mCanvas = document.getElementById("methodsChart");
      const mEmpty = document.getElementById("methodsEmpty");
      if (!methods.length) {
        mCanvas.classList.add("d-none");
        mEmpty.classList.remove("d-none");
      } else {
        mCanvas.classList.remove("d-none");
        mEmpty.classList.add("d-none");
        if (methodsChart) methodsChart.destroy();
        if (window.Chart) {
          methodsChart = new Chart(mCanvas, {
            type: "doughnut",
            data: {
              labels: methods.map((m) => formatLabel(m.payment_method)),
              datasets: [
                {
                  data: methods.map((m) => Number(m.amount)),
                  backgroundColor: ["#2563eb", "#16a34a", "#d97706", "#64748b"],
                },
              ],
            },
            options: { responsive: true },
          });
        }
      }

      // Branch Comparison Table
      const branches = brRes.data || [];
      document.getElementById("branchAnalyticsBody").innerHTML = branches.length
        ? branches
            .map(
              (b) => `
              <tr>
                <td>
                  <div class="fw-semibold">${escapeHtml(b.branch_name)}</div>
                  <div class="text-muted" style="font-size:0.74rem;">${escapeHtml(b.city)} · ${escapeHtml(b.branch_code)}</div>
                </td>
                <td class="text-end">${b.invoice_count}</td>
                <td class="text-end fw-medium">${formatCurrency(b.revenue)}</td>
                <td class="text-end text-success">${formatCurrency(b.collected_amount)}</td>
                <td class="text-end text-danger">${formatCurrency(b.outstanding_amount)}</td>
                <td class="text-end">${b.completed_job_cards}</td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="6" class="af-empty">No branch data available.</td></tr>`;

      // Service metrics
      const svc = svcRes.data;
      document.getElementById("serviceMetricsBody").innerHTML = `
        <div class="d-flex justify-content-between py-2 border-bottom"><span>Total Job Cards</span><strong class="text-dark">${svc.total_job_cards}</strong></div>
        <div class="d-flex justify-content-between py-2 border-bottom"><span>Received</span><strong class="text-dark">${svc.received_count}</strong></div>
        <div class="d-flex justify-content-between py-2 border-bottom"><span>In Progress</span><strong class="text-dark">${svc.in_progress_count}</strong></div>
        <div class="d-flex justify-content-between py-2 border-bottom"><span>Completed</span><strong class="text-primary">${svc.completed_count}</strong></div>
        <div class="d-flex justify-content-between py-2"><span>Delivered</span><strong class="text-success">${svc.delivered_count}</strong></div>`;
    } catch (err) {
      showAlert(err.message || "Failed to load analytics.");
    }
  }

  document.getElementById("trendPeriod").addEventListener("change", loadAnalytics);
  await loadAnalytics();

  ["invoice.generated", "payment.recorded"].forEach((evt) => {
    window.AutoFlowSocket.on(evt, () => loadAnalytics(), `analytics_${evt}`);
  });
})();
