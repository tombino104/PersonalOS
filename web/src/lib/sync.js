import { api, flushOutbox, loadOutbox } from './api.js';
import { connection } from './connection.svelte.js';

const INTERVAL = 30000;
const PREFETCH_EVERY = 60 * 60 * 1000;
let started = false;
let lastPrefetch = 0;

export async function prefetchToday() {
  if (connection.offline || Date.now() - lastPrefetch < PREFETCH_EVERY) return;
  lastPrefetch = Date.now();
  try {
    const info = await api.today();
    if (info.report_opens_at) return;
    const report = await api.openReport(info.day);
    if (report.editable && !report.queued) await api.syncReport(info.day);
  } catch {
    lastPrefetch = 0;
  }
}

async function check() {
  if (connection.offline) {
    try {
      await api.info();
    } catch {
    }
  }
  if (connection.pending > 0) await flushOutbox();
}

export function startSync() {
  if (started || (typeof __DEMO__ !== 'undefined' && __DEMO__)) return;
  started = true;
  loadOutbox().then(flushOutbox);
  window.addEventListener('online', () => {
    check().then(prefetchToday);
  });
  window.addEventListener('offline', () => {
    connection.offline = true;
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') check().then(prefetchToday);
  });
  setInterval(check, INTERVAL);
}
