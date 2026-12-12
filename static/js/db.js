(function (global) {
  const DB_NAME = 'milk-hisab-db';
  const DB_VERSION = 1;

  function openDB() {
    return new Promise((resolve, reject) => {
      if (!('indexedDB' in global)) {
        reject(new Error('IndexedDB is not supported in this browser.'));
        return;
      }
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = (event) => {
        const db = event.target.result;
        if (!db.objectStoreNames.contains('entries')) {
          const entriesStore = db.createObjectStore('entries', { keyPath: 'client_uuid' });
          entriesStore.createIndex('date', 'date', { unique: false });
        }
        if (!db.objectStoreNames.contains('syncQueue')) {
          db.createObjectStore('syncQueue', { keyPath: 'op_id' });
        }
        if (!db.objectStoreNames.contains('meta')) {
          db.createObjectStore('meta', { keyPath: 'key' });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function withStore(storeName, mode, callback) {
    const db = await openDB();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(storeName, mode);
      const store = tx.objectStore(storeName);
      const result = callback(store);
      tx.oncomplete = () => {
        db.close();
        resolve(result && result.result !== undefined ? result.result : result);
      };
      tx.onerror = () => {
        db.close();
        reject(tx.error);
      };
    });
  }

  function requestToPromise(req) {
    return new Promise((resolve, reject) => {
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function getMeta(key) {
    const db = await openDB();
    try {
      const tx = db.transaction('meta', 'readonly');
      const val = await requestToPromise(tx.objectStore('meta').get(key));
      return val ? val.value : null;
    } finally {
      db.close();
    }
  }

  async function setMeta(key, value) {
    const db = await openDB();
    try {
      const tx = db.transaction('meta', 'readwrite');
      tx.objectStore('meta').put({ key, value });
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function ensureUserScope(username) {
    if (!username) return;
    const active = await getMeta('active_username');
    if (active && active !== username) {
      const db = await openDB();
      try {
        const tx = db.transaction(['entries', 'syncQueue', 'meta'], 'readwrite');
        tx.objectStore('entries').clear();
        tx.objectStore('syncQueue').clear();
        tx.objectStore('meta').put({ key: 'active_username', value: username });
        await new Promise((res, rej) => {
          tx.oncomplete = res;
          tx.onerror = () => rej(tx.error);
        });
      } finally {
        db.close();
      }
    } else if (!active) {
      await setMeta('active_username', username);
    }
  }

  async function getAllEntries() {
    const db = await openDB();
    try {
      const tx = db.transaction('entries', 'readonly');
      const items = await requestToPromise(tx.objectStore('entries').getAll());
      return (items || []).filter((item) => !item.is_deleted);
    } finally {
      db.close();
    }
  }

  async function putEntry(entry) {
    const db = await openDB();
    try {
      const tx = db.transaction('entries', 'readwrite');
      tx.objectStore('entries').put(entry);
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function deleteLocalEntry(clientUuid) {
    const db = await openDB();
    try {
      const tx = db.transaction('entries', 'readwrite');
      tx.objectStore('entries').delete(clientUuid);
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function replaceEntriesWithServerAndPending(serverEntries) {
    const pendingOps = await getPendingOps();
    const db = await openDB();
    try {
      const tx = db.transaction('entries', 'readwrite');
      const store = tx.objectStore('entries');
      store.clear();

      for (const entry of serverEntries) {
        if (!entry.is_deleted) {
          store.put(entry);
        }
      }

      // Re-apply any local unsynced operations so offline edits aren't overwritten
      for (const op of pendingOps) {
        if (op.action === 'delete') {
          store.delete(op.client_uuid);
        } else if (op.action === 'upsert' && op.payload) {
          store.put({
            client_uuid: op.client_uuid,
            ...op.payload,
            pending_sync: true,
          });
        }
      }

      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function enqueueOp(op) {
    const db = await openDB();
    try {
      const tx = db.transaction('syncQueue', 'readwrite');
      tx.objectStore('syncQueue').put(op);
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function getPendingOps() {
    const db = await openDB();
    try {
      const tx = db.transaction('syncQueue', 'readonly');
      const ops = await requestToPromise(tx.objectStore('syncQueue').getAll());
      return (ops || []).sort((a, b) => (a.queued_at || '').localeCompare(b.queued_at || ''));
    } finally {
      db.close();
    }
  }

  async function removeOps(opIds) {
    if (!opIds || !opIds.length) return;
    const db = await openDB();
    try {
      const tx = db.transaction('syncQueue', 'readwrite');
      const store = tx.objectStore('syncQueue');
      for (const id of opIds) {
        store.delete(id);
      }
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  async function clearAll() {
    const db = await openDB();
    try {
      const tx = db.transaction(['entries', 'syncQueue', 'meta'], 'readwrite');
      tx.objectStore('entries').clear();
      tx.objectStore('syncQueue').clear();
      tx.objectStore('meta').clear();
      await new Promise((res, rej) => {
        tx.oncomplete = res;
        tx.onerror = () => rej(tx.error);
      });
    } finally {
      db.close();
    }
  }

  global.MilkDB = {
    ensureUserScope,
    clearAll,
    getAllEntries,
    putEntry,
    deleteLocalEntry,
    replaceEntriesWithServerAndPending,
    enqueueOp,
    getPendingOps,
    removeOps,
    getMeta,
    setMeta,
    withStore,
  };
})(window);
