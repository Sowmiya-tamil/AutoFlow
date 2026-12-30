/** Live Kanban Service Board integrated with /tracking/board & Socket.IO. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatDate, priorityBadge, showAlert, showToast } = window.AutoFlowUI;

  const PRIMARY_COLS = ["received", "in_progress", "ready_for_delivery", "delivered"];
  const NEXT_ACTION = {
    received: { status: "in_progress", label: "Start Service" },
    in_progress: { status: "ready_for_delivery", label: "Mark Ready" },
    ready_for_delivery: { status: "delivered", label: "Mark Delivered" },
  };

  let boardColumns = {};
  let activeBranchFilter = "";

  const searchInput = document.getElementById("boardSearch");
  const branchSelect = document.getElementById("boardBranchFilter");
  const prioritySelect = document.getElementById("boardPriorityFilter");
  const statusSelect = document.getElementById("boardStatusFilter");
  const refreshBtn = document.getElementById("boardRefreshBtn");

  // Populate branch dropdown based on permissions
  const branches = window.AutoFlowUI.getBranches();
  if (user.role === "admin") {
    branches.forEach((b) => {
      const opt = document.createElement("option");
      opt.value = b.id;
      opt.textContent = b.name;
      branchSelect.appendChild(opt);
    });
  } else {
    document.getElementById("boardBranchWrap").classList.add("d-none");
  }

  function mapToPrimaryColumn(status) {
    if (PRIMARY_COLS.includes(status)) return status;
    if (["diagnosing", "awaiting_parts", "quality_check"].includes(status)) return "in_progress";
    return null;
  }

  function canTransition(card) {
    if (user.role === "cashier") return false;
    if (user.role === "mechanic" && card.assigned_mechanic_id !== user.id) return false;
    return Boolean(NEXT_ACTION[card.status]);
  }

  function renderBoard() {
    const query = searchInput.value.trim().toLowerCase();
    const priorityFilter = prioritySelect.value;
    const statusFilter = statusSelect.value;

    const buckets = { received: [], in_progress: [], ready_for_delivery: [], delivered: [] };
    Object.entries(boardColumns).forEach(([status, cards]) => {
      const targetCol = mapToPrimaryColumn(status);
      if (!targetCol) return;
      (cards || []).forEach((card) => {
        if (priorityFilter && card.priority !== priorityFilter) return;
        if (statusFilter && targetCol !== statusFilter) return;
        if (query) {
          const hay = [
            card.job_number,
            card.customer_name,
            card.vehicle_registration_no,
            card.assigned_mechanic_name,
          ]
            .join(" ")
            .toLowerCase();
          if (!hay.includes(query)) return;
        }
        buckets[targetCol].push(card);
      });
    });

    PRIMARY_COLS.forEach((colKey) => {
      const colEl = document.getElementById(`col-${colKey}`);
      const countEl = document.getElementById(`count-${colKey}`);
      const wrapper = document.querySelector(`[data-col="${colKey}"]`);
      const items = buckets[colKey];
      countEl.textContent = items.length;

      if (statusFilter && statusFilter !== colKey) {
        wrapper.classList.add("d-none");
      } else {
        wrapper.classList.remove("d-none");
      }

      if (!items.length) {
        colEl.innerHTML = `<div class="text-center text-muted small py-4">No job cards</div>`;
        return;
      }

      colEl.innerHTML = items
        .map((card) => {
          const next = NEXT_ACTION[card.status];
          const actionBtn =
            canTransition(card) && next
              ? `<button class="btn btn-sm btn-outline-primary w-100 mt-2 js-advance"
                   data-id="${card.id}" data-status="${next.status}">
                   ${escapeHtml(next.label)}
                 </button>`
              : "";
          return `
            <div class="af-job-card" data-job-id="${card.id}">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <a href="/job-cards/${card.id}" class="fw-semibold text-decoration-none small">
                  ${escapeHtml(card.job_number)}
                </a>
                ${priorityBadge(card.priority)}
              </div>
              <div class="fw-medium small mb-1">${escapeHtml(card.customer_name || "Unknown Customer")}</div>
              <div class="text-muted small mb-2">${escapeHtml(card.vehicle_registration_no || "—")}</div>
              <div class="d-flex justify-content-between text-muted" style="font-size:0.74rem;">
                <span>${escapeHtml(card.assigned_mechanic_name || "Unassigned")}</span>
                <span>ETA: ${formatDate(card.estimated_completion)}</span>
              </div>
              ${actionBtn}
            </div>`;
        })
        .join("");
    });

    document.querySelectorAll(".js-advance").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const jobId = btn.dataset.id;
        const targetStatus = btn.dataset.status;
        btn.disabled = true;
        try {
          await window.AutoFlowAPI.put(`/tracking/job-cards/${jobId}/status`, {
            status: targetStatus,
            remarks: `Updated from live board to ${targetStatus}`,
          });
          await loadBoard();
        } catch (err) {
          showAlert(err.message || "Could not update status.");
          btn.disabled = false;
        }
      });
    });
  }

  async function loadBoard() {
    showAlert(null);
    const qs = activeBranchFilter ? `?branch_id=${encodeURIComponent(activeBranchFilter)}` : "";
    try {
      const res = await window.AutoFlowAPI.get(`/tracking/board${qs}`);
      boardColumns = res.data.columns || {};
      document.getElementById("boardLoading").classList.add("d-none");
      document.getElementById("boardGrid").classList.remove("d-none");
      renderBoard();
    } catch (err) {
      document.getElementById("boardLoading").classList.add("d-none");
      showAlert(err.message || "Failed to load live service board.");
    }
  }

  searchInput.addEventListener("input", renderBoard);
  prioritySelect.addEventListener("change", renderBoard);
  statusSelect.addEventListener("change", renderBoard);
  refreshBtn.addEventListener("click", loadBoard);

  branchSelect.addEventListener("change", () => {
    activeBranchFilter = branchSelect.value;
    if (activeBranchFilter) {
      window.AutoFlowSocket.joinBranch(activeBranchFilter);
    }
    loadBoard();
  });

  await loadBoard();

  // Deduplicated Socket.IO real-time updates
  ["job_card.created", "job_card.updated", "job_card.status_changed", "job_card.note_added"].forEach(
    (eventName) => {
      window.AutoFlowSocket.on(
        eventName,
        (payload) => {
          if (
            activeBranchFilter &&
            payload?.branch_id &&
            String(payload.branch_id) !== String(activeBranchFilter)
          ) {
            return;
          }
          loadBoard();
          if (eventName === "job_card.note_added") {
            showToast("Note Added", `Updated notes on job #${payload.job_card_id}`, "secondary");
          }
        },
        `board_${eventName}`
      );
    }
  );
})();
