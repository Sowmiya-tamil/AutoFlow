/** Billing & Payments dashboard controller wired to /api/v1/invoices & /payments. */
(async () => {
  const user = await window.AutoFlowUI.ready();
  if (!user) return;

  const { escapeHtml, formatLabel, formatDateTime, formatCurrency, showAlert, showToast } =
    window.AutoFlowUI;

  const createModal = new bootstrap.Modal(document.getElementById("invCreateModal"));
  const detailModal = new bootstrap.Modal(document.getElementById("invDetailModal"));
  const canRecordPayment = window.AutoFlowUI.hasRole("admin", "branch_manager", "cashier");

  if (user.role === "mechanic") {
    showAlert("Mechanics do not have permission to access Billing.", "warning");
    document.getElementById("invTableBody").innerHTML =
      `<tr><td colspan="9" class="af-empty">Access restricted.</td></tr>`;
    document.getElementById("invNewBtn").classList.add("d-none");
    return;
  }

  const branchSel = document.getElementById("invBranchFilter");
  if (user.role === "admin") {
    window.AutoFlowUI.getBranches().forEach((b) => {
      const opt = document.createElement("option");
      opt.value = b.id;
      opt.textContent = b.name;
      branchSel.appendChild(opt);
    });
  } else {
    document.getElementById("invBranchWrap").classList.add("d-none");
  }

  function invoiceStatusBadge(status) {
    const map = {
      paid: "delivered",
      partially_paid: "in_progress",
      issued: "ready_for_delivery",
      draft: "received",
      void: "cancelled",
    };
    const cls = map[status] || "received";
    return `<span class="af-badge af-status-${cls}">${escapeHtml(formatLabel(status))}</span>`;
  }

  async function loadInvoices() {
    const params = new URLSearchParams({ per_page: "50" });
    const q = document.getElementById("invSearch").value.trim();
    const status = document.getElementById("invStatusFilter").value;
    const branchId = branchSel.value;
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (branchId) params.set("branch_id", branchId);

    try {
      const res = await window.AutoFlowAPI.get(`/invoices?${params.toString()}`);
      const rows = res.data || [];
      const tbody = document.getElementById("invTableBody");
      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="9" class="af-empty">No invoices found.</td></tr>`;
        return;
      }
      tbody.innerHTML = rows
        .map(
          (inv) => `
          <tr>
            <td class="fw-semibold">${escapeHtml(inv.invoice_number)}</td>
            <td class="small"><a href="/job-cards/${inv.job_card_id}" class="text-decoration-none">${escapeHtml(inv.job_number || "#" + inv.job_card_id)}</a></td>
            <td class="small">${escapeHtml(inv.customer?.full_name || "—")}</td>
            <td class="small text-muted">${escapeHtml(inv.branch_name || "—")}</td>
            <td class="text-end small fw-medium">${formatCurrency(inv.total_amount)}</td>
            <td class="text-end small text-success">${formatCurrency(inv.amount_paid)}</td>
            <td class="text-end small fw-semibold">${formatCurrency(inv.outstanding_balance)}</td>
            <td>${invoiceStatusBadge(inv.status)}</td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-primary py-0 px-2 js-view-inv" data-id="${inv.id}">View</button>
            </td>
          </tr>`
        )
        .join("");

      document.querySelectorAll(".js-view-inv").forEach((btn) =>
        btn.addEventListener("click", () => openInvoiceDetail(btn.dataset.id))
      );
    } catch (err) {
      showAlert(err.message || "Failed to load invoices.");
    }
  }

  async function openInvoiceDetail(invoiceId) {
    document.getElementById("invDetailError").classList.add("d-none");
    try {
      const inv = (await window.AutoFlowAPI.get(`/invoices/${invoiceId}`)).data;
      document.getElementById("invDetailTitle").textContent = `${inv.invoice_number} — ${formatLabel(inv.status)}`;
      document.getElementById("invDetailSummary").innerHTML = `
        <div class="d-flex justify-content-between flex-wrap gap-2 small">
          <div><strong>Customer:</strong> ${escapeHtml(inv.customer?.full_name || "—")} (${escapeHtml(inv.customer?.phone || "")})</div>
          <div><strong>Vehicle:</strong> ${escapeHtml(inv.vehicle?.registration_no || "—")}</div>
          <div><strong>Job:</strong> ${escapeHtml(inv.job_number || "—")}</div>
        </div>`;

      const items = inv.items || [];
      document.getElementById("invDetailItems").innerHTML = items.length
        ? items
            .map(
              (i) => `
              <tr>
                <td class="text-capitalize small">${escapeHtml(i.item_type)}</td>
                <td class="small">${escapeHtml(i.description)}</td>
                <td class="text-end small">${escapeHtml(i.quantity)}</td>
                <td class="text-end small">${formatCurrency(i.unit_price)}</td>
                <td class="text-end small fw-medium">${formatCurrency(i.line_total)}</td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="5" class="text-center text-muted py-2">No line items.</td></tr>`;

      document.getElementById("invTotalsBox").innerHTML = `
        <div class="d-flex justify-content-between"><span>Subtotal</span><span>${formatCurrency(inv.subtotal)}</span></div>
        <div class="d-flex justify-content-between"><span>Discount</span><span>-${formatCurrency(inv.discount_amount)}</span></div>
        <div class="d-flex justify-content-between"><span>Tax (${escapeHtml(inv.tax_rate)}%)</span><span>${formatCurrency(inv.tax_amount)}</span></div>
        <hr class="my-2" />
        <div class="d-flex justify-content-between fw-bold"><span>Grand Total</span><span>${formatCurrency(inv.total_amount)}</span></div>
        <div class="d-flex justify-content-between text-success"><span>Amount Paid</span><span>${formatCurrency(inv.amount_paid)}</span></div>
        <div class="d-flex justify-content-between text-danger fw-semibold"><span>Outstanding</span><span>${formatCurrency(inv.outstanding_balance)}</span></div>`;

      const payWrap = document.getElementById("payFormWrap");
      if (canRecordPayment && Number(inv.outstanding_balance) > 0 && inv.status !== "void") {
        payWrap.classList.remove("d-none");
        document.getElementById("payInvoiceId").value = inv.id;
        document.getElementById("payAmount").value = inv.outstanding_balance;
      } else {
        payWrap.classList.add("d-none");
      }

      const payments = inv.payments || [];
      document.getElementById("invPaymentsList").innerHTML = payments.length
        ? payments
            .map(
              (p) => `
              <div class="d-flex justify-content-between border-bottom py-2">
                <div>
                  <div class="fw-medium text-dark">${escapeHtml(p.reference_no)} · ${escapeHtml(formatLabel(p.payment_method))}</div>
                  <div class="text-muted" style="font-size:0.74rem;">${escapeHtml(p.recorded_by || "Staff")} · ${formatDateTime(p.paid_at)}</div>
                </div>
                <div class="fw-semibold text-success">${formatCurrency(p.amount)}</div>
              </div>`
            )
            .join("")
        : `<div class="text-muted small">No payments recorded yet.</div>`;

      detailModal.show();
    } catch (err) {
      showAlert(err.message || "Failed to load invoice details.");
    }
  }

  document.getElementById("invNewBtn")?.addEventListener("click", async () => {
    document.getElementById("invCreateError").classList.add("d-none");
    try {
      const jobs = (await window.AutoFlowAPI.get("/job-cards?per_page=100")).data || [];
      const sel = document.getElementById("invJobCardId");
      sel.innerHTML = jobs.length
        ? jobs
            .map(
              (jc) =>
                `<option value="${jc.id}">${escapeHtml(jc.job_number)} — ${escapeHtml(jc.customer?.full_name || "")} (${formatCurrency(jc.items_subtotal)})</option>`
            )
            .join("")
        : `<option value="">No job cards available</option>`;
      createModal.show();
    } catch (err) {
      showAlert(err.message || "Could not load job cards.");
    }
  });

  document.getElementById("invCreateForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("invCreateError");
    errBox.classList.add("d-none");
    const taxRaw = document.getElementById("invTaxRate").value;
    const payload = {
      job_card_id: Number(document.getElementById("invJobCardId").value),
      discount_amount: document.getElementById("invDiscount").value || "0.00",
    };
    if (taxRaw !== "") payload.tax_rate = taxRaw;

    try {
      const res = await window.AutoFlowAPI.post("/invoices", payload);
      createModal.hide();
      showToast("Invoice Generated", `${res.data.invoice_number} created.`, "success");
      await loadInvoices();
    } catch (err) {
      errBox.textContent = err.message || "Could not generate invoice.";
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("payForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("invDetailError");
    errBox.classList.add("d-none");
    const invoiceId = document.getElementById("payInvoiceId").value;
    const payload = {
      amount: document.getElementById("payAmount").value,
      payment_method: document.getElementById("payMethod").value,
      reference_no: document.getElementById("payRef").value.trim() || undefined,
    };
    try {
      await window.AutoFlowAPI.post(`/invoices/${invoiceId}/payments`, payload);
      showToast("Payment Recorded", "Invoice balance updated.", "success");
      document.getElementById("payRef").value = "";
      await Promise.all([loadInvoices(), openInvoiceDetail(invoiceId)]);
    } catch (err) {
      errBox.textContent = err.message || "Could not record payment.";
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("invFilterBtn").addEventListener("click", loadInvoices);
  document.getElementById("invSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadInvoices();
  });

  await loadInvoices();

  ["invoice.generated", "payment.recorded"].forEach((evt) => {
    window.AutoFlowSocket.on(evt, () => loadInvoices(), `billing_${evt}`);
  });
})();
