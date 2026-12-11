const DATABASE = 'personal-os-offline';
const STORE = 'kv';

export function memoryStore() {
  const map = new Map();
  return {
    async get(key) {
      return map.has(key) ? structuredClone(map.get(key)) : undefined;
    },
    async set(key, value) {
      map.set(key, structuredClone(value));
    },
    async remove(key) {
      map.delete(key);
    },
    async entries() {
      return [...map.entries()].map(([key, value]) => [key, structuredClone(value)]);
    },
    async clear() {
      map.clear();
    },
  };
}

function request(operation) {
  return new Promise((resolve, reject) => {
    operation.onsuccess = () => resolve(operation.result);
    operation.onerror = () => reject(operation.error);
  });
}

export function idbStore() {
  let opening = null;

  function open() {
    opening ??= new Promise((resolve, reject) => {
      const opened = indexedDB.open(DATABASE, 1);
      opened.onupgradeneeded = () => opened.result.createObjectStore(STORE);
      opened.onsuccess = () => resolve(opened.result);
      opened.onerror = () => reject(opened.error);
    });
    return opening;
  }

  async function run(mode, action) {
    const database = await open();
    return request(action(database.transaction(STORE, mode).objectStore(STORE)));
  }

  return {
    get: (key) => run('readonly', (store) => store.get(key)),
    set: (key, value) => run('readwrite', (store) => store.put(value, key)),
    remove: (key) => run('readwrite', (store) => store.delete(key)),
    async entries() {
      const keys = await run('readonly', (store) => store.getAllKeys());
      const values = await run('readonly', (store) => store.getAll());
      return keys.map((key, index) => [key, values[index]]);
    },
    clear: () => run('readwrite', (store) => store.clear()),
  };
}

export function defaultStore() {
  try {
    if (typeof indexedDB !== 'undefined') return idbStore();
  } catch {
  }
  return memoryStore();
}
