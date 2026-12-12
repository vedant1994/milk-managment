(function (global) {
  const root = document.getElementById('appRoot');
  if (!root) return;

  const SESSION_LABELS = {
    morning: 'Morning',
    evening: 'Evening',
    full_day: 'Full Day',
  };

  const state = {
    username: root.dataset.username || '',
    displayName: root.dataset.displayName || '',
    selectedMonth: root.dataset.selectedMonth || new Date().toISOString().slice(0, 7),
    today: root.dataset.today || new Date().toISOString().slice(0, 10),
    currency: root.dataset.currency || '₹',
    defaultRate: parseFloat(root.dataset.defaultRate || '60') || 60,
    defaultQty: parseFloat(root.dataset.defaultQty || '1') || 1,
    defaultType: root.dataset.defaultType || 'Cow',
    vendorName: root.dataset.vendorName || '',
    vendorPhone: root.dataset.vendorPhone || '',
    monthlyBudget: root.dataset.monthlyBudget ? parseFloat(root.dataset.monthlyBudget) : null,
    searchQuery: '',
    entries: [],
  };

  const entryModalEl = document.getElementById('entryModal');
  const entryModal = entryModalEl ? new global.bootstrap.Modal(entryModalEl) : null;
  const shareModalEl = document.getElementById('shareHisabModal');
  const shareModal = shareModalEl ? new global.bootstrap.Modal(shareModalEl) : null;

  const els = {
    monthFilter: document.getElementById('monthFilterInput'),
    allTimeBtn: document.getElementById('allTimeBtn'),
    searchFilter: document.getElementById('searchFilterInput'),
    tbody: document.getElementById('entriesTableBody'),
    kpiTotalLiters: document.getElementById('kpiTotalLiters'),
    kpiDaysCount: document.getElementById('kpiDaysCount'),
    kpiTotalAmount: document.getElementById('kpiTotalAmount'),
    kpiBudgetText: document.getElementById('kpiBudgetText'),
    budgetProgressWrap: document.getElementById('budgetProgressWrap'),
    budgetProgressBar: document.getElementById('budgetProgressBar'),
    kpiDailyAvg: document.getElementById('kpiDailyAvg'),
    kpiDailyLitersAvg: document.getElementById('kpiDailyLitersAvg'),
    kpiUnpaidAmount: document.getElementById('kpiUnpaidAmount'),
    kpiPaidText: document.getElementById('kpiPaidText'),
    spendingBars: document.getElementById('spendingBars'),
    chartPeriodLabel: document.getElementById('chartPeriodLabel'),
    downloadExcelBtn: document.getElementById('downloadExcelBtn'),
    downloadPdfBtn: document.getElementById('downloadPdfBtn'),
    quickLogTodayBtn: document.getElementById('quickLogTodayBtn'),
    openAddModalBtn: document.getElementById('openAddModalBtn'),
    markAllPaidBtn: document.getElementById('markAllPaidBtn'),
    whatsappBtn: document.getElementById('whatsappBtn'),
    shareOtherBtn: document.getElementById('shareOtherBtn'),
    entryForm: document.getElementById('entryForm'),
    entryModalLabel: document.getElementById('entryModalLabel'),
    entryClientUuid: document.getElementById('entryClientUuid'),
    entryDate: document.getElementById('entryDate'),
    entrySession: document.getElementById('entrySession'),
    entryMilkType: document.getElementById('entryMilkType'),
    entryQty: document.getElementById('entryQty'),
    entryRate: document.getElementById('entryRate'),
    entryTotal: document.getElementById('entryTotal'),
    entryPaid: document.getElementById('entryPaid'),
    entryNotes: document.getElementById('entryNotes'),
    sharePhoneInput: document.getElementById('sharePhoneInput'),
    sharePreviewText: document.getElementById('sharePreviewText'),
    openWhatsAppLink: document.getElementById('openWhatsAppLink'),
    copyHisabBtn: document.getElementById('copyHisabBtn'),
    nativeShareModalBtn: document.getElementById('nativeShareModalBtn'),
  };

  function fmtMoney(val) {
    const num = Number(val || 0);
    return `${state.currency}${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  function formatDateDisplay(isoDate) {
    if (!isoDate) return '';
    const [y, m, d] = isoDate.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
  }

  function getPeriodLabel() {
    if (state.selectedMonth === 'all') return 'All Time';
    const [y, m] = state.selectedMonth.split('-').map(Number);
    if (!y || !m) return state.selectedMonth;
    return new Date(y, m - 1, 1).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' });
  }

  function getFilteredEntries() {
    const q = state.searchQuery.trim().toLowerCase();
    return state.entries
      .filter((entry) => {
        if (state.selectedMonth !== 'all' && !(entry.date || '').startsWith(state.selectedMonth)) {
          return false;
        }
        if (q) {
          const hay = `${entry.milk_type} ${entry.notes} ${entry.session_label || entry.session} ${entry.date}`.toLowerCase();
          return hay.includes(q);
        }
        return true;
      })
      .sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.updated_at || '').localeCompare(a.updated_at || ''));
  }

  function updateExportLinks() {
    const monthQuery = encodeURIComponent(state.selectedMonth);
    if (els.downloadExcelBtn) {
      els.downloadExcelBtn.href = `/export/excel/?month=${monthQuery}`;
    }
    if (els.downloadPdfBtn) {
      els.downloadPdfBtn.href = `/export/pdf/?month=${monthQuery}`;
    }
  }

  function renderDashboard() {
    const filtered = getFilteredEntries();
    const totalLiters = filtered.reduce((sum, e) => sum + Number(e.quantity_liters || 0), 0);
    const totalAmount = filtered.reduce((sum, e) => sum + Number(e.total_amount || 0), 0);
    const paidAmount = filtered.reduce((sum, e) => sum + (e.is_paid ? Number(e.total_amount || 0) : 0), 0);
    const unpaidAmount = Math.max(0, totalAmount - paidAmount);
    const daysSet = new Set(filtered.map((e) => e.date));
    const daysCount = daysSet.size;
    const avgRate = totalLiters > 0 ? totalAmount / totalLiters : 0;
    const dailyAvgSpend = daysCount > 0 ? totalAmount / daysCount : 0;
    const dailyAvgLiters = daysCount > 0 ? totalLiters / daysCount : 0;

    els.kpiTotalLiters.textContent = `${totalLiters.toFixed(2)} L`;
    els.kpiDaysCount.textContent = `${daysCount} day${daysCount === 1 ? '' : 's'} • ${filtered.length} entr${filtered.length === 1 ? 'y' : 'ies'}`;
    els.kpiTotalAmount.textContent = fmtMoney(totalAmount);
    els.kpiDailyAvg.textContent = fmtMoney(dailyAvgSpend);
    els.kpiDailyLitersAvg.textContent = `${dailyAvgLiters.toFixed(2)} L / day`;
    els.kpiUnpaidAmount.textContent = fmtMoney(unpaidAmount);
    els.kpiPaidText.textContent = `Paid: ${fmtMoney(paidAmount)}`;

    if (state.monthlyBudget && state.monthlyBudget > 0 && state.selectedMonth !== 'all') {
      const pct = Math.min(100, Math.round((totalAmount / state.monthlyBudget) * 100));
      els.kpiBudgetText.textContent = `${pct}% of ${fmtMoney(state.monthlyBudget)} budget`;
      els.budgetProgressWrap.classList.remove('d-none');
      els.budgetProgressBar.style.width = `${pct}%`;
      els.budgetProgressBar.className = `progress-bar ${pct >= 100 ? 'bg-danger' : pct >= 80 ? 'bg-warning' : 'bg-success'}`;
    } else {
      els.kpiBudgetText.textContent = `Avg ${fmtMoney(avgRate)}/L`;
      els.budgetProgressWrap.classList.add('d-none');
    }

    if (els.chartPeriodLabel) {
      els.chartPeriodLabel.textContent = getPeriodLabel();
    }

    renderSpendingBars(filtered);
    renderTable(filtered);
    updateExportLinks();
  }

  function renderSpendingBars(filtered) {
    if (!els.spendingBars) return;
    if (!filtered.length) {
      els.spendingBars.innerHTML = '<div class="text-muted small py-3">Add entries to see your daily spending trend.</div>';
      return;
    }

    const byDay = {};
    for (const entry of filtered) {
      byDay[entry.date] = (byDay[entry.date] || 0) + Number(entry.total_amount || 0);
    }
    const dates = Object.keys(byDay).sort().slice(-15);
    const maxVal = Math.max(...dates.map((d) => byDay[d]), 1);

    els.spendingBars.innerHTML = dates
      .map((d) => {
        const val = byDay[d];
        const heightPct = Math.max(8, Math.round((val / maxVal) * 100));
        const dayNum = d.slice(8, 10) + '/' + d.slice(5, 7);
        return `
          <div class="spending-bar-col" title="${formatDateDisplay(d)}: ${fmtMoney(val)}">
            <div class="spending-bar-track">
              <div class="spending-bar-fill" style="height: ${heightPct}%;"></div>
            </div>
            <span class="spending-bar-label">${dayNum}</span>
          </div>
        `;
      })
      .join('');
  }

  function renderTable(filtered) {
    const esc = global.MilkSync.escapeHtml;
    if (!filtered.length) {
      els.tbody.innerHTML = `
        <tr>
          <td colspan="9" class="text-center py-5 text-muted">
            <i class="bi bi-droplet fs-2 d-block mb-2 text-primary opacity-50"></i>
            No milk entries found for <strong>${esc(getPeriodLabel())}</strong>.
            <div class="mt-2">
              <button type="button" class="btn btn-sm btn-primary" id="emptyAddBtn">Add First Entry</button>
            </div>
          </td>
        </tr>
      `;
      const emptyBtn = document.getElementById('emptyAddBtn');
      if (emptyBtn) emptyBtn.addEventListener('click', openAddModal);
      return;
    }

    els.tbody.innerHTML = filtered
      .map((e) => {
        const sessionLabel = e.session_label || SESSION_LABELS[e.session] || e.session;
        const pendingBadge = e.pending_sync
          ? ' <span class="badge text-bg-warning ms-1" title="Waiting to sync"><i class="bi bi-cloud-upload"></i></span>'
          : '';
        const paidBadge = e.is_paid
          ? '<span class="badge rounded-pill text-bg-success status-pill-btn">Paid</span>'
          : '<span class="badge rounded-pill text-bg-danger-subtle text-danger border border-danger-subtle status-pill-btn">Unpaid</span>';
        return `
          <tr data-uuid="${esc(e.client_uuid)}">
            <td class="fw-semibold text-nowrap">${esc(formatDateDisplay(e.date))}${pendingBadge}</td>
            <td><span class="badge text-bg-light border text-dark">${esc(sessionLabel)}</span></td>
            <td>${esc(e.milk_type)}</td>
            <td class="text-end fw-semibold">${Number(e.quantity_liters).toFixed(2)}</td>
            <td class="text-end text-muted">${fmtMoney(e.rate_per_liter)}</td>
            <td class="text-end fw-bold">${fmtMoney(e.total_amount)}</td>
            <td class="text-center">
              <button type="button" class="btn btn-link p-0 text-decoration-none toggle-paid-btn" data-uuid="${esc(e.client_uuid)}" title="Toggle Paid/Unpaid">
                ${paidBadge}
              </button>
            </td>
            <td class="small text-muted">${esc(e.notes || '')}</td>
            <td class="text-end text-nowrap">
              <button type="button" class="btn btn-sm btn-outline-primary edit-entry-btn me-1" data-uuid="${esc(e.client_uuid)}" title="Edit">
                <i class="bi bi-pencil"></i>
              </button>
              <button type="button" class="btn btn-sm btn-outline-danger delete-entry-btn" data-uuid="${esc(e.client_uuid)}" title="Delete">
                <i class="bi bi-trash"></i>
              </button>
            </td>
          </tr>
        `;
      })
      .join('');
  }

  function recalcModalTotal() {
    const qty = parseFloat(els.entryQty.value || '0');
    const rate = parseFloat(els.entryRate.value || '0');
    if (!Number.isNaN(qty) && !Number.isNaN(rate)) {
      els.entryTotal.value = (qty * rate).toFixed(2);
    }
  }

  function openAddModal() {
    els.entryModalLabel.textContent = 'Add Milk Entry';
    els.entryClientUuid.value = '';
    els.entryDate.value = state.today;
    els.entrySession.value = new Date().getHours() >= 15 ? 'evening' : 'morning';
    els.entryMilkType.value = state.defaultType;
    els.entryQty.value = state.defaultQty;
    els.entryRate.value = state.defaultRate;
    els.entryTotal.value = (state.defaultQty * state.defaultRate).toFixed(2);
    els.entryPaid.checked = false;
    els.entryNotes.value = '';
    if (entryModal) entryModal.show();
  }

  function openEditModal(clientUuid) {
    const entry = state.entries.find((e) => e.client_uuid === clientUuid);
    if (!entry) return;
    els.entryModalLabel.textContent = 'Edit Milk Entry';
    els.entryClientUuid.value = entry.client_uuid;
    els.entryDate.value = entry.date;
    els.entrySession.value = entry.session || 'morning';
    els.entryMilkType.value = entry.milk_type || state.defaultType;
    els.entryQty.value = entry.quantity_liters;
    els.entryRate.value = entry.rate_per_liter;
    els.entryTotal.value = Number(entry.total_amount).toFixed(2);
    els.entryPaid.checked = Boolean(entry.is_paid);
    els.entryNotes.value = entry.notes || '';
    if (entryModal) entryModal.show();
  }

  function buildHisabText() {
    const filtered = getFilteredEntries().slice().sort((a, b) => (a.date || '').localeCompare(b.date || ''));
    const totalLiters = filtered.reduce((sum, e) => sum + Number(e.quantity_liters || 0), 0);
    const totalAmount = filtered.reduce((sum, e) => sum + Number(e.total_amount || 0), 0);
    const paidAmount = filtered.reduce((sum, e) => sum + (e.is_paid ? Number(e.total_amount || 0) : 0), 0);
    const unpaidAmount = Math.max(0, totalAmount - paidAmount);
    const daysCount = new Set(filtered.map((e) => e.date)).size;

    const lines = [
      `🥛 *Milk Hisab — ${getPeriodLabel()}*`,
      `👤 Account: ${state.displayName}${state.vendorName ? ` | Dairy: ${state.vendorName}` : ''}`,
      `📅 Days: ${daysCount} | 💧 Total Milk: ${totalLiters.toFixed(2)} L`,
      `💰 Total Amount: ${fmtMoney(totalAmount)}`,
      `✅ Paid: ${fmtMoney(paidAmount)} | ⏳ Balance Due: ${fmtMoney(unpaidAmount)}`,
      '',
      '📋 *Daily Details:*',
    ];

    if (!filtered.length) {
      lines.push('No entries recorded for this period.');
    } else {
      for (const e of filtered) {
        const sess = SESSION_LABELS[e.session] || e.session;
        const statusIcon = e.is_paid ? '✅' : '⏳';
        const noteStr = e.notes ? ` (${e.notes})` : '';
        lines.push(
          `• ${formatDateDisplay(e.date)} [${sess}] ${Number(e.quantity_liters).toFixed(2)}L × ${fmtMoney(e.rate_per_liter)} = ${fmtMoney(e.total_amount)} ${statusIcon}${noteStr}`
        );
      }
    }
    lines.push('', 'Sent via Milk Hisab');
    return lines.join('\n');
  }

  function updateWhatsAppHref() {
    const phoneDigits = (els.sharePhoneInput.value || '').replace(/\D/g, '');
    const encoded = encodeURIComponent(els.sharePreviewText.value || '');
    els.openWhatsAppLink.href = phoneDigits
      ? `https://wa.me/${phoneDigits}?text=${encoded}`
      : `https://wa.me/?text=${encoded}`;
  }

  function openShareModal() {
    els.sharePhoneInput.value = state.vendorPhone || '';
    els.sharePreviewText.value = buildHisabText();
    updateWhatsAppHref();
    if (shareModal) shareModal.show();
  }

  async function shareViaOtherApps(text) {
    const title = `Milk Hisab - ${getPeriodLabel()}`;
    if (navigator.share) {
      try {
        await navigator.share({ title, text });
        return;
      } catch (err) {
        if (err && err.name === 'AbortError') return;
      }
    }
    try {
      await navigator.clipboard.writeText(text);
      global.MilkSync.showToast('Hisab copied! Paste it into any app.', 'success');
    } catch (_) {
      openShareModal();
    }
  }

  async function refreshFromLocalDB(applySettings = false) {
    state.entries = await global.MilkDB.getAllEntries();
    if (applySettings) {
      const savedSettings = await global.MilkDB.getMeta('user_settings');
      if (savedSettings) {
        state.currency = savedSettings.currency_symbol || state.currency;
        state.defaultRate = Number(savedSettings.default_rate ?? state.defaultRate);
        state.defaultQty = Number(savedSettings.default_quantity ?? state.defaultQty);
        state.defaultType = savedSettings.default_milk_type || state.defaultType;
        state.vendorName = savedSettings.vendor_name ?? state.vendorName;
        state.vendorPhone = savedSettings.vendor_phone ?? state.vendorPhone;
        state.monthlyBudget = savedSettings.monthly_budget ?? state.monthlyBudget;
      }
    }
    renderDashboard();
  }

  function bindEvents() {
    if (els.openAddModalBtn) {
      els.openAddModalBtn.addEventListener('click', openAddModal);
    }

    if (els.quickLogTodayBtn) {
      els.quickLogTodayBtn.addEventListener('click', async () => {
        const qty = state.defaultQty;
        const rate = state.defaultRate;
        const total = Number((qty * rate).toFixed(2));
        await global.MilkSync.queueUpsert({
          date: state.today,
          session: new Date().getHours() >= 15 ? 'evening' : 'morning',
          session_label: new Date().getHours() >= 15 ? 'Evening' : 'Morning',
          milk_type: state.defaultType,
          quantity_liters: qty,
          rate_per_liter: rate,
          total_amount: total,
          is_paid: false,
          notes: 'Quick log',
        });
        global.MilkSync.showToast(`Logged ${qty}L (${fmtMoney(total)}) for today!`, 'success');
      });
    }

    document.querySelectorAll('.qty-chip').forEach((btn) => {
      btn.addEventListener('click', () => {
        els.entryQty.value = btn.dataset.qty;
        recalcModalTotal();
      });
    });

    if (els.entryQty) els.entryQty.addEventListener('input', recalcModalTotal);
    if (els.entryRate) els.entryRate.addEventListener('input', recalcModalTotal);

    if (els.entryForm) {
      els.entryForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const sessionVal = els.entrySession.value;
        const payload = {
          client_uuid: els.entryClientUuid.value || undefined,
          date: els.entryDate.value,
          session: sessionVal,
          session_label: SESSION_LABELS[sessionVal] || sessionVal,
          milk_type: els.entryMilkType.value,
          quantity_liters: parseFloat(els.entryQty.value),
          rate_per_liter: parseFloat(els.entryRate.value),
          total_amount: parseFloat(els.entryTotal.value),
          is_paid: els.entryPaid.checked,
          notes: els.entryNotes.value.trim(),
        };
        if (entryModal) entryModal.hide();
        await global.MilkSync.queueUpsert(payload);
        global.MilkSync.showToast(
          navigator.onLine ? 'Milk entry saved & synced.' : 'Saved offline! Will sync automatically.',
          navigator.onLine ? 'success' : 'warning'
        );
      });
    }

    if (els.tbody) {
      els.tbody.addEventListener('click', async (e) => {
        const editBtn = e.target.closest('.edit-entry-btn');
        if (editBtn) {
          openEditModal(editBtn.dataset.uuid);
          return;
        }
        const delBtn = e.target.closest('.delete-entry-btn');
        if (delBtn) {
          if (confirm('Delete this milk entry?')) {
            await global.MilkSync.queueDelete(delBtn.dataset.uuid);
            global.MilkSync.showToast('Entry deleted.', 'secondary');
          }
          return;
        }
        const toggleBtn = e.target.closest('.toggle-paid-btn');
        if (toggleBtn) {
          const entry = state.entries.find((item) => item.client_uuid === toggleBtn.dataset.uuid);
          if (entry) {
            await global.MilkSync.queueUpsert({ ...entry, is_paid: !entry.is_paid });
          }
        }
      });
    }

    if (els.markAllPaidBtn) {
      els.markAllPaidBtn.addEventListener('click', async () => {
        const unpaid = getFilteredEntries().filter((e) => !e.is_paid);
        if (!unpaid.length) {
          global.MilkSync.showToast('All entries in this period are already paid.', 'info');
          return;
        }
        if (!confirm(`Mark ${unpaid.length} unpaid entry(s) as Paid?`)) return;
        for (const entry of unpaid) {
          await global.MilkSync.queueUpsert({ ...entry, is_paid: true });
        }
        global.MilkSync.showToast(`Marked ${unpaid.length} entries as Paid!`, 'success');
      });
    }

    if (els.monthFilter) {
      els.monthFilter.addEventListener('change', () => {
        state.selectedMonth = els.monthFilter.value || 'all';
        els.allTimeBtn.classList.toggle('btn-dark', state.selectedMonth === 'all');
        els.allTimeBtn.classList.toggle('btn-outline-secondary', state.selectedMonth !== 'all');
        renderDashboard();
      });
    }

    if (els.allTimeBtn) {
      els.allTimeBtn.addEventListener('click', () => {
        if (state.selectedMonth === 'all') {
          state.selectedMonth = state.today.slice(0, 7);
          els.monthFilter.value = state.selectedMonth;
          els.allTimeBtn.classList.remove('btn-dark');
          els.allTimeBtn.classList.add('btn-outline-secondary');
        } else {
          state.selectedMonth = 'all';
          els.monthFilter.value = '';
          els.allTimeBtn.classList.add('btn-dark');
          els.allTimeBtn.classList.remove('btn-outline-secondary');
        }
        renderDashboard();
      });
    }

    if (els.searchFilter) {
      els.searchFilter.addEventListener('input', () => {
        state.searchQuery = els.searchFilter.value;
        renderDashboard();
      });
    }

    if (els.whatsappBtn) els.whatsappBtn.addEventListener('click', openShareModal);
    if (els.sharePhoneInput) els.sharePhoneInput.addEventListener('input', updateWhatsAppHref);
    if (els.sharePreviewText) els.sharePreviewText.addEventListener('input', updateWhatsAppHref);

    if (els.copyHisabBtn) {
      els.copyHisabBtn.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(els.sharePreviewText.value);
          global.MilkSync.showToast('Hisab copied to clipboard!', 'success');
        } catch (_) {
          els.sharePreviewText.select();
          document.execCommand('copy');
          global.MilkSync.showToast('Hisab copied!', 'success');
        }
      });
    }

    if (els.shareOtherBtn) {
      els.shareOtherBtn.addEventListener('click', () => shareViaOtherApps(buildHisabText()));
    }
    if (els.nativeShareModalBtn) {
      els.nativeShareModalBtn.addEventListener('click', () => shareViaOtherApps(els.sharePreviewText.value));
    }

    [els.downloadExcelBtn, els.downloadPdfBtn].forEach((btn) => {
      if (!btn) return;
      btn.addEventListener('click', (e) => {
        if (!navigator.onLine) {
          e.preventDefault();
          global.MilkSync.showToast('Excel/PDF download requires an internet connection.', 'warning');
        }
      });
    });

    global.addEventListener('milkhisab:data-changed', () => refreshFromLocalDB(true));
  }

  async function init() {
    await global.MilkDB.ensureUserScope(state.username);
    bindEvents();
    global.MilkSync.initAutoSync();
    await refreshFromLocalDB(true);
    if (navigator.onLine) {
      await global.MilkSync.syncNow(false);
    }
  }

  init();
})(window);
