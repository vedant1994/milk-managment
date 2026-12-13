(function (global) {
  const root = document.getElementById('appRoot');
  if (!root) return;

  const tr = (key) => (typeof global.t === 'function' ? global.t(key) : key);

  const LOCALE_MAP = {
    en: 'en-IN',
    gu: 'gu-IN',
    hi: 'hi-IN',
  };

  function getLocale() {
    return LOCALE_MAP[global.MILK_LANG] || 'en-IN';
  }

  function getSessionLabel(sessionCode) {
    if (sessionCode === 'morning') return tr('session_morning');
    if (sessionCode === 'evening') return tr('session_evening');
    if (sessionCode === 'full_day') return tr('session_full_day');
    return sessionCode;
  }

  function getMilkTypeLabel(typeVal) {
    const map = {
      'Cow': 'milk_cow',
      'Buffalo': 'milk_buffalo',
      'Full Cream': 'milk_full_cream',
      'Toned': 'milk_toned',
      'Mixed': 'milk_mixed',
      'Other': 'milk_other',
    };
    return map[typeVal] ? tr(map[typeVal]) : typeVal;
  }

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
    mobileList: document.getElementById('entriesMobileList'),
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
    quickLogMobileBtn: document.getElementById('quickLogMobileBtn'),
    openAddModalBtn: document.getElementById('openAddModalBtn'),
    openAddMobileBtn: document.getElementById('openAddMobileBtn'),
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
    return dt.toLocaleDateString(getLocale(), { day: '2-digit', month: 'short', year: 'numeric' });
  }

  function getPeriodLabel() {
    if (state.selectedMonth === 'all') return tr('all_time');
    const [y, m] = state.selectedMonth.split('-').map(Number);
    if (!y || !m) return state.selectedMonth;
    return new Date(y, m - 1, 1).toLocaleDateString(getLocale(), { month: 'long', year: 'numeric' });
  }

  function getFilteredEntries() {
    const q = state.searchQuery.trim().toLowerCase();
    return state.entries
      .filter((entry) => {
        if (state.selectedMonth !== 'all' && !(entry.date || '').startsWith(state.selectedMonth)) {
          return false;
        }
        if (q) {
          const hay = `${entry.milk_type} ${getMilkTypeLabel(entry.milk_type)} ${entry.notes} ${getSessionLabel(entry.session)} ${entry.date}`.toLowerCase();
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

    const dayLabel = daysCount === 1 ? tr('day_word') : tr('days_word');
    const entryLabel = filtered.length === 1 ? tr('entry_word') : tr('entries_word');

    els.kpiTotalLiters.textContent = `${totalLiters.toFixed(2)} L`;
    els.kpiDaysCount.textContent = `${daysCount} ${dayLabel} • ${filtered.length} ${entryLabel}`;
    els.kpiTotalAmount.textContent = fmtMoney(totalAmount);
    els.kpiDailyAvg.textContent = fmtMoney(dailyAvgSpend);
    els.kpiDailyLitersAvg.textContent = `${dailyAvgLiters.toFixed(2)} L ${tr('per_day')}`;
    els.kpiUnpaidAmount.textContent = fmtMoney(unpaidAmount);
    els.kpiPaidText.textContent = `${tr('paid_prefix')} ${fmtMoney(paidAmount)}`;

    if (state.monthlyBudget && state.monthlyBudget > 0 && state.selectedMonth !== 'all') {
      const pct = Math.min(100, Math.round((totalAmount / state.monthlyBudget) * 100));
      els.kpiBudgetText.textContent = `${pct}% ${tr('budget_of')} ${fmtMoney(state.monthlyBudget)} ${tr('budget_word')}`;
      els.budgetProgressWrap.classList.remove('d-none');
      els.budgetProgressBar.style.width = `${pct}%`;
      els.budgetProgressBar.className = `progress-bar ${pct >= 100 ? 'bg-danger' : pct >= 80 ? 'bg-warning' : 'bg-success'}`;
    } else {
      els.kpiBudgetText.textContent = `${tr('avg_word')} ${fmtMoney(avgRate)}/L`;
      els.budgetProgressWrap.classList.add('d-none');
    }

    if (els.chartPeriodLabel) {
      els.chartPeriodLabel.textContent = getPeriodLabel();
    }

    renderSpendingBars(filtered);
    renderLedger(filtered);
    updateExportLinks();
  }

  function renderSpendingBars(filtered) {
    if (!els.spendingBars) return;
    if (!filtered.length) {
      els.spendingBars.innerHTML = `<div class="text-muted small py-3">${global.MilkSync.escapeHtml(tr('chart_empty'))}</div>`;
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

  function renderLedger(filtered) {
    const esc = global.MilkSync.escapeHtml;
    if (!filtered.length) {
      const emptyHtml = `
        <div class="text-center py-5 text-muted px-3">
          <i class="bi bi-droplet fs-2 d-block mb-2 text-primary opacity-50"></i>
          ${esc(tr('no_entries_for'))} <strong>${esc(getPeriodLabel())}</strong>.
          <div class="mt-3">
            <button type="button" class="btn btn-sm btn-primary empty-add-trigger">${esc(tr('add_first_entry'))}</button>
          </div>
        </div>
      `;
      if (els.tbody) {
        els.tbody.innerHTML = `<tr><td colspan="9">${emptyHtml}</td></tr>`;
      }
      if (els.mobileList) {
        els.mobileList.innerHTML = emptyHtml;
      }
      return;
    }

    if (els.tbody) {
      els.tbody.innerHTML = filtered
        .map((e) => {
          const sessionLabel = getSessionLabel(e.session);
          const typeLabel = getMilkTypeLabel(e.milk_type);
          const pendingBadge = e.pending_sync
            ? ' <span class="badge text-bg-warning ms-1"><i class="bi bi-cloud-upload"></i></span>'
            : '';
          const paidBadge = e.is_paid
            ? `<span class="badge rounded-pill text-bg-success status-pill-btn">${esc(tr('status_paid'))}</span>`
            : `<span class="badge rounded-pill text-bg-danger-subtle text-danger border border-danger-subtle status-pill-btn">${esc(tr('status_unpaid'))}</span>`;
          return `
            <tr data-uuid="${esc(e.client_uuid)}">
              <td class="fw-semibold text-nowrap">${esc(formatDateDisplay(e.date))}${pendingBadge}</td>
              <td><span class="badge text-bg-light border text-dark">${esc(sessionLabel)}</span></td>
              <td>${esc(typeLabel)}</td>
              <td class="text-end fw-semibold">${Number(e.quantity_liters).toFixed(2)}</td>
              <td class="text-end text-muted">${fmtMoney(e.rate_per_liter)}</td>
              <td class="text-end fw-bold">${fmtMoney(e.total_amount)}</td>
              <td class="text-center">
                <button type="button" class="btn btn-link p-0 text-decoration-none toggle-paid-btn" data-uuid="${esc(e.client_uuid)}">
                  ${paidBadge}
                </button>
              </td>
              <td class="small text-muted">${esc(e.notes || '')}</td>
              <td class="text-end text-nowrap">
                <button type="button" class="btn btn-sm btn-outline-primary edit-entry-btn me-1" data-uuid="${esc(e.client_uuid)}" title="${esc(tr('btn_edit'))}">
                  <i class="bi bi-pencil"></i>
                </button>
                <button type="button" class="btn btn-sm btn-outline-danger delete-entry-btn" data-uuid="${esc(e.client_uuid)}" title="${esc(tr('btn_delete'))}">
                  <i class="bi bi-trash"></i>
                </button>
              </td>
            </tr>
          `;
        })
        .join('');
    }

    if (els.mobileList) {
      els.mobileList.innerHTML = filtered
        .map((e) => {
          const sessionLabel = getSessionLabel(e.session);
          const typeLabel = getMilkTypeLabel(e.milk_type);
          const pendingBadge = e.pending_sync
            ? ' <span class="badge text-bg-warning ms-1"><i class="bi bi-cloud-upload"></i></span>'
            : '';
          const paidBadge = e.is_paid
            ? `<span class="badge rounded-pill text-bg-success status-pill-btn">${esc(tr('status_paid'))}</span>`
            : `<span class="badge rounded-pill text-bg-danger-subtle text-danger border border-danger-subtle status-pill-btn">${esc(tr('status_unpaid'))}</span>`;
          const notesHtml = e.notes ? `<div class="small text-muted mt-1"><i class="bi bi-chat-left-text me-1"></i>${esc(e.notes)}</div>` : '';

          return `
            <div class="ledger-mobile-card" data-uuid="${esc(e.client_uuid)}">
              <div class="d-flex justify-content-between align-items-start gap-2">
                <div>
                  <div class="fw-bold">${esc(formatDateDisplay(e.date))}${pendingBadge}</div>
                  <div class="small text-muted mt-1">
                    <span class="badge text-bg-light border text-dark me-1">${esc(sessionLabel)}</span>
                    <span>${esc(typeLabel)}</span>
                  </div>
                </div>
                <div class="text-end">
                  <div class="fs-5 fw-bold text-dark">${fmtMoney(e.total_amount)}</div>
                  <div class="small text-muted">${Number(e.quantity_liters).toFixed(2)} L × ${fmtMoney(e.rate_per_liter)}</div>
                </div>
              </div>
              ${notesHtml}
              <div class="d-flex justify-content-between align-items-center mt-2 pt-2 border-top border-light-subtle">
                <button type="button" class="btn btn-link p-0 text-decoration-none toggle-paid-btn" data-uuid="${esc(e.client_uuid)}">
                  ${paidBadge}
                </button>
                <div class="d-flex gap-2">
                  <button type="button" class="btn btn-sm btn-outline-primary edit-entry-btn" data-uuid="${esc(e.client_uuid)}">
                    <i class="bi bi-pencil me-1"></i>${esc(tr('btn_edit'))}
                  </button>
                  <button type="button" class="btn btn-sm btn-outline-danger delete-entry-btn" data-uuid="${esc(e.client_uuid)}">
                    <i class="bi bi-trash"></i>
                  </button>
                </div>
              </div>
            </div>
          `;
        })
        .join('');
    }
  }

  function recalcModalTotal() {
    const qty = parseFloat(els.entryQty.value || '0');
    const rate = parseFloat(els.entryRate.value || '0');
    if (!Number.isNaN(qty) && !Number.isNaN(rate)) {
      els.entryTotal.value = (qty * rate).toFixed(2);
    }
  }

  function getTodayIso() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    const d = String(now.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  function openAddModal() {
    els.entryModalLabel.textContent = tr('add_milk_entry');
    els.entryClientUuid.value = '';
    els.entryDate.value = getTodayIso();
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
    els.entryModalLabel.textContent = tr('edit_milk_entry');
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
      `🥛 *${tr('wa_header')} — ${getPeriodLabel()}*`,
      `👤 ${tr('wa_account')}: ${state.displayName}${state.vendorName ? ` | ${tr('wa_dairy')}: ${state.vendorName}` : ''}`,
      `📅 ${tr('wa_days')}: ${daysCount} | 💧 ${tr('wa_total_milk')}: ${totalLiters.toFixed(2)} L`,
      `💰 ${tr('wa_total_amount')}: ${fmtMoney(totalAmount)}`,
      `✅ ${tr('wa_paid')}: ${fmtMoney(paidAmount)} | ⏳ ${tr('wa_balance_due')}: ${fmtMoney(unpaidAmount)}`,
      '',
      `📋 *${tr('wa_daily_details')}*`,
    ];

    if (!filtered.length) {
      lines.push(tr('wa_no_entries'));
    } else {
      for (const e of filtered) {
        const sess = getSessionLabel(e.session);
        const statusIcon = e.is_paid ? '✅' : '⏳';
        const noteStr = e.notes ? ` (${e.notes})` : '';
        lines.push(
          `• ${formatDateDisplay(e.date)} [${sess}] ${Number(e.quantity_liters).toFixed(2)}L × ${fmtMoney(e.rate_per_liter)} = ${fmtMoney(e.total_amount)} ${statusIcon}${noteStr}`
        );
      }
    }
    lines.push('', tr('wa_footer'));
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
    const title = `${tr('wa_header')} - ${getPeriodLabel()}`;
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
      global.MilkSync.showToast(tr('toast_copied_paste'), 'success');
    } catch (_) {
      openShareModal();
    }
  }

  async function handleQuickLog() {
    const todayIso = getTodayIso();
    const qty = state.defaultQty;
    const rate = state.defaultRate;
    const total = Number((qty * rate).toFixed(2));
    const sess = new Date().getHours() >= 15 ? 'evening' : 'morning';
    const existing = state.entries.find(
      (e) => e.date === todayIso && e.session === sess && e.milk_type === state.defaultType
    );
    await global.MilkSync.queueUpsert({
      client_uuid: existing ? existing.client_uuid : undefined,
      date: todayIso,
      session: sess,
      session_label: getSessionLabel(sess),
      milk_type: state.defaultType,
      quantity_liters: qty,
      rate_per_liter: rate,
      total_amount: total,
      is_paid: existing ? Boolean(existing.is_paid) : false,
      notes: tr('quick_log'),
    });
    global.MilkSync.showToast(`${tr('toast_quick_logged')}: ${qty}L (${fmtMoney(total)})`, 'success');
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
    [els.openAddModalBtn, els.openAddMobileBtn].forEach((btn) => {
      if (btn) btn.addEventListener('click', openAddModal);
    });

    [els.quickLogTodayBtn, els.quickLogMobileBtn].forEach((btn) => {
      if (btn) btn.addEventListener('click', handleQuickLog);
    });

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
          session_label: getSessionLabel(sessionVal),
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
          navigator.onLine ? tr('toast_saved_online') : tr('toast_saved_offline'),
          navigator.onLine ? 'success' : 'warning'
        );
      });
    }

    // Shared event delegation for both desktop table rows and mobile ledger cards
    root.addEventListener('click', async (e) => {
      if (e.target.closest('.empty-add-trigger')) {
        openAddModal();
        return;
      }
      const editBtn = e.target.closest('.edit-entry-btn');
      if (editBtn) {
        openEditModal(editBtn.dataset.uuid);
        return;
      }
      const delBtn = e.target.closest('.delete-entry-btn');
      if (delBtn) {
        if (confirm(tr('confirm_delete'))) {
          await global.MilkSync.queueDelete(delBtn.dataset.uuid);
          global.MilkSync.showToast(tr('toast_deleted'), 'secondary');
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

    if (els.markAllPaidBtn) {
      els.markAllPaidBtn.addEventListener('click', async () => {
        const unpaid = getFilteredEntries().filter((e) => !e.is_paid);
        if (!unpaid.length) {
          global.MilkSync.showToast(tr('toast_all_already_paid'), 'info');
          return;
        }
        if (!confirm(tr('confirm_mark_paid'))) return;
        await global.MilkSync.queueBulkUpsert(unpaid.map((entry) => ({ ...entry, is_paid: true })));
        global.MilkSync.showToast(`${unpaid.length} ${tr('toast_marked_paid')}`, 'success');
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
          state.selectedMonth = getTodayIso().slice(0, 7);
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
          global.MilkSync.showToast(tr('toast_copied'), 'success');
        } catch (_) {
          els.sharePreviewText.select();
          document.execCommand('copy');
          global.MilkSync.showToast(tr('toast_copied'), 'success');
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
          global.MilkSync.showToast(tr('toast_export_offline'), 'warning');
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
