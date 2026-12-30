/** User Management controller connected to /api/v1/users, /roles, /branches. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatLabel, showAlert, showToast } = window.AutoFlowUI;

  if (!window.AutoFlowUI.hasRole("admin", "branch_manager")) {
    showAlert("You do not have permission to access User Management.", "warning");
    document.getElementById("usersTableBody").innerHTML =
      `<tr><td colspan="6" class="af-empty">Restricted to Admins and Branch Managers.</td></tr>`;
    document.getElementById("userNewBtn").classList.add("d-none");
    return;
  }

  const modal = new bootstrap.Modal(document.getElementById("userModal"));
  let usersCache = [];

  async function hydrateOptions() {
    const roleSel = document.getElementById("userRole");
    const branchSel = document.getElementById("userBranch");
    try {
      const roles = (await window.AutoFlowAPI.get("/roles")).data || [];
      roleSel.innerHTML = roles
        .filter((r) => user.role === "admin" || r.name !== "admin")
        .map((r) => `<option value="${escapeHtml(r.name)}">${escapeHtml(formatLabel(r.name))}</option>`)
        .join("");
    } catch (_err) {
      // Ignore
    }
    const branches = window.AutoFlowUI.getBranches();
    branchSel.innerHTML =
      (user.role === "admin" ? `<option value="">Global (Admin)</option>` : "") +
      branches.map((b) => `<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
  }

  async function loadUsers() {
    try {
      const res = await window.AutoFlowAPI.get("/users?per_page=50");
      usersCache = res.data || [];
      const tbody = document.getElementById("usersTableBody");
      if (!usersCache.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="af-empty">No users found.</td></tr>`;
        return;
      }
      tbody.innerHTML = usersCache
        .map(
          (u) => `
          <tr>
            <td class="fw-semibold">${escapeHtml(u.full_name)}</td>
            <td class="small text-muted">${escapeHtml(u.email)}</td>
            <td><span class="badge bg-light text-dark border">${escapeHtml(formatLabel(u.role))}</span></td>
            <td class="small">${escapeHtml(u.branch_name || "All Branches")}</td>
            <td>
              ${
                u.is_active
                  ? `<span class="af-badge af-status-delivered">Active</span>`
                  : `<span class="af-badge af-status-cancelled">Inactive</span>`
              }
            </td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-primary py-0 px-2 js-edit-user" data-id="${u.id}">Edit</button>
            </td>
          </tr>`
        )
        .join("");

      document.querySelectorAll(".js-edit-user").forEach((btn) =>
        btn.addEventListener("click", () => {
          const target = usersCache.find((u) => String(u.id) === String(btn.dataset.id));
          if (!target) return;
          document.getElementById("userModalTitle").textContent = "Edit User";
          document.getElementById("userFormError").classList.add("d-none");
          document.getElementById("editUserId").value = target.id;
          document.getElementById("userFullName").value = target.full_name;
          document.getElementById("userEmail").value = target.email;
          document.getElementById("userEmailWrap").classList.add("d-none");
          document.getElementById("userPasswordWrap").classList.add("d-none");
          document.getElementById("userPassword").required = false;
          document.getElementById("userRole").value = target.role;
          document.getElementById("userBranch").value = target.branch_id || "";
          document.getElementById("userActive").checked = Boolean(target.is_active);
          modal.show();
        })
      );
    } catch (err) {
      showAlert(err.message || "Failed to load users.");
    }
  }

  document.getElementById("userNewBtn").addEventListener("click", () => {
    document.getElementById("userModalTitle").textContent = "Create User";
    document.getElementById("userFormError").classList.add("d-none");
    document.getElementById("userForm").reset();
    document.getElementById("editUserId").value = "";
    document.getElementById("userEmailWrap").classList.remove("d-none");
    document.getElementById("userPasswordWrap").classList.remove("d-none");
    document.getElementById("userPassword").required = true;
    document.getElementById("userActive").checked = true;
    modal.show();
  });

  document.getElementById("userForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("userFormError");
    errBox.classList.add("d-none");
    const editId = document.getElementById("editUserId").value;
    const branchVal = document.getElementById("userBranch").value;

    try {
      if (editId) {
        await window.AutoFlowAPI.put(`/users/${editId}`, {
          full_name: document.getElementById("userFullName").value.trim(),
          role: document.getElementById("userRole").value,
          branch_id: branchVal ? Number(branchVal) : null,
          is_active: document.getElementById("userActive").checked,
        });
        showToast("User Updated", "Account updated.", "success");
      } else {
        await window.AutoFlowAPI.post("/users", {
          full_name: document.getElementById("userFullName").value.trim(),
          email: document.getElementById("userEmail").value.trim(),
          password: document.getElementById("userPassword").value,
          role: document.getElementById("userRole").value,
          branch_id: branchVal ? Number(branchVal) : null,
          is_active: document.getElementById("userActive").checked,
        });
        showToast("User Created", "Staff account created.", "success");
      }
      modal.hide();
      loadUsers();
    } catch (err) {
      errBox.textContent = err.message || "Failed to save user.";
      errBox.classList.remove("d-none");
    }
  });

  await hydrateOptions();
  await loadUsers();
})();
