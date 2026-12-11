import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const REPORT = {
  day: '2026-12-10',
  status: 'open',
  editable: true,
  completed: false,
  completed_at: null,
  editable_until: '2999-01-01T00:00:00Z',
  reflection: null,
  completions: [{ activity_id: 1, name: 'Walk', done: false }],
};
const SETTINGS = { timezone: 'UTC', day_cutoff: '04:00', report_lock: false, report_time: '20:00' };

function reply(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }));
}

let online;
let calls;
let routes;

async function load() {
  vi.resetModules();
  const api = await import('./api.js');
  const connection = await import('./connection.svelte.js');
  return { ...api, connection: connection.connection };
}

beforeEach(() => {
  online = true;
  calls = [];
  routes = {
    'GET /settings': () => reply(SETTINGS),
    'GET /today': () => reply({ day: '2026-12-09', report_opens_at: null, first_day: '2026-10-01' }),
    'POST /reports': () => reply(REPORT),
    'POST /reports/2026-12-10/sync': () => reply(REPORT),
    'PUT /reports/2026-12-10/completions/1': () => reply({ activity_id: 1, done: true }),
    'POST /reports/2026-12-10/complete': () => reply({ ...REPORT, completed: true }),
  };
  vi.stubGlobal('fetch', (url, init = {}) => {
    const path = String(url).replace('/api/v1', '');
    const key = `${init.method ?? 'GET'} ${path.split('?')[0]}`;
    calls.push(key);
    if (!online) return Promise.reject(new TypeError('Failed to fetch'));
    return routes[key] ? routes[key]() : reply({ error: { code: 'not_found', message: 'no' } }, 404);
  });
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-12-10T21:00:00Z'));
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const settle = () => new Promise((resolve) => setTimeout(resolve, 5));

describe('reading without a connection', () => {
  it('serves what was read before', async () => {
    const { api } = await load();
    const first = await api.settings();
    await settle();
    online = false;
    expect(await api.settings()).toEqual(first);
  });

  it('fails when there is nothing stored', async () => {
    const { api } = await load();
    online = false;
    await expect(api.settings()).rejects.toThrow('Failed to fetch');
  });

  it('works out today from the settings, not from the old answer', async () => {
    const { api } = await load();
    await api.settings();
    await api.today();
    await settle();
    online = false;
    expect(await api.today()).toEqual({ day: '2026-12-10', report_opens_at: null, first_day: '2026-10-01' });
  });

  it('opens a report that was opened before', async () => {
    const { api } = await load();
    await api.openReport('2026-12-10');
    await settle();
    online = false;
    expect((await api.openReport('2026-12-10')).completions).toHaveLength(1);
    expect((await api.syncReport('2026-12-10')).day).toBe('2026-12-10');
    await expect(api.openReport('2026-12-09')).rejects.toThrow();
  });

  it('treats a down gateway like a lost connection', async () => {
    const { api, connection } = await load();
    await api.settings();
    await settle();
    routes['GET /settings'] = () => reply({}, 502);
    expect(await api.settings()).toEqual(SETTINGS);
    expect(connection.offline).toBe(true);
  });

  it('does not hide a real error from the server', async () => {
    const { api } = await load();
    await api.settings();
    await settle();
    routes['GET /settings'] = () => reply({ error: { code: 'boom', message: 'boom' } }, 500);
    await expect(api.settings()).rejects.toMatchObject({ status: 500 });
  });
});

describe('writing without a connection', () => {
  it('keeps the questionnaire changes and sends them when the connection is back', async () => {
    const { api, connection, flushOutbox } = await load();
    await api.openReport('2026-12-10');
    await settle();
    online = false;
    expect(await api.setCompletion('2026-12-10', 1, true)).toEqual({ queued: true });
    expect(await api.setReflection('2026-12-10', 'ok')).toEqual({ queued: true });
    await api.completeReport('2026-12-10');
    expect(connection.pending).toBe(3);
    expect(connection.offline).toBe(true);
    const shown = await api.openReport('2026-12-10');
    expect(shown.completions[0].done).toBe(true);
    expect(shown.reflection).toBe('ok');

    online = true;
    calls.length = 0;
    routes['PUT /reports/2026-12-10/reflection'] = () => reply({ reflection: 'ok' });
    await flushOutbox();
    expect(calls).toEqual([
      'PUT /reports/2026-12-10/completions/1',
      'PUT /reports/2026-12-10/reflection',
      'POST /reports/2026-12-10/complete',
    ]);
    expect(connection.pending).toBe(0);
    expect(connection.offline).toBe(false);
  });

  it('puts a new change behind the waiting ones', async () => {
    const { api, connection } = await load();
    await api.openReport('2026-12-10');
    await settle();
    online = false;
    await api.setCompletion('2026-12-10', 1, true);
    online = true;
    calls.length = 0;
    expect(await api.setCompletion('2026-12-10', 1, false)).toEqual({ queued: true });
    await settle();
    expect(calls.filter((call) => call.startsWith('PUT'))).toEqual(['PUT /reports/2026-12-10/completions/1']);
    expect(connection.pending).toBe(0);
  });

  it('does not queue what cannot wait', async () => {
    const { api } = await load();
    online = false;
    await expect(api.updateSettings({ theme: 'dark' })).rejects.toThrow('Failed to fetch');
    await expect(api.login('a', 'b')).rejects.toThrow('Failed to fetch');
  });

  it('lets a plugin queue an idempotent write', async () => {
    const { pluginRequest, connection } = await load();
    online = false;
    const result = await pluginRequest('mood', 'PUT', '/entries/2026-12-10', { value: 3, note: null }, { queue: true, echo: true });
    expect(result).toEqual({ queued: true });
    expect(connection.pending).toBe(1);
    expect(await pluginRequest('mood', 'GET', '/entries/2026-12-10')).toEqual({ value: 3, note: null });
  });

  it('reports a change the server refuses once the connection is back', async () => {
    const { api, connection, flushOutbox } = await load();
    online = false;
    await api.setCompletion('2026-12-10', 1, true);
    online = true;
    routes['PUT /reports/2026-12-10/completions/1'] = () => reply({ error: { code: 'report_closed', message: 'closed' } }, 409);
    await flushOutbox();
    expect([connection.pending, connection.failed]).toEqual([0, 1]);
  });

  it('forgets everything on sign out', async () => {
    const { api, connection, forgetOffline } = await load();
    await api.settings();
    await settle();
    online = false;
    await api.setCompletion('2026-12-10', 1, true);
    await forgetOffline();
    expect(connection.pending).toBe(0);
    await expect(api.settings()).rejects.toThrow();
  });
});
