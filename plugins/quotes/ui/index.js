import DailyQuote from './DailyQuote.svelte';
import QuoteNotification from './QuoteNotification.svelte';

export default {
  widgets: { daily: DailyQuote },
  widgetPlacement: { daily: 'top' },
  settingsPanel: QuoteNotification,
};
