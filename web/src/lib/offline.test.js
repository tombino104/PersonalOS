import { describe, expect, it } from 'vitest';
import { memoryStore } from './kv.js';
import { clock, createOffline, logicalDay, offlineToday, queueable, storable } from './offline.js';

const REPORT = {
  day: '2026-12-10',
  status: 'open',
  editable: true,
  completed: false,
  completed_at: null,
  editable_until: '2026-12-12T03:00:00Z',
  reflection: null,
  completions: [
    { activity_id: 1, name: 'Walk', done: false },
    { activity_id: 2, name: 'Read', done: false },
  ],
};

function build(now = new Date('2026-12-10T20:00:00Z')) {
  const state = { now, changes: [] };
  const offline = createOffline({ store: memoryStore(), now: () => state.now, onChange: (value) => state.changes.push(value) });
  return { offline, state };
}

describe('the offline day', () => {
  it('follows the timezone and the cutoff of the settings', () => {
    expect(logicalDay(new Date('2026-12-10T20:00:00Z'), 'Europe/Rome', '04:00')).toBe('2026-12-10');
    expect(logicalDay(new Date('2026-12-10T22:30:00Z'), 'Europe/Rome', '04:00')).toBe('2026-12-10');
    expect(logicalDay(new Date('2026-12-11T02:59:00Z'), 'Europe/Rome', '04:00')).toBe('2026-12-10');
    expect(logicalDay(new Date('2026-12-11T03:00:00Z'), 'Europe/Rome', '04:00')).toBe('2026-12-11');
    expect(logicalDay(new Date('2026-12-11T03:00:00Z'), 'America/New_York', '04:00')).toBe('2026-12-10');
  });

  it('reads the clock in a timezone', () => {
    expect(clock(new Date('2026-12-10T19:05:00Z'), 'Europe/Rome')).toBe('20:05');
  });

  it('keeps the report closed until its time when it is locked', () => {
    const settings = { timezone: 'Europe/Rome', day_cutoff: '04:00', report_lock: true, report_time: '20:00' };
    const early = offlineToday(settings, { first_day: '2026-10-01' }, new Date('2026-12-10T18:30:00Z'));
    expect(early).toEqual({ day: '2026-12-10', report_opens_at: '20:00', first_day: '2026-10-01' });
    expect(offlineToday(settings, null, new Date('2026-12-10T19:30:00Z')).report_opens_at).toBeNull();
    expect(offlineToday({ ...settings, report_lock: false }, null, new Date('2026-12-10T10:00:00Z')).report_opens_at).toBeNull();
  });
});

describe('what is stored and what is queued', () => {
  it('never stores sensitive paths', () => {
    expect(storable('/reports/2026-12-10')).toBe(true);
    expect(storable('/auth/me')).toBe(true);
    for (const path of ['/auth/status', '/backups', '/export', '/tokens?plugin=health', '/push', '/profile/photo']) {
      expect(storable(path), path).toBe(false);
    }
  });

  it('queues only the questionnaire writes, and plugin writes that opt in', () => {
    expect(queueable('PUT', '/reports/2026-12-10/completions/4')).toBe(true);
    expect(queueable('PUT', '/reports/2026-12-10/reflection')).toBe(true);
    expect(queueable('POST', '/reports/2026-12-10/complete')).toBe(true);
    expect(queueable('POST', '/reports')).toBe(false);
    expect(queueable('POST', '/reports/2026-12-10/sync')).toBe(false);
    expect(queueable('PATCH', '/settings')).toBe(false);
    expect(queueable('PUT', '/plugins/mood/entries/2026-12-10')).toBe(false);
    expect(queueable('PUT', '/plugins/mood/entries/2026-12-10', { queue: true })).toBe(true);
    expect(queueable('POST', '/plugins/journal/entries', { queue: true })).toBe(false);
  });
});

describe('the stored copy', () => {
  it('returns what was stored and nothing for the rest', async () => {
    const { offline } = build();
    await offline.remember('/settings', { theme: 'dark' });
    expect(await offline.recall('/settings')).toEqual({ theme: 'dark' });
    expect(await offline.recall('/areas')).toBeUndefined();
  });

  it('shows a report as closed once its edit window has passed', async () => {
    const { offline, state } = build();
    await offline.remember('/reports/2026-12-10', REPORT);
    expect((await offline.recall('/reports/2026-12-10')).editable).toBe(true);
    state.now = new Date('2026-12-12T03:00:01Z');
    const late = await offline.recall('/reports/2026-12-10');
    expect([late.editable, late.status]).toEqual([false, 'closed']);
  });

  it('keeps only the most recent entries', async () => {
    const { offline } = build();
    for (let index = 0; index < 440; index += 1) await offline.remember(`/scores?n=${index}`, { index });
    expect(await offline.recall('/scores?n=0')).toBeUndefined();
    expect(await offline.recall('/scores?n=439')).toEqual({ index: 439 });
  });

  it('forgets reads but keeps the queue, or forgets everything', async () => {
    const { offline } = build();
    await offline.remember('/settings', {});
    await offline.enqueue('PUT', '/reports/2026-12-10/reflection', { text: 'a' });
    await offline.clearReads();
    expect(await offline.recall('/settings')).toBeUndefined();
    expect((await offline.pending()).pending).toBe(1);
    await offline.clear();
    expect((await offline.pending()).pending).toBe(0);
  });
});

describe('changes made offline', () => {
  it('are applied to the stored report right away', async () => {
    const { offline } = build();
    await offline.remember('/reports/2026-12-10', REPORT);
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/2', { done: true });
    await offline.enqueue('PUT', '/reports/2026-12-10/reflection', { text: 'quiet day' });
    let report = await offline.recall('/reports/2026-12-10');
    expect(report.completions.map((item) => item.done)).toEqual([false, true]);
    expect(report.reflection).toBe('quiet day');
    expect(report.completed).toBe(false);
    await offline.enqueue('POST', '/reports/2026-12-10/complete');
    report = await offline.recall('/reports/2026-12-10');
    expect(report.completed).toBe(true);
  });

  it('keep only the last value of the same change, in order', async () => {
    const { offline } = build();
    const path = '/reports/2026-12-10/completions/1';
    await offline.enqueue('PUT', path, { done: true });
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/2', { done: true });
    await offline.enqueue('PUT', path, { done: false });
    const sent = [];
    await offline.flush(async (op) => (sent.push([op.path, op.body]), 'ok'));
    expect(sent).toEqual([
      ['/reports/2026-12-10/completions/2', { done: true }],
      [path, { done: false }],
    ]);
  });

  it('can echo a plugin write into the stored read of the same path', async () => {
    const { offline } = build();
    await offline.remember('/plugins/mood/entries/2026-12-10', { value: null, note: null });
    await offline.enqueue('PUT', '/plugins/mood/entries/2026-12-10', { value: 4, note: 'calm' }, { queue: true, echo: true });
    expect(await offline.recall('/plugins/mood/entries/2026-12-10')).toEqual({ value: 4, note: 'calm' });
  });

  it('are sent oldest first and removed once sent', async () => {
    const { offline, state } = build();
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/1', { done: true });
    await offline.enqueue('POST', '/reports/2026-12-10/complete');
    const result = await offline.flush(async () => 'ok');
    expect(result).toEqual({ sent: 2, left: 0, stopped: false });
    expect(state.changes.at(-1)).toEqual({ pending: 0, failed: 0 });
  });

  it('wait for the connection and keep their place', async () => {
    const { offline } = build();
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/1', { done: true });
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/2', { done: true });
    let calls = 0;
    const result = await offline.flush(async () => ((calls += 1), 'offline'));
    expect(result).toEqual({ sent: 0, left: 2, stopped: true });
    expect(calls).toBe(1);
    expect((await offline.pending()).pending).toBe(2);
  });

  it('are dropped and counted when the server refuses them', async () => {
    const { offline } = build();
    await offline.enqueue('PUT', '/reports/2026-12-08/completions/1', { done: true });
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/1', { done: true });
    const outcomes = ['rejected', 'ok'];
    const result = await offline.flush(async () => outcomes.shift());
    expect(result).toEqual({ sent: 1, left: 0, stopped: false });
    expect(await offline.pending()).toEqual({ pending: 0, failed: 1 });
    await offline.dismissFailed();
    expect(await offline.pending()).toEqual({ pending: 0, failed: 0 });
  });

  it('stay queued when the login has expired', async () => {
    const { offline } = build();
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/1', { done: true });
    const result = await offline.flush(async () => 'unauthorized');
    expect(result.stopped).toBe(true);
    expect((await offline.pending()).pending).toBe(1);
  });

  it('survive a restart of the page', async () => {
    const store = memoryStore();
    const first = createOffline({ store });
    await first.enqueue('PUT', '/reports/2026-12-10/reflection', { text: 'kept' });
    const second = createOffline({ store });
    const sent = [];
    await second.flush(async (op) => (sent.push(op.body), 'ok'));
    expect(sent).toEqual([{ text: 'kept' }]);
  });

  it('are never sent twice by two flushes at once', async () => {
    const { offline } = build();
    await offline.enqueue('PUT', '/reports/2026-12-10/completions/1', { done: true });
    let calls = 0;
    const send = async () => ((calls += 1), 'ok');
    await Promise.all([offline.flush(send), offline.flush(send)]);
    expect(calls).toBe(1);
  });
});
