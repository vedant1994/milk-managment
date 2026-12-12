(function (global) {
  let syncInFlight = null;
  let syncPendingRerun = false;

  function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^|; )' + name + '=([^;]*)'));
    return match ? decodeURIComponent(match[2]) : '';
  }

  function showToast(message, variant = 'primary') {
    const container = document.getElementById('toastContainer');
    if (!container || !global.bootstrap) return;
    const wrapper = document.createElement('div');
    wrapper.className = `toast align-items-center text-bg-${variant} border-0`;
    wrapper.setAttribute('role', 'alert');
    wrapper.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
      </div>
    `;
    container.appendChild(wrapper);
    const toast = new global.bootstrap.Toast(wrapper, { delay: 3200 });
    wrapper.addEventListener('hidden.bs.toast', () => wrapper.remove());
    toast.show();
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function generateUuid() {
    if (global.crypto && typeof global.crypto.randomUUID === 'function') {
      return global.crypto.randomUUID();
    }
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
      const r = (Math.random() * 16) | 0;
      const v = c === 'x' ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });
  }

  async function updateStatusUI(isSyncing = false) {
    const dot = document.getElementById('syncDot');
    const text = document.getElementById('syncStatusText');
    const offlineBanner = document.getElementById('offlineBanner');
    const offlinePendingLabel = document.getElementById('offlinePendingLabel');

    let pendingCount = 0;
    try {
      const ops = await global.MilkDB.getPendingOps();
      pendingCount = ops.length;
    } catch (_) {
      pendingCount = 0;
    }

    const online = navigator.onLine;
    if (offlineBanner) {
      offlineBanner.classList.toggle('d-none', online);
    }
    if (offlinePendingLabel) {
      offlinePendingLabel.textContent = `${pendingCount} pending`;
    }

    if (!dot || !text) return;

    dot.classList.remove('bg-success', 'bg-warning', 'bg-danger', 'bg-info');
    if (isSyncing) {
      dot.classList.add('bg-info');
      text.textContent = 'Syncing...';
    } else if (!online) {
      dot.classList.add('bg-warning');
      text.textContent = pendingCount > 0 ? `Offline (${pendingCount})` : 'Offline';
    } else if (pendingCount > 0) {
      dot.classList.add('bg-warning');
      text.textContent = `Pending (${pendingCount})`;
    } else {
      dot.classList.add('bg-success');
      text.textContent = 'Synced';
    }
  }

  async function registerBackgroundSync() {
    if ('serviceWorker' in navigator && 'SyncManager' in global) {
      try {
        const reg = await navigator.serviceWorker.ready;
        await reg.sync.register('milk-hisab-sync');
      } catch (_) {
        // Fallback interval & online listener handle sync
      }
    }
  }

  async function queueUpsert(entry) {
    const clientUuid = entry.client_uuid || generateUuid();
    const record = {
      ...entry,
      client_uuid: clientUuid,
      pending_sync: true,
      updated_at: new Date().toISOString(),
    };
    await global.MilkDB.putEntry(record);
    await global.MilkDB.enqueueOp({
      op_id: generateUuid(),
      action: 'upsert',
      client_uuid: clientUuid,
      payload: {
        date: record.date,
        session: record.session,
        session_label: record.session_label,
        milk_type: record.milk_type,
        quantity_liters: record.quantity_liters,
        rate_per_liter: record.rate_per_liter,
        total_amount: record.total_amount,
        is_paid: Boolean(record.is_paid),
        notes: record.notes || '',
      },
      queued_at: new Date().toISOString(),
    });

    global.dispatchEvent(new CustomEvent('milkhisab:data-changed'));
    await updateStatusUI();

    if (navigator.onLine) {
      return syncNow(false);
    }
    await registerBackgroundSync();
    return { synced: false, offline: true };
  }

  async function queueDelete(clientUuid) {
    await global.MilkDB.deleteLocalEntry(clientUuid);
    await global.MilkDB.enqueueOp({
      op_id: generateUuid(),
      action: 'delete',
      client_uuid: clientUuid,
      payload: {},
      queued_at: new Date().toISOString(),
    });

    global.dispatchEvent(new CustomEvent('milkhisab:data-changed'));
    await updateStatusUI();

    if (navigator.onLine) {
      return syncNow(false);
    }
    await registerBackgroundSync();
    return { synced: false, offline: true };
  }

  async function syncNow(manual = false) {
    if (syncInFlight) {
      syncPendingRerun = true;
      return syncInFlight;
    }
    if (!navigator.onLine) {
      await updateStatusUI(false);
      if (manual) showToast('You are offline. Changes will auto-sync when connected.', 'warning');
      return { synced: false, offline: true };
    }

    syncInFlight = (async () => {
      await updateStatusUI(true);
      try {
        const pendingOps = await global.MilkDB.getPendingOps();
        let data = null;

        if (pendingOps.length > 0) {
          const resp = await fetch('/api/sync/', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': getCookie('csrftoken'),
            },
            credentials: 'same-origin',
            body: JSON.stringify({ operations: pendingOps }),
          });
          if (resp.status === 401) {
            showToast('Session expired. Please log in again to sync.', 'warning');
            return { synced: false, authRequired: true };
          }
          if (!resp.ok) throw new Error(`Sync failed (${resp.status})`);
          data = await resp.json();

          if (data.synced_op_ids && data.synced_op_ids.length) {
            await global.MilkDB.removeOps(data.synced_op_ids);
          }
          if (manual && pendingOps.length > 0) {
            showToast(`Synced ${data.synced_op_ids.length} offline change(s)!`, 'success');
          }
        } else {
          const resp = await fetch('/api/entries/?month=all', { credentials: 'same-origin' });
          if (resp.status === 401) {
            return { synced: false, authRequired: true };
          }
          if (!resp.ok) throw new Error(`Fetch failed (${resp.status})`);
          data = await resp.json();
          if (manual) showToast('Ledger is up to date.', 'success');
        }

        if (data && Array.isArray(data.entries)) {
          await global.MilkDB.replaceEntriesWithServerAndPending(data.entries);
        }
        if (data && data.settings) {
          await global.MilkDB.setMeta('user_settings', data.settings);
        }
        if (data && data.server_time) {
          await global.MilkDB.setMeta('last_synced_at', data.server_time);
        }

        global.dispatchEvent(new CustomEvent('milkhisab:data-changed', { detail: data }));
        return { synced: true, data };
      } catch (err) {
        if (manual) {
          showToast('Could not reach server. Saved locally.', 'warning');
        }
        await registerBackgroundSync();
        return { synced: false, error: err.message };
      } finally {
        syncInFlight = null;
        await updateStatusUI(false);
        if (syncPendingRerun) {
          syncPendingRerun = false;
          setTimeout(() => syncNow(false), 50);
        }
      }
    })();

    return syncInFlight;
  }

  function initAutoSync() {
    const syncBtn = document.getElementById('syncStatusBtn');
    if (syncBtn) {
      syncBtn.addEventListener('click', () => syncNow(true));
    }

    global.addEventListener('online', () => {
      showToast('Back online! Syncing milk entries...', 'info');
      syncNow(false);
    });

    global.addEventListener('offline', () => {
      updateStatusUI(false);
      showToast('Offline mode active. Changes will sync automatically later.', 'warning');
    });

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && navigator.onLine) {
        syncNow(false);
      }
    });

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.addEventListener('message', (event) => {
        if (event.data && event.data.type === 'RUN_SYNC') {
          syncNow(false);
        }
      });
    }

    // Periodic safety check every 30s if pending ops exist
    setInterval(async () => {
      if (!navigator.onLine) return;
      const ops = await global.MilkDB.getPendingOps();
      if (ops.length > 0) {
        syncNow(false);
      }
    }, 30000);

    updateStatusUI(false);
  }

  global.MilkSync = {
    initAutoSync,
    syncNow,
    queueUpsert,
    queueDelete,
    updateStatusUI,
    showToast,
    escapeHtml,
  };
})(window);
