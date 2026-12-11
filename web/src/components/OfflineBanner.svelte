<script>
  import { dismissFailed } from '../lib/api.js';
  import { connection } from '../lib/connection.svelte.js';
  import { t } from '../lib/i18n.svelte.js';

  const waiting = $derived(connection.pending > 0);
  const visible = $derived(connection.offline || waiting || connection.failed > 0);
</script>

{#if visible}
  <div class="banner" role="status" aria-live="polite">
    {#if connection.offline}
      <span>{t('offline.banner')}</span>
      {#if waiting}<span>{t('offline.pending', { count: connection.pending })}</span>{/if}
    {:else if waiting}
      <span>{t('offline.syncing')}</span>
    {/if}
    {#if connection.failed > 0}
      <span>{t('offline.failed', { count: connection.failed })}</span>
      <button type="button" onclick={dismissFailed}>{t('offline.dismiss')}</button>
    {/if}
  </div>
{/if}

<style>
  .banner {
    position: sticky;
    top: 0;
    z-index: 30;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 4px 12px;
    padding: 8px 16px;
    background: var(--paper-2);
    border-bottom: 1px solid var(--line);
    color: var(--ink-2);
    font: 400 13px/1.4 var(--sans);
    text-align: center;
  }

  button {
    padding: 2px 10px;
    border: 1px solid var(--border);
    border-radius: 999px;
    background: transparent;
    color: var(--ink);
    font: 500 12px/1.4 var(--sans);
    cursor: pointer;
  }
</style>
