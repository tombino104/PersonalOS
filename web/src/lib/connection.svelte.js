export const connection = $state({ offline: false, pending: 0, failed: 0, syncing: false, synced: 0 });

export function setOffline(value) {
  connection.offline = value;
}

export function setOutbox({ pending, failed }) {
  connection.pending = pending;
  connection.failed = failed;
}
