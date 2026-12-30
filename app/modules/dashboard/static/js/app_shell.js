/**
 * Shared Dashboard Application Shell (Auth bootstrap, RBAC navigation,
 * live Socket.IO notifications, toasts, and formatting helpers).
 */
window.AutoFlowUI = (() => {
  let currentUser = null;
  let branches = [];
  const notifHistory = [];
  const seenNotifKeys = new Set();

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatLabel(value) {
    if (!value) return "—";
    return String(value)
      .replaceAll("_", " ")
      .replace(/\b\w/g, (ch) => ch.toUpperCase());
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return "—";
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function formatDateTime(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return "—";
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatCurrency(value) {
    const num = Number(value ?? 0);
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 2,
    }).format(Number.isNaN(num) ? 0 : num);
  }

  function statusBadge(status) {
    const safe = escapeHtml(status || "received");
    return `<span class="af-badge af-status-${safe}">${escapeHtml(formatLabel(status))}</span>`;
  }

  function priorityBadge(priority) {
    const safe = escapeHtml(priority || "normal");
    return `<span class="af-badge af-priority-${safe}">${escapeHtml(formatLabel(priority))}</span>`;
  }

  function showAlert(message, type = "danger") {
    const el = document.getElementById("afPageAlert");
    if (!el) return;
    if (!message) {
      el.className = "d-none mb-3";
      el.innerHTML = "";
      return;
    }
    el.className = `alert alert-${type} alert-dismissible fade show mb-3`;
    el.innerHTML = `${escapeHtml(message)}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
  }

  function showToast(title, message, variant = "primary") {
    const container = document.getElementById("afToastContainer");
    if (!container) return;
    const toastEl = document.createElement("div");
    toastEl.className = "toast align-items-center border-0 shadow";
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">
          <div class="fw-semibold small text-${escapeHtml(variant)}">${escapeHtml(title)}</div>
          <div class="small text-dark">${escapeHtml(message)}</div>
        </div>
        <button type="button" class="btn-close me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>
    `;
    container.appendChild(toastEl);
    const bsToast = new bootstrap.Toast(toastEl, { delay: 4500 });
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    bsToast.show();
  }

  function pushNotification(key, title, message) {
    if (key && seenNotifKeys.has(key)) return;
    if (key) {
      seenNotifKeys.add(key);
      if (seenNotifKeys.size > 100) {
        const first = seenNotifKeys.values().next().value;
        seenNotifKeys.delete(first);
      }
    }
    notifHistory.unshift({ title, message, time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) });
    if (notifHistory.length > 20) notifHistory.pop();
    renderNotifications();
    const dot = document.getElementById("afNotifDot");
    if (dot) dot.classList.remove("d-none");
  }

  function renderNotifications() {
    const list = document.getElementById("afNotifList");
    if (!list) return;
    if (!notifHistory.length) {
      list.innerHTML = `<div class="p-3 text-center text-muted small">No recent events.</div>`;
      return;
    }
    list.innerHTML = notifHistory
      .map(
        (n) => `
        <div class="px-3 py-2 border-bottom">
          <div class="d-flex justify-content-between align-items-center">
            <span class="fw-semibold small">${escapeHtml(n.title)}</span>
            <span class="text-muted" style="font-size:0.7rem;">${escapeHtml(n.time)}</span>
          </div>
          <div class="text-muted small">${escapeHtml(n.message)}</div>
        </div>`
      )
      .join("");
  }

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function applyRoleVisibility(role) {
    document.querySelectorAll("[data-roles]").forEach((el) => {
      const allowed = el
        .getAttribute("data-roles")
        .split(",")
        .map((r) => r.trim());
      if (!allowed.includes(role)) {
        el.classList.add("d-none");
      } else {
        el.classList.remove("d-none");
      }
    });
  }

  function hasRole(...roles) {
    return currentUser && roles.includes(currentUser.role);
  }

  function getUser() {
    return currentUser;
  }

  function getBranches() {
    return branches;
  }

  function _bindSidebarAndLogout() {
    const toggle = document.getElementById("afSidebarToggle");
    const sidebar = document.getElementById("afSidebar");
    const backdrop = document.getElementById("afSidebarBackdrop");

    const closeSidebar = () => {
      sidebar?.classList.remove("open");
      backdrop?.classList.remove("show");
    };

    toggle?.addEventListener("click", () => {
      sidebar?.classList.toggle("open");
      backdrop?.classList.toggle("show");
    });
    backdrop?.addEventListener("click", closeSidebar);

    const doLogout = async () => {
      try {
        await window.AutoFlowAPI.post("/auth/logout", {});
      } catch (_err) {
        // Proceed to login even if session already expired
      }
      window.AutoFlowSocket?.disconnect();
      window.location.href = "/login";
    };

    document.getElementById("afLogoutBtn")?.addEventListener("click", doLogout);
    document.getElementById("afMenuLogoutBtn")?.addEventListener("click", doLogout);

    document.getElementById("afClearNotifs")?.addEventListener("click", () => {
      notifHistory.length = 0;
      renderNotifications();
      document.getElementById("afNotifDot")?.classList.add("d-none");
    });
  }

  function _bindLiveStatusIndicator(user) {
    const pill = document.getElementById("afLivePill");
    const text = document.getElementById("afLiveText");
    if (!window.AutoFlowSocket) return;

    window.AutoFlowSocket.onStateChange((state) => {
      if (pill) {
        pill.className = `af-live-pill ${state}`;
      }
      if (text) {
        const labels = {
          connected: "Live",
          reconnecting: "Reconnecting",
          disconnected: "Offline",
          error: "Error",
        };
        text.textContent = labels[state] || state;
      }
    });

    window.AutoFlowSocket.connect();
    if (user.role === "admin") {
      window.AutoFlowSocket.joinAllBranches();
    } else if (user.branch_id) {
      window.AutoFlowSocket.joinBranch(user.branch_id);
    }

    // Deduplicated global notifications
    window.AutoFlowSocket.on(
      "job_card.status_changed",
      (p) => {
        const key = `status:${p.job_card_id}:${p.to_status}:${p.timestamp}`;
        const msg = `${p.job_number || "Job"} moved to ${formatLabel(p.to_status)}`;
        pushNotification(key, "Status Updated", msg);
        showToast("Status Updated", msg, "primary");
      },
      "shell_status"
    );

    window.AutoFlowSocket.on(
      "job_card.note_added",
      (p) => {
        const key = `note:${p.job_card_id}:${p.note?.id || p.timestamp}`;
        const msg = `New note added on job #${p.job_card_id}`;
        pushNotification(key, "Service Note", msg);
      },
      "shell_note"
    );

    window.AutoFlowSocket.on(
      "job_card.created",
      (p) => {
        const key = `created:${p.job_card_id}:${p.timestamp}`;
        const msg = `New job card ${p.job_number || "#" + p.job_card_id} created`;
        pushNotification(key, "Job Card Created", msg);
      },
      "shell_created"
    );
  }

  let readyPromise = null;

  function init() {
    if (readyPromise) return readyPromise;
    _bindSidebarAndLogout();
    refreshIcons();

    readyPromise = (async () => {
      try {
        const meRes = await window.AutoFlowAPI.get("/auth/me");
        currentUser = meRes.data;

        const initials = (currentUser.full_name || "U")
          .split(" ")
          .map((w) => w[0])
          .slice(0, 2)
          .join("")
          .toUpperCase();

        document.getElementById("afUserAvatar").textContent = initials;
        document.getElementById("afUserName").textContent = currentUser.full_name;
        document.getElementById("afMenuUserName").textContent = currentUser.full_name;
        document.getElementById("afMenuUserRole").textContent = formatLabel(currentUser.role);
        document.getElementById("afBranchName").textContent =
          currentUser.role === "admin"
            ? "All Branches"
            : currentUser.branch_name || `Branch #${currentUser.branch_id}`;

        applyRoleVisibility(currentUser.role);

        try {
          const bRes = await window.AutoFlowAPI.get("/branches");
          branches = bRes.data || [];
        } catch (_err) {
          branches = [];
        }

        _bindLiveStatusIndicator(currentUser);
        refreshIcons();
        return currentUser;
      } catch (err) {
        if (err.status === 401) {
          window.location.href = "/login";
          return null;
        }
        showAlert(err.message || "Failed to load user session.");
        return null;
      }
    })();

    return readyPromise;
  }

  document.addEventListener("DOMContentLoaded", init);

  return {
    ready: () => readyPromise || init(),
    getUser,
    getBranches,
    hasRole,
    escapeHtml,
    formatLabel,
    formatDate,
    formatDateTime,
    formatCurrency,
    statusBadge,
    priorityBadge,
    showAlert,
    showToast,
    refreshIcons,
  };
})();
