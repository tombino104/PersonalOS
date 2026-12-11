import { writeCache } from '$core/lib/reminder.js';
import { QUOTES } from './quotes.js';

export const QUOTES_FILE = 'quotes.json';

export function notificationQuotes(lang) {
  return QUOTES.map((quote) => [quote[0], lang === 'it' ? quote[2] : quote[1]]);
}

export function syncQuotes(title, lang) {
  return writeCache(QUOTES_FILE, { title, quotes: notificationQuotes(lang) });
}
