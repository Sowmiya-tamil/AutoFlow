/** Overview dashboard — powered by real /tracking/board & /job-cards data. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatLabel, formatDateTime, statusBadge, priorityBadge } = window.AutoFlowUI;

  async function loadOverview() {
    try {
      const [boardRes, jobsRes] = await Promise.all([
        window.AutoFlowAPI.get("/tracking/board"),
        window.AutoFlowAPI.get("/job-cards?per_page=10&sort=newest"),
      ]);

      const cols = boardRes.data.columns || {};
      const inServiceCount =
        (cols.in_progress?.length || 0) +
        (cols.diagnosing?.length || 0) +
        (cols.awaiting_parts?.length || 0) +
        (cols.quality_check?.length || 0);
      const receivedCount = cols.received?.length || 0;
      const readyCount = cols.ready_for_delivery?.length || 0;
      const deliveredCount = cols.delivered?.length || 0;
      const activeCount = receivedCount + inServiceCount + readyCount;

      const jobs = jobsRes.data || [];
      const todayStr = new Date().toISOString().slice(0, 10);
      const receivedToday = jobs.filter((j) => (j.created_at || "").slice(0, 10) === todayStr).length;

      document.getElementById("kpiActive").textContent = activeCount;
      document.getElementById("kpiReceivedToday").textContent = receivedToday;
      document.getElementById("kpiInService").textContent = inServiceCount;
      document.getElementById("kpiReady").textContent = readyCount;
      document.getElementById("kpiDelivered").textContent = deliveredCount;

      // Recent activity table
      const tbody = document.getElementById("recentJobsBody");
      if (!jobs.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="af-empty">No job cards recorded yet.</td></tr>`;
      } else {
        tbody.innerHTML = jobs
          .map(
            (jc) => `
            <tr>
              <td>
                <a class="fw-semibold text-decoration-none" href="/job-cards/${jc.id}">
                  ${escapeHtml(jc.job_number)}
                </a>
              </td>
              <td>${escapeHtml(jc.customer?.full_name || "—")}</td>
              <td>
                <div class="fw-medium small">${escapeHtml(jc.vehicle?.registration_no || "—")}</div>
                <div class="text-muted" style="font-size:0.74rem;">
                  ${escapeHtml(`${jc.vehicle?.make || ""} ${jc.vehicle?.model || ""}`.trim())}
                </div>
              </td>
              <td>${statusBadge(jc.status)}</td>
              <td>${priorityBadge(jc.priority)}</td>
              <td class="text-muted small">${formatDateTime(jc.updated_at)}</td>
            </tr>`
          )
          .join("");
      }

      // Distribution bars
      const total = boardRes.data.total_cards || 0;
      const distRows = [
        { label: "Received", count: receivedCount, color: "#64748b" },
        { label: "In Progress", count: inServiceCount, color: "#d97706" },
        { label: "Ready for Delivery", count: readyCount, color: "#2563eb" },
        { label: "Delivered", count: deliveredCount, color: "#16a34a" },
      ];
      document.getElementById("statusDistribution").innerHTML =
        total === 0
          ? `<div class="text-muted small text-center py-2">No active or historical job cards yet.</div>`
          : distRows
              .map((row) => {
                const pct = Math.round((row.count / total) * 100);
                return `
                  <div class="mb-3">
                    <div class="d-flex justify-content-between small mb-1">
                      <span class="fw-medium">${escapeHtml(row.label)}</span>
                      <span class="text-muted">${row.count} (${pct}%)</span>
                    </div>
                    <div class="af-dist-track">
                      <div class="af-dist-fill" style="width:${pct}%;background-color:${row.color};"></div>
                    </div>
                  </div>`;
              })
              .join("");

      // Branch info
      const branches = window.AutoFlowUI.getBranches();
      const bContainer = document.getElementById("branchInfoBody");
      if (!branches.length) {
        bContainer.innerHTML = `<div class="text-muted small">No active branch details available.</div>`;
      } else {
        bContainer.innerHTML = branches
          .map(
            (b) => `
            <div class="mb-2 pb-2 border-bottom last-child-no-border">
              <div class="fw-semibold small">${escapeHtml(b.name)} <span class="text-muted">(${escapeHtml(b.code)})</span></div>
              <div class="text-muted" style="font-size:0.78rem;">${escapeHtml(b.city)}${b.address ? " · " + escapeHtml(b.address) : ""}</div>
            </div>`
          )
          .join("");
      }
    } catch (err) {
      window.AutoFlowUI.showAlert(err.message || "Failed to load overview data.");
    }
  }

  await loadOverview();

  // Real-time refresh on tracking events
  ["job_card.created", "job_card.updated", "job_card.status_changed"].forEach((evt) => {
    window.AutoFlowSocket.on(evt, () => loadOverview(), `overview_${evt}`);
  });
})();
