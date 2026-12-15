export type CachedProduct = {
  id: string; sku: string; name: string; bottle_size_ml: number | null;
  serving_size_ml?: number | null; selling_price?: string; serving_price?: string;
};
export type CachedBalance = { product_id: string; quantity: string };
export type StockMovement = {
  event_id: string; product_id: string;
  movement_type: "purchase_receipt" | "stock_issue" | "wastage" | "adjustment" | "opening_balance";
  quantity_delta: number; note: string; actor_user_id: string;
  occurred_at: string; sync_status: "pending" | "synced" | "failed";
};
const DB_NAME = "ace-abms-stockbook";
const DB_VERSION = 2;
const PRODUCTS = "products";
const MOVEMENTS = "movements";
const BALANCES = "balances";
function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(PRODUCTS)) db.createObjectStore(PRODUCTS, { keyPath: "id" });
      if (!db.objectStoreNames.contains(BALANCES)) db.createObjectStore(BALANCES, { keyPath: "product_id" });
      if (!db.objectStoreNames.contains(MOVEMENTS)) {
        const store = db.createObjectStore(MOVEMENTS, { keyPath: "event_id" });
        store.createIndex("sync_status", "sync_status", { unique: false });
        store.createIndex("occurred_at", "occurred_at", { unique: false });
        store.createIndex("product_id", "product_id", { unique: false });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Could not open local stockbook database"));
  });
}
async function transaction<T>(storeName: string, mode: IDBTransactionMode, run: (store: IDBObjectStore, done: (value: T) => void, fail: (error: unknown) => void) => void): Promise<T> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, mode);
    const store = tx.objectStore(storeName);
    let result: T;
    run(store, value => { result = value; }, reject);
    tx.oncomplete = () => { db.close(); resolve(result!); };
    tx.onerror = () => { db.close(); reject(tx.error || new Error("Local database transaction failed")); };
    tx.onabort = () => { db.close(); reject(tx.error || new Error("Local database transaction aborted")); };
  });
}
export async function cacheProducts(items: CachedProduct[]) {
  const db = await openDb();
  return new Promise<void>((resolve, reject) => {
    const tx = db.transaction(PRODUCTS, "readwrite");
    const store = tx.objectStore(PRODUCTS);
    items.forEach(item => store.put(item));
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}
export async function getProducts(): Promise<CachedProduct[]> {
  return transaction<CachedProduct[]>(PRODUCTS, "readonly", (store, done) => {
    const request = store.getAll(); request.onsuccess = () => done(request.result as CachedProduct[]);
  });
}
export async function addMovement(item: StockMovement) {
  const db = await openDb();
  return new Promise<void>((resolve, reject) => {
    const tx = db.transaction(MOVEMENTS, "readwrite");
    tx.objectStore(MOVEMENTS).add(item);
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error || new Error("Could not save stock movement")); };
  });
}
export async function getMovements(): Promise<StockMovement[]> {
  return transaction<StockMovement[]>(MOVEMENTS, "readonly", (store, done) => {
    const request = store.getAll(); request.onsuccess = () => done((request.result as StockMovement[]).sort((a,b) => b.occurred_at.localeCompare(a.occurred_at)));
  });
}
export async function getPendingMovements(): Promise<StockMovement[]> {
  const all = await getMovements(); return all.filter(item => item.sync_status !== "synced");
}
export async function markMovement(eventId: string, status: StockMovement["sync_status"]) {
  const db = await openDb();
  return new Promise<void>((resolve, reject) => {
    const tx = db.transaction(MOVEMENTS, "readwrite");
    const store = tx.objectStore(MOVEMENTS);
    const request = store.get(eventId);
    request.onsuccess = () => { if (request.result) store.put({ ...request.result, sync_status: status }); };
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}

export async function cacheBalances(items: CachedBalance[]) {
  const db = await openDb();
  return new Promise<void>((resolve, reject) => {
    const tx = db.transaction(BALANCES, "readwrite");
    const store = tx.objectStore(BALANCES);
    items.forEach(item => store.put(item));
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}
export async function getBalances(): Promise<CachedBalance[]> {
  return transaction<CachedBalance[]>(BALANCES, "readonly", (store, done) => {
    const request = store.getAll(); request.onsuccess = () => done(request.result as CachedBalance[]);
  });
}
