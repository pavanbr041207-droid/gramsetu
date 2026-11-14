'use client';
// Keeps an unsent recording on the device (IndexedDB) so a network failure or page reload never loses it.
const DB = 'gramsetu-pending';
const STORE = 'recordings';

export interface PendingUpload { id: string; sessionToken: string; blob: Blob; seconds: number; savedAt: number }

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'id' });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function tx<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const r = fn(db.transaction(STORE, mode).objectStore(STORE));
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}

export const savePending = (p: PendingUpload) => tx('readwrite', (s) => s.put(p)).catch(() => undefined);
export const deletePending = (id: string) => tx('readwrite', (s) => s.delete(id)).catch(() => undefined);
export const listPending = (): Promise<PendingUpload[]> => tx('readonly', (s) => s.getAll() as IDBRequest<PendingUpload[]>).catch(() => []);
