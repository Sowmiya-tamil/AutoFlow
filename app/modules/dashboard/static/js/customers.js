/** Customer management controller connected to /api/v1/customers. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatDate, showAlert, showToast, refreshIcons } = window.AutoFlowUI;
  const custModal = new bootstrap.Modal(document.getElementById("custModal"));
  const detailModal = new bootstrap.Modal(document.getElementById("custDetailModal"));
  const deleteModalEl = document.getElementById("custDeleteModal");
  const deleteModal = new bootstrap.Modal(deleteModalEl);
  const deleteConfirmBtn = document.getElementById("custDeleteConfirmBtn");
  const deleteCancelBtn = document.getElementById("custDeleteCancelBtn");
  const deleteNameEl = document.getElementById("custDeleteName");
  const canWrite = window.AutoFlowUI.hasRole("admin", "branch_manager", "service_advisor");
  const canDelete = window.AutoFlowUI.hasRole("admin", "branch_manager");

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
      const res = await window.AutoFlowAPI.delete(`/customers/${target.id}`);
      const msg = res.message || `Customer '${target.label}' deleted successfully.`;
      deleteModal.hide();
      pendingDelete = null;
      showAlert(msg, "success");
      showToast("Customer Deleted", msg, "success");
      await loadCustomers();
    } catch (err) {
      deleteModal.hide();
      pendingDelete = null;
      showAlert(err.message || "Could not delete customer.", "danger");
    } finally {
      isDeleting = false;
      deleteConfirmBtn.disabled = false;
      deleteCancelBtn.disabled = false;
      deleteConfirmBtn.querySelector("span").textContent = "Confirm Delete";
    }
  });

  // Branch selector for admin
  const branchSel = document.getElementById("custBranchId");
  const branches = window.AutoFlowUI.getBranches();
  branchSel.innerHTML = branches.map((b) => `<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
  if (user.role !== "admin") document.getElementById("custBranchWrap").classList.add("d-none");

  async function loadCustomers() {
    const q = document.getElementById("custSearch").value.trim();
    const qs = q ? `?q=${encodeURIComponent(q)}&per_page=50` : "?per_page=50";
    try {
      const res = await window.AutoFlowAPI.get(`/customers${qs}`);
      const rows = res.data || [];
      const tbody = document.getElementById("custTableBody");
      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="af-empty">No customers found.</td></tr>`;
        return;
      }
      tbody.innerHTML = rows
        .map(
          (c) => `
          <tr>
            <td class="fw-semibold">${escapeHtml(c.full_name)}</td>
            <td class="small">${escapeHtml(c.phone)}</td>
            <td class="small text-muted">${escapeHtml(c.email || "—")}</td>
            <td class="small text-muted">${escapeHtml(c.address || "—")}</td>
            <td class="small text-muted">${formatDate(c.created_at)}</td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-secondary py-0 px-2 js-view" data-id="${c.id}">View</button>
              ${canWrite ? `<button class="btn btn-sm btn-outline-primary py-0 px-2 ms-1 js-edit" data-id="${c.id}">Edit</button>` : ""}
              ${canDelete ? `<button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1 d-inline-flex align-items-center gap-1 js-del" data-id="${c.id}" data-label="${escapeHtml(`${c.full_name} (${c.phone})`)}"><i data-lucide="trash-2" style="width:13px;height:13px;"></i><span>Delete</span></button>` : ""}
            </td>
          </tr>`
        )
        .join("");

      refreshIcons();

      document.querySelectorAll(".js-view").forEach((btn) =>
        btn.addEventListener("click", () => viewCustomer(btn.dataset.id))
      );
      document.querySelectorAll(".js-edit").forEach((btn) =>
        btn.addEventListener("click", () => openEdit(btn.dataset.id))
      );
      document.querySelectorAll(".js-del").forEach((btn) =>
        btn.addEventListener("click", () => openDeleteConfirm(btn.dataset.id, btn.dataset.label))
      );
    } catch (err) {
      showAlert(err.message || "Failed to load customers.");
    }
  }

  async function viewCustomer(id) {
    try {
      const res = await window.AutoFlowAPI.get(`/customers/${id}`);
      const c = res.data;
      const vehicles = c.vehicles || [];
      document.getElementById("custDetailTitle").textContent = c.full_name;
      document.getElementById("custDetailBody").innerHTML = `
        <div class="mb-2"><strong>Phone:</strong> ${escapeHtml(c.phone)}</div>
        <div class="mb-2"><strong>Email:</strong> ${escapeHtml(c.email || "—")}</div>
        <div class="mb-3"><strong>Address:</strong> ${escapeHtml(c.address || "—")}</div>
        <div class="fw-semibold text-uppercase text-muted mb-2" style="font-size:0.72rem;">Linked Vehicles (${vehicles.length})</div>
        ${
          vehicles.length
            ? vehicles
                .map(
                  (v) =>
                    `<div class="p-2 bg-light border rounded mb-2"><strong>${escapeHtml(v.registration_no)}</strong> — ${escapeHtml(v.make)} ${escapeHtml(v.model)} (${escapeHtml(v.fuel_type)})</div>`
                )
                .join("")
            : `<div class="text-muted">No vehicles registered under this customer.</div>`
        }`;
      detailModal.show();
    } catch (err) {
      showAlert(err.message || "Failed to load customer details.");
    }
  }

  async function openEdit(id) {
    try {
      const res = await window.AutoFlowAPI.get(`/customers/${id}`);
      const c = res.data;
      document.getElementById("custModalTitle").textContent = "Edit Customer";
      document.getElementById("custFormError").classList.add("d-none");
      document.getElementById("custId").value = c.id;
      document.getElementById("custName").value = c.full_name;
      document.getElementById("custPhone").value = c.phone;
      document.getElementById("custEmail").value = c.email || "";
      document.getElementById("custAddress").value = c.address || "";
      if (user.role === "admin") branchSel.value = c.branch_id;
      custModal.show();
    } catch (err) {
      showAlert(err.message || "Failed to load customer.");
    }
  }

  document.getElementById("custNewBtn")?.addEventListener("click", () => {
    document.getElementById("custModalTitle").textContent = "Register Customer";
    document.getElementById("custFormError").classList.add("d-none");
    document.getElementById("custForm").reset();
    document.getElementById("custId").value = "";
    custModal.show();
  });

  document.getElementById("custForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("custFormError");
    errBox.classList.add("d-none");
    const id = document.getElementById("custId").value;
    const payload = {
      full_name: document.getElementById("custName").value.trim(),
      phone: document.getElementById("custPhone").value.trim(),
      email: document.getElementById("custEmail").value.trim() || null,
      address: document.getElementById("custAddress").value.trim(),
    };
    if (user.role === "admin" && branchSel.value) payload.branch_id = Number(branchSel.value);

    try {
      if (id) {
        await window.AutoFlowAPI.put(`/customers/${id}`, payload);
        showToast("Customer Updated", "Changes saved.", "success");
      } else {
        await window.AutoFlowAPI.post("/customers", payload);
        showToast("Customer Registered", "New customer added.", "success");
      }
      custModal.hide();
      loadCustomers();
    } catch (err) {
      errBox.textContent = err.message || "Failed to save customer.";
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("custSearchBtn").addEventListener("click", loadCustomers);
  document.getElementById("custSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadCustomers();
  });

  await loadCustomers();
})();
