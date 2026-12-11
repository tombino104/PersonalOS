import { defaultStore } from './kv.js';

export const OUTBOX = 'outbox';
export const FAILED = 'failed';
export const MAX_ENTRIES = 400;
export const NEVER_STORED = [/^\/auth\/status/, /^\/backups/, /^\/export/, /^\/tokens/, /^\/push/, /^\/profile\/photo/];

const READ = 'read:';
const PRUNE_EVERY = 25;
const REPORT = /^\/reports\/(\d{4}-\d{2}-\d{2})(?:\/(completions\/(\d+)|reflection|complete))?$/;

export function storable(path) {
  return !NEVER_STORED.some((pattern) => pattern.test(path));
}

export function isReportSnapshot(method, path) {
  return (method === 'POST' && path === '/reports') || (method === 'POST' && /^\/reports\/[\d-]+\/(sync|complete)$/.test(path));
}

export function queueable(method, path, options = {}) {
  if (options.queue) return method === 'PUT' || method === 'DELETE';
  const match = path.match(REPORT);
  if (!match || !match[2]) return false;
  if (match[2] === 'complete') return method === 'POST';
  return method === 'PUT';
}

export function gatewayDown(status) {
  return status === 502 || status === 503 || status === 504;
}

function datePart(parts, type) {
  return Number(parts.find((part) => part.type === type)?.value);
}

export function logicalDay(now, timezone, cutoff) {
  const [hours, minutes] = cutoff.split(':').map(Number);
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(now);
  const local = Date.UTC(datePart(parts, 'year'), datePart(parts, 'month') - 1, datePart(parts, 'day'), datePart(parts, 'hour'), datePart(parts, 'minute'));
  return new Date(local - (hours * 60 + minutes) * 60000).toISOString().slice(0, 10);
}

export function clock(now, timezone) {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: timezone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(now);
  return `${String(datePart(parts, 'hour')).padStart(2, '0')}:${String(datePart(parts, 'minute')).padStart(2, '0')}`;
}

export function offlineToday(settings, remembered, now = new Date()) {
  const day = logicalDay(now, settings.timezone, settings.day_cutoff);
  const locked = settings.report_lock && clock(now, settings.timezone) < settings.report_time;
  return { day, report_opens_at: locked ? settings.report_time : null, first_day: remembered?.first_day ?? null };
}

function patchReport(report, op) {
  const match = op.path.match(REPORT);
  const part = match?.[2];
  if (!report || !part) return report;
  if (part === 'reflection') return { ...report, reflection: op.body?.text ?? null };
  if (part === 'complete') return { ...report, completed: true, completed_at: report.completed_at ?? new Date().toISOString() };
  const activity = Number(match[3]);
  return {
    ...report,
    completions: report.completions.map((item) => (item.activity_id === activity ? { ...item, done: Boolean(op.body?.done) } : item)),
  };
}

function stillEditable(report, now) {
  if (!report?.editable) return report;
  const until = Date.parse(report.editable_until ?? '');
  return Number.isFinite(until) && now >= until ? { ...report, editable: false, status: 'closed' } : report;
}

export function createOffline({ store = defaultStore(), now = () => new Date(), onChange = () => {} } = {}) {
  let queue = null;
  let failed = null;
  let flushing = null;
  let writes = 0;
  let counter = 0;

  async function load() {
    queue ??= (await store.get(OUTBOX)) ?? [];
    failed ??= (await store.get(FAILED)) ?? 0;
  }

  async function save() {
    await store.set(OUTBOX, queue.map(({ sending, ...op }) => op));
    await store.set(FAILED, failed);
    onChange({ pending: queue.length, failed });
  }

  async function prune() {
    const all = (await store.entries()).filter(([key]) => key.startsWith(READ));
    if (all.length <= MAX_ENTRIES) return;
    all.sort((a, b) => (a[1].at ?? 0) - (b[1].at ?? 0));
    for (const [key] of all.slice(0, all.length - MAX_ENTRIES)) await store.remove(key);
  }

  async function remember(path, data) {
    await store.set(READ + path, { at: now().getTime(), data });
    writes += 1;
    if (writes % PRUNE_EVERY === 0) await prune();
  }

  async function recall(path) {
    const hit = await store.get(READ + path);
    if (!hit) return undefined;
    const match = path.match(REPORT);
    return match && !match[2] ? stillEditable(hit.data, now().getTime()) : hit.data;
  }

  async function today() {
    const settings = await recall('/settings');
    if (!settings) return undefined;
    return offlineToday(settings, await recall('/today'), now());
  }

  async function applyToStored(op) {
    const match = op.path.match(REPORT);
    if (match?.[2]) {
      const key = `/reports/${match[1]}`;
      const report = await recall(key);
      if (report) await remember(key, patchReport(report, op));
      return;
    }
    if (op.echo && op.body) {
      const previous = (await recall(op.path)) ?? {};
      await remember(op.path, { ...previous, ...op.body });
    }
  }

  async function enqueue(method, path, body, options = {}) {
    await load();
    const key = `${method} ${path}`;
    queue = queue.filter((item) => item.sending || item.key !== key);
    counter += 1;
    const op = { id: `${now().getTime()}-${counter}`, method, path, body, key, echo: Boolean(options.echo) };
    queue.push(op);
    await applyToStored(op);
    await save();
    return op;
  }

  async function pending() {
    await load();
    return { pending: queue.length, failed };
  }

  async function dismissFailed() {
    await load();
    failed = 0;
    await save();
  }

  async function flush(send) {
    flushing ??= (async () => {
      await load();
      let sent = 0;
      let stopped = false;
      while (queue.length > 0 && !stopped) {
        const op = queue[0];
        op.sending = true;
        const outcome = await send(op);
        op.sending = false;
        if (outcome === 'offline' || outcome === 'unauthorized') {
          stopped = true;
        } else {
          queue.shift();
          if (outcome === 'ok') sent += 1;
          else failed += 1;
          await save();
        }
      }
      return { sent, left: queue.length, stopped };
    })().finally(() => {
      flushing = null;
    });
    return flushing;
  }

  async function clearReads() {
    for (const [key] of await store.entries()) if (key.startsWith(READ)) await store.remove(key);
  }

  async function clear() {
    queue = [];
    failed = 0;
    await store.clear();
    onChange({ pending: 0, failed: 0 });
  }

  return { remember, recall, today, enqueue, pending, dismissFailed, flush, clearReads, clear };
}

export const offline = createOffline();
