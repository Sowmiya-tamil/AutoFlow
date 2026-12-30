/** Job Card detail page — Operations data + Tracking timeline, notes & transitions. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const root = document.getElementById("jcDetailRoot");
  const jobId = Number(root.dataset.jobCardId);
  const { escapeHtml, formatLabel, formatDate, formatDateTime, formatCurrency, statusBadge, priorityBadge, showAlert, showToast } =
    window.AutoFlowUI;

  const NEXT_MAP = {
    received: { status: "in_progress", label: "Start Service" },
    diagnosing: { status: "in_progress", label: "Start Service" },
    awaiting_parts: { status: "in_progress", label: "Resume Service" },
    in_progress: { status: "ready_for_delivery", label: "Mark Ready for Delivery" },
    quality_check: { status: "ready_for_delivery", label: "Mark Ready for Delivery" },
    ready_for_delivery: { status: "delivered", label: "Mark Delivered" },
  };

  async function loadAll() {
    try {
      const [jcRes, tlRes] = await Promise.all([
        window.AutoFlowAPI.get(`/job-cards/${jobId}`),
        window.AutoFlowAPI.get(`/tracking/job-cards/${jobId}/timeline`),
      ]);
      renderJobCard(jcRes.data);
      renderTimeline(tlRes.data.timeline || []);
    } catch (err) {
      showAlert(err.message || "Failed to load job card details.");
    }
  }

  function renderJobCard(jc) {
    document.getElementById("detailJobNumber").textContent = jc.job_number;
    document.getElementById("detailBadges").innerHTML = `${statusBadge(jc.status)} ${priorityBadge(jc.priority)}`;
    document.getElementById("detailCreatedAt").textContent = formatDateTime(jc.created_at);
    document.getElementById("detailEta").textContent = formatDate(jc.estimated_completion);
    document.getElementById("detailCustomer").innerHTML = jc.customer
      ? `<div class="fw-semibold">${escapeHtml(jc.customer.full_name)}</div><div class="text-muted">${escapeHtml(jc.customer.phone)}</div>`
      : "—";
    document.getElementById("detailVehicle").innerHTML = jc.vehicle
      ? `<div class="fw-semibold">${escapeHtml(jc.vehicle.registration_no)}</div><div class="text-muted">${escapeHtml(jc.vehicle.make)} ${escapeHtml(jc.vehicle.model)}</div>`
      : "—";
    document.getElementById("detailComplaint").textContent = jc.complaint_summary || "—";
    document.getElementById("detailMechanic").textContent = jc.assigned_mechanic?.full_name || "Unassigned";
    document.getElementById("detailBay").textContent = jc.bay_number || "—";
    document.getElementById("detailSubtotal").textContent = formatCurrency(jc.items_subtotal);

    // Status transition button via Tracking API
    const actionWrap = document.getElementById("detailStatusActions");
    const next = NEXT_MAP[jc.status];
    const canTransition =
      next &&
      user.role !== "cashier" &&
      (user.role !== "mechanic" || jc.assigned_mechanic_id === user.id);

    actionWrap.innerHTML = canTransition
      ? `<button id="advanceStatusBtn" class="btn btn-sm btn-primary" data-status="${next.status}">${escapeHtml(next.label)}</button>`
      : "";

    document.getElementById("advanceStatusBtn")?.addEventListener("click", async (e) => {
      const target = e.target.dataset.status;
      e.target.disabled = true;
      try {
        await window.AutoFlowAPI.put(`/tracking/job-cards/${jobId}/status`, {
          status: target,
          remarks: `Status changed to ${formatLabel(target)}`,
        });
        showToast("Status Updated", `Job moved to ${formatLabel(target)}.`, "success");
        await loadAll();
      } catch (err) {
        showAlert(err.message || "Could not transition status.");
        e.target.disabled = false;
      }
    });

    // Items table
    const canDelete = window.AutoFlowUI.hasRole("admin", "branch_manager", "service_advisor");
    const items = jc.items || [];
    const tbody = document.getElementById("detailItemsBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-3">No labour or parts items added yet.</td></tr>`;
    } else {
      tbody.innerHTML = items
        .map(
          (item) => `
          <tr>
            <td><span class="badge bg-light text-dark border text-capitalize">${escapeHtml(item.item_type)}</span></td>
            <td>${escapeHtml(item.description)}</td>
            <td class="text-end">${item.quantity}</td>
            <td class="text-end">${formatCurrency(item.unit_price)}</td>
            <td class="text-end fw-medium">${formatCurrency(item.line_total)}</td>
            <td class="text-end">
              ${
                canDelete
                  ? `<button class="btn btn-sm btn-outline-danger py-0 px-2 js-del-item" data-item-id="${item.id}">Delete</button>`
                  : `<span class="text-muted small">—</span>`
              }
            </td>
          </tr>`
        )
        .join("");

      document.querySelectorAll(".js-del-item").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await window.AutoFlowAPI.delete(`/job-cards/${jobId}/items/${btn.dataset.itemId}`);
            showToast("Item Removed", "Job card item deleted.", "secondary");
            await loadAll();
          } catch (err) {
            showAlert(err.message || "Could not remove item.");
          }
        });
      });
    }
  }

  function renderTimeline(entries) {
    const el = document.getElementById("detailTimeline");
    if (!entries.length) {
      el.innerHTML = `<div class="text-muted small text-center py-2">No status updates or notes yet.</div>`;
      return;
    }
    el.innerHTML = `
      <div class="af-timeline">
        ${entries
          .map((entry) => {
            if (entry.type === "status_change") {
              const d = entry.data;
              return `
                <div class="af-timeline-item">
                  <span class="af-timeline-dot"></span>
                  <div class="small fw-semibold">${escapeHtml(formatLabel(d.from_status))} &rarr; ${escapeHtml(formatLabel(d.to_status))}</div>
                  ${d.remarks ? `<div class="small text-dark">${escapeHtml(d.remarks)}</div>` : ""}
                  <div class="text-muted" style="font-size:0.74rem;">${escapeHtml(d.changed_by || "System")} · ${formatDateTime(d.changed_at)}</div>
                </div>`;
            }
            const n = entry.data;
            return `
              <div class="af-timeline-item">
                <span class="af-timeline-dot note"></span>
                <div class="small fw-semibold">Service Note ${n.is_customer_visible ? '<span class="badge bg-info-subtle text-primary ms-1">Visible</span>' : ""}</div>
                <div class="small text-dark">${escapeHtml(n.note_text)}</div>
                <div class="text-muted" style="font-size:0.74rem;">${escapeHtml(n.author || "Staff")} · ${formatDateTime(n.created_at)}</div>
              </div>`;
          })
          .join("")}
      </div>`;
  }

  // Add item
  document.getElementById("itemForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("itemFormError");
    errBox.classList.add("d-none");
    try {
      await window.AutoFlowAPI.post(`/job-cards/${jobId}/items`, {
        item_type: document.getElementById("itemType").value,
        description: document.getElementById("itemDesc").value.trim(),
        quantity: Number(document.getElementById("itemQty").value),
        unit_price: Number(document.getElementById("itemPrice").value),
      });
      bootstrap.Modal.getInstance(document.getElementById("itemModal"))?.hide();
      e.target.reset();
      showToast("Item Added", "Job card total updated.", "success");
      await loadAll();
    } catch (err) {
      errBox.textContent = err.message || "Failed to add item.";
      errBox.classList.remove("d-none");
    }
  });

  // Add note
  document.getElementById("noteForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await window.AutoFlowAPI.post(`/tracking/job-cards/${jobId}/notes`, {
        note_text: document.getElementById("noteText").value.trim(),
        is_customer_visible: document.getElementById("noteVisible").checked,
      });
      e.target.reset();
      showToast("Note Added", "Timeline updated.", "success");
      await loadAll();
    } catch (err) {
      showAlert(err.message || "Could not add service note.");
    }
  });

  await loadAll();
  window.AutoFlowSocket.joinJob(jobId);
  ["job_card.status_changed", "job_card.note_added", "job_card.updated"].forEach((evt) => {
    window.AutoFlowSocket.on(
      evt,
      (payload) => {
        if (Number(payload?.job_card_id) === jobId) {
          loadAll();
        }
      },
      `detail_${jobId}_${evt}`
    );
  });
})();
