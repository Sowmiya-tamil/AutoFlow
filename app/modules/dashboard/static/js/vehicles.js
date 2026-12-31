/** Vehicle management controller connected to /api/v1/vehicles. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatLabel, showAlert, showToast, refreshIcons } = window.AutoFlowUI;
  const vehModal = new bootstrap.Modal(document.getElementById("vehModal"));
  const detailModal = new bootstrap.Modal(document.getElementById("vehDetailModal"));
  const deleteModalEl = document.getElementById("vehDeleteModal");
  const deleteModal = new bootstrap.Modal(deleteModalEl);
  const deleteConfirmBtn = document.getElementById("vehDeleteConfirmBtn");
  const deleteCancelBtn = document.getElementById("vehDeleteCancelBtn");
  const deleteNameEl = document.getElementById("vehDeleteName");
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
      const res = await window.AutoFlowAPI.delete(`/vehicles/${target.id}`);
      const msg = res.message || `Vehicle '${target.label}' deleted successfully.`;
      deleteModal.hide();
      pendingDelete = null;
      showAlert(msg, "success");
      showToast("Vehicle Deleted", msg, "success");
      await loadVehicles();
    } catch (err) {
      deleteModal.hide();
      pendingDelete = null;
      showAlert(err.message || "Could not delete vehicle.", "danger");
    } finally {
      isDeleting = false;
      deleteConfirmBtn.disabled = false;
      deleteCancelBtn.disabled = false;
      deleteConfirmBtn.querySelector("span").textContent = "Confirm Delete";
    }
  });

  async function loadCustomerOptions() {
    if (!canWrite) return;
    try {
      const res = await window.AutoFlowAPI.get("/customers?per_page=100");
      document.getElementById("vehCustomerId").innerHTML = (res.data || [])
        .map((c) => `<option value="${c.id}">${escapeHtml(c.full_name)} (${escapeHtml(c.phone)})</option>`)
        .join("");
    } catch (_err) {
      // Handled when submitting
    }
  }

  async function loadVehicles() {
    const q = document.getElementById("vehSearch").value.trim();
    const qs = q ? `?q=${encodeURIComponent(q)}&per_page=50` : "?per_page=50";
    try {
      const res = await window.AutoFlowAPI.get(`/vehicles${qs}`);
      const rows = res.data || [];
      const tbody = document.getElementById("vehTableBody");
      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="af-empty">No vehicles found.</td></tr>`;
        return;
      }
      tbody.innerHTML = rows
        .map(
          (v) => `
          <tr>
            <td class="fw-semibold">${escapeHtml(v.registration_no)}</td>
            <td>${escapeHtml(v.make)} ${escapeHtml(v.model)}</td>
            <td class="small">${escapeHtml(formatLabel(v.fuel_type))}</td>
            <td class="small text-muted">${escapeHtml(v.year || "—")}</td>
            <td class="small">${escapeHtml(v.customer?.full_name || "—")}</td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-secondary py-0 px-2 js-view" data-id="${v.id}">View</button>
              ${canWrite ? `<button class="btn btn-sm btn-outline-primary py-0 px-2 ms-1 js-edit" data-id="${v.id}">Edit</button>` : ""}
              ${canDelete ? `<button class="btn btn-sm btn-outline-danger py-0 px-2 ms-1 d-inline-flex align-items-center gap-1 js-del" data-id="${v.id}" data-label="${escapeHtml(`${v.registration_no} — ${v.make} ${v.model}`)}"><i data-lucide="trash-2" style="width:13px;height:13px;"></i><span>Delete</span></button>` : ""}
            </td>
          </tr>`
        )
        .join("");

      refreshIcons();

      document.querySelectorAll(".js-view").forEach((btn) =>
        btn.addEventListener("click", async () => {
          try {
            const detail = (await window.AutoFlowAPI.get(`/vehicles/${btn.dataset.id}`)).data;
            document.getElementById("vehDetailTitle").textContent = detail.registration_no;
            document.getElementById("vehDetailBody").innerHTML = `
              <div class="mb-2"><strong>Vehicle:</strong> ${escapeHtml(detail.make)} ${escapeHtml(detail.model)}</div>
              <div class="mb-2"><strong>Fuel Type:</strong> ${escapeHtml(formatLabel(detail.fuel_type))}</div>
              <div class="mb-2"><strong>Year:</strong> ${escapeHtml(detail.year || "—")}</div>
              <div class="mb-2"><strong>Odometer:</strong> ${escapeHtml(detail.odometer_km)} km</div>
              <div class="mb-0"><strong>Owner:</strong> ${escapeHtml(detail.customer?.full_name || "—")} (${escapeHtml(detail.customer?.phone || "")})</div>`;
            detailModal.show();
          } catch (err) {
            showAlert(err.message || "Failed to load vehicle details.");
          }
        })
      );

      document.querySelectorAll(".js-edit").forEach((btn) =>
        btn.addEventListener("click", async () => {
          try {
            const v = (await window.AutoFlowAPI.get(`/vehicles/${btn.dataset.id}`)).data;
            document.getElementById("vehModalTitle").textContent = "Edit Vehicle";
            document.getElementById("vehFormError").classList.add("d-none");
            document.getElementById("vehId").value = v.id;
            document.getElementById("vehCustomerId").value = v.customer_id;
            document.getElementById("vehRegNo").value = v.registration_no;
            document.getElementById("vehMake").value = v.make;
            document.getElementById("vehModel").value = v.model;
            document.getElementById("vehFuel").value = v.fuel_type;
            document.getElementById("vehYear").value = v.year || "";
            document.getElementById("vehOdometer").value = v.odometer_km || 0;
            vehModal.show();
          } catch (err) {
            showAlert(err.message || "Failed to load vehicle.");
          }
        })
      );

      document.querySelectorAll(".js-del").forEach((btn) =>
        btn.addEventListener("click", () => openDeleteConfirm(btn.dataset.id, btn.dataset.label))
      );
    } catch (err) {
      showAlert(err.message || "Failed to load vehicles.");
    }
  }

  document.getElementById("vehNewBtn")?.addEventListener("click", async () => {
    await loadCustomerOptions();
    document.getElementById("vehModalTitle").textContent = "Register Vehicle";
    document.getElementById("vehFormError").classList.add("d-none");
    document.getElementById("vehForm").reset();
    document.getElementById("vehId").value = "";
    vehModal.show();
  });

  document.getElementById("vehForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("vehFormError");
    errBox.classList.add("d-none");
    const id = document.getElementById("vehId").value;
    const yearVal = document.getElementById("vehYear").value;
    const payload = {
      customer_id: Number(document.getElementById("vehCustomerId").value),
      registration_no: document.getElementById("vehRegNo").value.trim(),
      make: document.getElementById("vehMake").value.trim(),
      model: document.getElementById("vehModel").value.trim(),
      fuel_type: document.getElementById("vehFuel").value,
      year: yearVal ? Number(yearVal) : null,
      odometer_km: Number(document.getElementById("vehOdometer").value || 0),
    };
    try {
      if (id) {
        await window.AutoFlowAPI.put(`/vehicles/${id}`, payload);
        showToast("Vehicle Updated", "Changes saved.", "success");
      } else {
        await window.AutoFlowAPI.post("/vehicles", payload);
        showToast("Vehicle Registered", "New vehicle added.", "success");
      }
      vehModal.hide();
      loadVehicles();
    } catch (err) {
      errBox.textContent = err.message || "Failed to save vehicle.";
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("vehSearchBtn").addEventListener("click", loadVehicles);
  document.getElementById("vehSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadVehicles();
  });

  await Promise.all([loadCustomerOptions(), loadVehicles()]);
})();
