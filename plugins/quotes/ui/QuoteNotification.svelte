<script>
  import { onMount } from 'svelte';
  import { api } from '$core/lib/api.js';
  import { i18n, t } from '$core/lib/i18n.svelte.js';
  import { blocker, currentSubscription, refreshSubscription, subscribeDevice, supported } from '$core/lib/reminder.js';
  import { syncQuotes } from './notify.js';

  const available = supported();
  const blocked = blocker();
  let on = $state(false);
  let at = $state('08:00');
  let busy = $state(false);
  let failure = $state('');
  let message = $state('');

  const title = () => t('plugin.quotes.title');

  onMount(async () => {
    let enabled = false;
    try {
      const current = await api.settings();
      enabled = current.quote_enabled;
      at = current.quote_time;
    } catch {
    }
    if (!available) return;
    const subscription = await currentSubscription();
    on = enabled && Boolean(subscription);
    if (subscription) refreshSubscription(subscription);
    if (on) syncQuotes(title(), i18n.lang);
  });

  async function toggle() {
    busy = true;
    failure = '';
    try {
      if (on) {
        await api.updateSettings({ quote_enabled: false });
        on = false;
      } else if (await subscribeDevice()) {
        await api.updateSettings({ quote_enabled: true });
        await syncQuotes(title(), i18n.lang);
        on = true;
        await test();
      } else {
        failure = t('reminder.denied');
      }
    } catch {
      failure = t('error.generic');
    }
    busy = false;
  }

  async function testLater() {
    failure = '';
    message = '';
    try {
      const { scheduled } = await api.pushTest('quote', 10);
      message = t('reminder.testLater', { seconds: scheduled });
    } catch {
      failure = t('error.generic');
    }
  }

  async function test() {
    failure = '';
    message = '';
    try {
      const { sent, failed } = await api.pushTest('quote');
      if (sent > 0) message = t('plugin.quotes.notify.testSent');
      else failure = t('reminder.testFailed', { code: failed[0] ?? '' });
    } catch {
      failure = t('error.generic');
    }
  }

  async function saveTime() {
    failure = '';
    try {
      await api.updateSettings({ quote_time: at || '08:00' });
    } catch {
      failure = t('error.generic');
    }
  }
</script>

<div class="notify">
  <h3>{t('plugin.quotes.notify.title')}</h3>
  {#if available}
    <label class="check">
      <input type="checkbox" checked={on} disabled={busy} onchange={toggle} />
      <span>{t('plugin.quotes.notify.enable')}</span>
    </label>
    <div class="when-field">
      <label class="label" for="quote-time">{t('plugin.quotes.notify.time')}</label>
      <input id="quote-time" class="field" type="time" bind:value={at} onchange={saveTime} />
    </div>
    {#if on}
      <button class="btn test" type="button" onclick={test}>{t('reminder.test')}</button>
      <button class="btn test" type="button" onclick={testLater}>{t('reminder.testLater.button')}</button>
    {/if}
    <p class="muted note">{t('plugin.quotes.notify.note')}</p>
  {:else}
    <p class="muted note">{t(`reminder.${blocked ?? 'unsupported'}`)}</p>
  {/if}
  {#if message}
    <p class="muted note" role="status">{message}</p>
  {/if}
  {#if failure}
    <p class="error" role="alert">{failure}</p>
  {/if}
</div>

<style>
  .notify {
    padding-top: 4px;
  }

  h3 {
    margin: 0 0 12px;
    font: 500 15px/1.3 var(--sans);
  }

  .check {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 16px;
    font: 400 15px/1.5 var(--sans);
  }

  .check input {
    width: 20px;
    height: 20px;
    margin: 0;
    accent-color: var(--ink);
  }

  .when-field {
    width: 160px;
  }

  .test {
    margin-top: 16px;
  }

  .note {
    margin: 12px 0 0;
    font: 400 13px/1.5 var(--sans);
  }
</style>
