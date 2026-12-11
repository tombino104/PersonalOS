import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { notificationQuotes } from './notify.js';
import { QUOTES, quoteFor } from './quotes.js';

const worker = readFileSync(new URL('../../../public/sw.js', import.meta.url), 'utf8');
const quoteIndex = new Function(`${worker.match(/function quoteIndex[\s\S]*?\n}\n/)[0]}; return quoteIndex;`)();

describe('quote notifications', () => {
  it('lists the quotes in the chosen language', () => {
    expect(notificationQuotes('en')[0]).toEqual([QUOTES[0][0], QUOTES[0][1]]);
    expect(notificationQuotes('it')[0]).toEqual([QUOTES[0][0], QUOTES[0][2]]);
    expect(notificationQuotes('it')).toHaveLength(QUOTES.length);
  });

  it('is picked by the service worker with the same rule as the Home card', () => {
    for (const [year, month, day] of [[2026, 0, 1], [2026, 9, 21], [2026, 11, 31], [2027, 2, 28]]) {
      const iso = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      expect(quoteIndex(new Date(year, month, day, 8, 30), QUOTES.length)).toBe(quoteFor(iso));
    }
  });
});
