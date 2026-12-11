const CACHE = 'personal-os-shell-v1';
const SHELL = new URL('./', self.location).href;

const APP_FILE = /\/assets\/|\.(?:png|svg|webmanifest)$/;

async function keep(cache, url) {
  try {
    await cache.add(url);
    return true;
  } catch {
    return false;
  }
}

async function precache() {
  try {
    const cache = await caches.open(CACHE);
    const page = await fetch(SHELL, { cache: 'reload' });
    if (!page.ok) return;
    const html = await page.clone().text();
    await cache.put(SHELL, page);
    const wanted = new Set();
    for (const [, link] of html.matchAll(/(?:src|href)="([^"]+)"/g)) {
      const url = new URL(link, SHELL);
      if (url.origin === self.location.origin && APP_FILE.test(url.pathname)) wanted.add(url.href);
    }
    for (const url of wanted) {
      if (!(await keep(cache, url)) || !url.endsWith('.css')) continue;
      const styles = await (await cache.match(url)).text();
      for (const [, file] of styles.matchAll(/url\(([^)]+)\)/g)) {
        const font = new URL(file.replace(/['"]/g, ''), url);
        if (font.origin === self.location.origin) await keep(cache, font.href);
      }
    }
  } catch {
  }
}

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(precache());
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) {
        if (key !== CACHE) await caches.delete(key);
      }
      await self.clients.claim();
    })(),
  );
});

const TEXT_KEY = new URL('reminder-text.json', self.location).href;
const QUOTES_KEY = new URL('quotes.json', self.location).href;
const ICON = new URL('icon-192.png', self.location).href;

function quoteIndex(date, count) {
  const days = Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000);
  return ((days % count) + count) % count;
}

async function cached(key) {
  try {
    const hit = await (await caches.open(CACHE)).match(key);
    return hit ? await hit.json() : null;
  } catch {
    return null;
  }
}

async function showReminder() {
  const text = (await cached(TEXT_KEY)) ?? {
    title: 'Evening check-in',
    body: 'A quiet moment to tick what you did today.',
  };
  await self.registration.showNotification(text.title, {
    body: text.body,
    icon: ICON,
    badge: ICON,
    tag: 'evening-reminder',
    data: { path: 'questionnaire' },
  });
}

async function showQuote() {
  const stored = await cached(QUOTES_KEY);
  const title = stored?.title ?? 'Quote of the day';
  let body = 'Open Personal OS to read it.';
  if (Array.isArray(stored?.quotes) && stored.quotes.length > 0) {
    const [author, text] = stored.quotes[quoteIndex(new Date(), stored.quotes.length)];
    body = `«${text}»\n${author}`;
  }
  await self.registration.showNotification(title, {
    body,
    icon: ICON,
    badge: ICON,
    tag: 'quote-of-the-day',
    data: { path: '' },
  });
}

self.addEventListener('push', (event) => {
  let kind = 'reminder';
  try {
    kind = event.data?.json()?.kind ?? 'reminder';
  } catch {
  }
  event.waitUntil(kind === 'quote' ? showQuote() : showReminder());
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const target = new URL(event.notification.data?.path ?? 'questionnaire', self.registration.scope).href;
  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
      for (const page of windows) {
        await page.focus();
        try {
          await page.navigate(target);
        } catch {
        }
        return;
      }
      await self.clients.openWindow(target);
    })(),
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.includes('/assets/')) {
    event.respondWith(
      (async () => {
        const cache = await caches.open(CACHE);
        const hit = await cache.match(request);
        if (hit) return hit;
        const response = await fetch(request);
        if (response.ok) cache.put(request, response.clone());
        return response;
      })(),
    );
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(
      (async () => {
        const cache = await caches.open(CACHE);
        try {
          const response = await fetch(request);
          if (response.ok) cache.put(SHELL, response.clone());
          else if (response.status >= 502) return (await cache.match(SHELL)) ?? response;
          return response;
        } catch {
          return (await cache.match(SHELL)) ?? Response.error();
        }
      })(),
    );
  }
});
