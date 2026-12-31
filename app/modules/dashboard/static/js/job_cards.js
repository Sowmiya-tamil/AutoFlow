/** Job Cards list & creation controller using Operations APIs. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatDate, formatCurrency, statusBadge, priorityBadge, showAlert, showToast, refreshIcons } =
    window.AutoFlowUI;

  const canDelete = window.AutoFlowUI.hasRole("admin", "branch_manager");
  const deleteModalEl = document.getElementById("jcDeleteModal");
  const deleteModal = new bootstrap.Modal(deleteModalEl);
  const deleteConfirmBtn = document.getElementById("jcDeleteConfirmBtn");
  const deleteCancelBtn = document.getElementById("jcDeleteCancelBtn");
  const deleteNameEl = document.getElementById("jcDeleteName");

  let pendingDelete = null;
  let isDeleting = false;

  function openDeleteConfirm(id, label) {
    if (isDeleting) return;
    pendingDelete = { id, label };
    deleteNameEl.textContent = label;
    deleteConfirmBtn.disabled = false;
    deleteCancelBtn.disabled = false;
    deleteConfirmBtn.querySelector("span").textContent = "Confirm Delete";
    deleteModal.show();
  }

  deleteModalEl.addEventListener("hidden.bs.modal", () => {
    if (!isDeleting) pendingDelete = null;
  });

  deleteConfirmBtn.addEventListener("click", async () => {
    if (!pendingDelete || isDeleting) return;
    isDeleting = true;
    deleteConfirmBtn.disabled = true;
    deleteCancelBtn.disabled = true;
    deleteConfirmBtn.querySelector("span").textContent = "Deleting...";
    const target = pendingDelete;
    try {
      const res = await window.AutoFlowAPI.delete(`/job-cards/${target.id}`);
      const msg = res.message || `Job card '${target.label}' deleted successfully.`;
      deleteModal.hide();
      pendingDelete = null;
      showAlert(msg, "success");
      showToast("Job Card Deleted", msg, "success");
      await loadJobCards();
    } catch (err) {
      deleteModal.hide();
      pendingDelete = null;
      showAlert(err.message || "Could not delete job card.", "danger");
    } finally {
      isDeleting = false;
      deleteConfirmBtn.disabled = false;
      deleteCancelBtn.disabled = false;
      deleteConfirmBtn.querySelector("span").textContent = "Confirm Delete";
    }
  });

  let allCustomers = [];
  let allVehicles = [];

  async function loadJobCards() {
    const params = new URLSearchParams({ per_page: "50", sort: "newest" });
    const q = document.getElementById("jcSearch").value.trim();
    const status = document.getElementById("jcStatusFilter").value;
    const priority = document.getElementById("jcPriorityFilter").value;
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (priority) params.set("priority", priority);

    try {
      const res = await window.AutoFlowAPI.get(`/job-cards?${params.toString()}`);
      const rows = res.data || [];
      const tbody = document.getElementById("jcTableBody");
      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="9" class="af-empty">No job cards match your filters.</td></tr>`;
        return;
      }
      tbody.innerHTML = rows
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
              <div class="text-muted" style="font-size:0.74rem;">${escapeHtml(`${jc.vehicle?.make || ""} ${jc.vehicle?.model || ""}`.trim())}</div>
            </td>
            <td class="small">${escapeHtml(jc.assigned_mechanic?.full_name || "Unassigned")}</td>
            <td>${statusBadge(jc.status)}</td>
            <td>${priorityBadge(jc.priority)}</td>
            <td class="small text-muted">${formatDate(jc.estimated_completion)}</td>
            <td class="text-end fw-medium small">${formatCurrency(jc.items_subtotal)}</td>
            <td class="text-end text-nowrap">
              <a class="btn btn-sm btn-outline-secondary py-0 px-2" href="/job-cards/${jc.id}">View</a>
              ${canDelete ? `<button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1 d-inline-flex align-items-center gap-1 js-del-jc" data-id="${jc.id}" data-label="${escapeHtml(`${jc.job_number}${jc.customer?.full_name ? ` — ${jc.customer.full_name}` : ""}`)}"><i data-lucide="trash-2" style="width:13px;height:13px;"></i><span>Delete</span></button>` : ""}
            </td>
          </tr>`
        )
        .join("");

      refreshIcons();

      document.querySelectorAll(".js-del-jc").forEach((btn) =>
        btn.addEventListener("click", () => openDeleteConfirm(btn.dataset.id, btn.dataset.label))
      );
    } catch (err) {
      showAlert(err.message || "Failed to load job cards.");
    }
  }

  async function hydrateCreateModal() {
    if (!window.AutoFlowUI.hasRole("admin", "branch_manager", "service_advisor")) return;

    const branchSel = document.getElementById("jcBranchId");
    const branchWrap = document.getElementById("jcBranchFieldWrap");
    const branches = window.AutoFlowUI.getBranches();
    branchSel.innerHTML = branches
      .map((b) => `<option value="${b.id}">${escapeHtml(b.name)}</option>`)
      .join("");
    if (user.role !== "admin") branchWrap.classList.add("d-none");

    try {
      const [cRes, vRes] = await Promise.all([
        window.AutoFlowAPI.get("/customers?per_page=100"),
        window.AutoFlowAPI.get("/vehicles?per_page=100"),
      ]);
      allCustomers = cRes.data || [];
      allVehicles = vRes.data || [];

      const custSel = document.getElementById("jcCustomerId");
      custSel.innerHTML =
        `<option value="">Select customer...</option>` +
        allCustomers
          .map((c) => `<option value="${c.id}">${escapeHtml(c.full_name)} (${escapeHtml(c.phone)})</option>`)
          .join("");

      const filterVehicles = () => {
        const cid = custSel.value;
        const vehSel = document.getElementById("jcVehicleId");
        const matched = cid ? allVehicles.filter((v) => String(v.customer_id) === String(cid)) : [];
        vehSel.innerHTML = matched.length
          ? matched
              .map(
                (v) =>
                  `<option value="${v.id}">${escapeHtml(v.registration_no)} — ${escapeHtml(v.make)} ${escapeHtml(v.model)}</option>`
              )
              .join("")
          : `<option value="">${cid ? "No vehicles for this customer" : "Select customer first"}</option>`;
      };
      custSel.addEventListener("change", filterVehicles);
      filterVehicles();
    } catch (_err) {
      // Handled gracefully when modal opens
    }

    // Load active mechanics scoped to the user's authorized branch
    try {
      const mRes = await window.AutoFlowAPI.get("/tracking/mechanics");
      const mechSel = document.getElementById("jcMechanicId");
      mechSel.innerHTML = `<option value="">Unassigned</option>`;
      (mRes.data || []).forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m.id;
        opt.textContent = m.full_name;
        mechSel.appendChild(opt);
      });
    } catch (_err) {
      // Optional mechanic list
    }
  }

  document.getElementById("jcFilterBtn").addEventListener("click", loadJobCards);
  document.getElementById("jcSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadJobCards();
  });

  document.getElementById("jcCreateForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("jcFormError");
    errBox.classList.add("d-none");

    const etaRaw = document.getElementById("jcEta").value;
    const payload = {
      customer_id: Number(document.getElementById("jcCustomerId").value),
      vehicle_id: Number(document.getElementById("jcVehicleId").value),
      priority: document.getElementById("jcPriority").value,
      bay_number: document.getElementById("jcBayNumber").value.trim() || null,
      complaint_summary: document.getElementById("jcComplaint").value.trim(),
      estimated_completion: etaRaw ? new Date(etaRaw).toISOString() : null,
    };
    const mechId = document.getElementById("jcMechanicId").value;
    if (mechId) payload.assigned_mechanic_id = Number(mechId);
    if (user.role === "admin" && document.getElementById("jcBranchId").value) {
      payload.branch_id = Number(document.getElementById("jcBranchId").value);
    }

    try {
      const res = await window.AutoFlowAPI.post("/job-cards", payload);
      bootstrap.Modal.getInstance(document.getElementById("jcCreateModal"))?.hide();
      e.target.reset();
      showToast("Job Card Created", `${res.data.job_number} is now Received.`, "success");
      await loadJobCards();
    } catch (err) {
      errBox.textContent = err.message || "Failed to create job card.";
      errBox.classList.remove("d-none");
    }
  });

  await Promise.all([loadJobCards(), hydrateCreateModal()]);
})();
