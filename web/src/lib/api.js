import { connection, setOffline, setOutbox } from './connection.svelte.js';
import { createOffline, gatewayDown, isReportSnapshot, queueable, storable } from './offline.js';

const enabled = typeof __DEMO__ === 'undefined' || !__DEMO__;
const offline = createOffline({ onChange: setOutbox });
const TIMEOUT = 20000;

export class ApiError extends Error {
  constructor(status, code, message, retryAfter = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
  }
}

let onUnauthorized = () => {};

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

async function request(method, path, body, options) {
  return send(
    method,
    path,
    {
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    },
    { json: body, options },
  );
}

function upload(method, path, file, type) {
  return send(method, path, { headers: { 'Content-Type': type }, body: file }, { upload: true });
}

function signal(meta) {
  return !meta.upload && typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function'
    ? AbortSignal.timeout(TIMEOUT)
    : undefined;
}

function reportDay(method, path, meta) {
  return path === '/reports' ? `/reports/${meta.json?.day}` : path.replace(/\/(sync|complete)$/, '');
}

async function unreachable(method, path, meta, error) {
  setOffline(true);
  if (method === 'GET') {
    const hit = path === '/today' ? await offline.today() : await offline.recall(path);
    if (hit !== undefined) return hit;
    throw error;
  }
  if (isReportSnapshot(method, path)) {
    const hit = await offline.recall(reportDay(method, path, meta));
    if (hit !== undefined && !path.endsWith('/complete')) return hit;
  }
  if (queueable(method, path, meta.options)) {
    await offline.enqueue(method, path, meta.json, meta.options);
    return { queued: true };
  }
  throw error;
}

async function send(method, path, { headers, body }, meta = {}) {
  if (!enabled) return exchange(method, path, { headers, body }, meta);
  if (connection.pending > 0 && path.startsWith('/reports') && !queueable(method, path, meta.options)) await flushOutbox();
  if (method !== 'GET' && queueable(method, path, meta.options) && (await offline.pending()).pending > 0) {
    await offline.enqueue(method, path, meta.json, meta.options);
    flushOutbox();
    return { queued: true };
  }
  try {
    const data = await exchange(method, path, { headers, body }, meta);
    setOffline(false);
    if (method === 'GET' && storable(path)) offline.remember(path, data).catch(() => {});
    else if (isReportSnapshot(method, path)) offline.remember(reportDay(method, path, meta), data).catch(() => {});
    if (connection.pending > 0) flushOutbox();
    return data;
  } catch (error) {
    if (error instanceof ApiError && !gatewayDown(error.status)) throw error;
    return unreachable(method, path, meta, error);
  }
}

async function exchange(method, path, { headers, body }, meta) {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    body,
    credentials: 'same-origin',
    signal: signal(meta),
  });
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = data?.error ?? {};
    if (response.status === 401 && error.code === 'unauthorized') {
      if (enabled) offline.clearReads().catch(() => {});
      onUnauthorized();
    }
    const retryAfter = Number(response.headers.get('Retry-After')) || null;
    throw new ApiError(response.status, error.code ?? 'error', error.message ?? response.statusText, retryAfter);
  }
  return data;
}

async function sendQueued(op) {
  try {
    const response = await fetch(`/api/v1${op.path}`, {
      method: op.method,
      headers: op.body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: op.body === undefined ? undefined : JSON.stringify(op.body),
      credentials: 'same-origin',
      signal: signal({}),
    });
    if (gatewayDown(response.status)) return 'offline';
    if (response.status === 401) return 'unauthorized';
    return response.ok ? 'ok' : 'rejected';
  } catch {
    return 'offline';
  }
}

let inflight = null;

async function runFlush() {
  connection.syncing = true;
  try {
    const result = await offline.flush(sendQueued);
    setOffline(result.stopped);
    if (result.sent > 0) connection.synced += 1;
  } finally {
    connection.syncing = false;
  }
}

export function flushOutbox() {
  if (!enabled) return Promise.resolve();
  inflight ??= runFlush().finally(() => {
    inflight = null;
  });
  return inflight;
}

export async function loadOutbox() {
  if (enabled) setOutbox(await offline.pending());
}

export function dismissFailed() {
  return offline.dismissFailed();
}

export async function forgetOffline() {
  if (enabled) await offline.clear();
}

export function pluginRequest(pluginId, method, path, body, options) {
  return request(method, `/plugins/${pluginId}${path}`, body, options);
}

const query = (params) => new URLSearchParams(params).toString();
const range = (from, to) => `?${query({ from, to })}`;

async function download(path) {
  const response = await fetch(`/api/v1${path}`, { credentials: 'same-origin' });
  if (!response.ok) {
    let error = {};
    try {
      error = (await response.json()).error ?? {};
    } catch {
    }
    throw new ApiError(response.status, error.code ?? 'error', error.message ?? response.statusText);
  }
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const name = disposition.match(/filename="([^"]+)"/)?.[1] ?? 'personal-os-export.zip';
  return { blob: await response.blob(), name };
}

export const api = {
  info: () => request('GET', '/info'),
  me: () => request('GET', '/auth/me'),
  authStatus: () => request('GET', '/auth/status'),
  setup: (code, name, password) => request('POST', '/auth/setup', { code, name, password }),
  reset: (code) => request('POST', '/auth/reset', { code }),
  login: (name, password) => request('POST', '/auth/login', { name, password }),
  logout: () => request('POST', '/auth/logout'),
  changePassword: (current_password, new_password) =>
    request('POST', '/auth/password', { current_password, new_password }),

  settings: () => request('GET', '/settings'),
  updateSettings: (body) => request('PATCH', '/settings', body),
  pushStatus: () => request('GET', '/push'),
  pushSubscribe: (endpoint, keys) => request('POST', '/push/subscriptions', keys ? { endpoint, keys } : { endpoint }),
  pushUnsubscribe: (endpoint) => request('POST', '/push/subscriptions/remove', { endpoint }),
  pushTest: (kind, delay) => request('POST', '/push/test', kind || delay ? { kind: kind ?? 'reminder', delay: delay ?? 0 } : undefined),
  tokens: (plugin) => request('GET', `/tokens?plugin=${encodeURIComponent(plugin)}`),
  createToken: (name, plugin) => request('POST', '/tokens', { name, plugin }),
  revokeToken: (id) => request('DELETE', `/tokens/${id}`),
  exportData: () => download('/export'),
  backups: () => request('GET', '/backups'),
  createBackup: () => request('POST', '/backups'),
  backupUrl: (name) => `/api/v1/backups/${name}`,
  restoreStored: (name) => request('POST', `/backups/${name}/restore?confirm=restore`),
  restoreUpload: (file) => upload('POST', '/backups/restore?confirm=restore', file, 'application/zip'),
  profile: () => request('GET', '/profile'),
  updateProfile: (body) => request('PUT', '/profile', body),
  uploadPhoto: (blob) => upload('PUT', '/profile/photo', blob, blob.type || 'image/jpeg'),
  removePhoto: () => request('DELETE', '/profile/photo'),
  photoUrl: (version) => `/api/v1/profile/photo?v=${encodeURIComponent(version ?? '')}`,
  today: () => request('GET', '/today'),
  review: (weekStart) => request('GET', `/reviews/${weekStart}`),
  recap: (period) => request('GET', `/recaps/${period}`),
  saveReviewNote: (weekStart, text) => request('PUT', `/reviews/${weekStart}/note`, { text }),
  areas: () => request('GET', '/areas'),

  activities: (includeArchived = false) =>
    request('GET', `/activities?${query({ include_archived: includeArchived })}`),
  createActivity: (activity) => request('POST', '/activities', activity),
  updateActivity: (id, changes) => request('PATCH', `/activities/${id}`, changes),
  deleteActivity: (id) => request('DELETE', `/activities/${id}`),

  openReport: (day) => request('POST', '/reports', { day }),
  getReport: (day) => request('GET', `/reports/${day}`),
  listReports: (from, to) => request('GET', `/reports${range(from, to)}`),
  setCompletion: (day, activityId, done) =>
    request('PUT', `/reports/${day}/completions/${activityId}`, { done }),
  setReflection: (day, text) => request('PUT', `/reports/${day}/reflection`, { text }),
  syncReport: (day) => request('POST', `/reports/${day}/sync`),
  completeReport: (day) => request('POST', `/reports/${day}/complete`),

  plugins: () => request('GET', '/plugins'),
  activatePlugin: (id) => request('POST', `/plugins/${id}/activate`, { accept_permissions: true }),
  deactivatePlugin: (id) => request('POST', `/plugins/${id}/deactivate`),
  removePluginData: (id, confirm) => request('POST', `/plugins/${id}/remove-data`, { confirm }),

  scores: (from, to) => request('GET', `/scores${range(from, to)}`),
  areaStats: (from, to) => request('GET', `/stats/areas${range(from, to)}`),
  activityStats: (from, to) => request('GET', `/stats/activities${range(from, to)}`),
};
