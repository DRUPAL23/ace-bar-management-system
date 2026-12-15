import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, ArrowDownToLine, ArrowUpFromLine, Cloud, CloudOff, RefreshCw, Save, ClipboardList } from "lucide-react";
import { addMovement, cacheProducts, cacheBalances, getBalances, getMovements, getPendingMovements, getProducts, markMovement, type CachedProduct, type StockMovement } from "./offline-db";
import "./stockbook.css";

type Props = { token: string; actorId: string };
type Balance = { product_id: string; quantity: string };
const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const makeId = () => crypto.randomUUID();
const fmt = (n: number) => n.toLocaleString("en-KE", { maximumFractionDigits: 2 });
export default function Stockbook({ token, actorId }: Props) {
  const [products, setProducts] = useState<CachedProduct[]>([]);
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [balances, setBalances] = useState<Record<string, number>>({});
  const [selected, setSelected] = useState("");
  const [kind, setKind] = useState<"purchase_receipt"|"stock_issue"|"wastage"|"adjustment"|"opening_balance">("purchase_receipt");
  const [bottles, setBottles] = useState("0");
  const [looseMl, setLooseMl] = useState("0");
  const [adjustmentDirection, setAdjustmentDirection] = useState<"increase"|"decrease">("increase");
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("Ready. New movements are saved on this device first.");
  const [busy, setBusy] = useState(false);
  const [online, setOnline] = useState(navigator.onLine);
  const refreshLocal = useCallback(async () => {
    const [p, m, b] = await Promise.all([getProducts(), getMovements(), getBalances()]);
    setProducts(p); setMovements(m); setBalances(Object.fromEntries(b.map(x => [x.product_id, Number(x.quantity)]))); if (!selected && p.length) setSelected(p[0].id);
  }, [selected]);
  const refreshServer = useCallback(async () => {
    if (!token || !navigator.onLine) return;
    const headers = { Authorization: "Bearer " + token };
    const [pRes, bRes] = await Promise.all([
      fetch(API + "/api/v1/products", { headers }),
      fetch(API + "/api/v1/inventory/balances", { headers })
    ]);
    if (!pRes.ok || !bRes.ok) throw new Error("Could not refresh server stock data.");
    const p = await pRes.json() as CachedProduct[];
    const b = await bRes.json() as Balance[];
    await Promise.all([cacheProducts(p), cacheBalances(b)]);
    setProducts(p);
    setBalances(Object.fromEntries(b.map(x => [x.product_id, Number(x.quantity)])));
    if (!selected && p.length) setSelected(p[0].id);
  }, [token, selected]);
  useEffect(() => {
    refreshLocal().catch(e => setMessage((e as Error).message));
    const onOnline = () => setOnline(true), onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline); window.addEventListener("offline", onOffline);
    return () => { window.removeEventListener("online", onOnline); window.removeEventListener("offline", onOffline); };
  }, [refreshLocal]);
  useEffect(() => { refreshServer().catch(e => setMessage((e as Error).message)); }, [refreshServer]);
  const product = products.find(p => p.id === selected);
  const projected = useMemo(() => {
    const map = { ...balances };
    for (const m of movements) {
      if (m.sync_status !== "synced") map[m.product_id] = (map[m.product_id] || 0) + m.quantity_delta;
    }
    return map;
  }, [balances, movements]);
  async function saveMovement() {
    if (!product) { setMessage("Select a product first."); return; }
    const bottleQty = Number(bottles), mlQty = Number(looseMl);
    if (!Number.isFinite(bottleQty) || !Number.isFinite(mlQty) || bottleQty < 0 || mlQty < 0 || bottleQty + mlQty <= 0) {
      setMessage("Enter a positive bottle or loose-ml quantity."); return;
    }
    if (!product.bottle_size_ml || product.bottle_size_ml <= 0) { setMessage("This product needs a bottle size before loose quantities can be converted."); return; }
    let delta = bottleQty + mlQty / product.bottle_size_ml;
    if (kind === "stock_issue" || kind === "wastage") delta = -delta;
    if (kind === "adjustment" && adjustmentDirection === "decrease") delta = -delta;
    if ((projected[product.id] || 0) + delta < -0.000001) { setMessage("Insufficient recorded stock. Count and reconcile before issuing."); return; }
    const event: StockMovement = {
      event_id: makeId(), product_id: product.id, movement_type: kind,
      quantity_delta: Number(delta.toFixed(6)), note: note.trim(), actor_user_id: actorId,
      occurred_at: new Date().toISOString(), sync_status: "pending"
    };
    try {
      await addMovement(event);
      setBottles("0"); setLooseMl("0"); setNote("");
      await refreshLocal();
      setMessage("Saved locally. It will synchronize when a connection is available.");
    } catch (e) { setMessage((e as Error).message); }
  }
  async function syncNow() {
    if (!token) { setMessage("Sign in again before synchronizing queued movements."); return; }
    if (!navigator.onLine) { setMessage("No internet connection. Your local entries are safe on this device."); return; }
    setBusy(true);
    try {
      const pending = await getPendingMovements();
      if (!pending.length) { setMessage("Everything is synchronized."); return; }
      const response = await fetch(API + "/api/v1/inventory/offline-sync", {
        method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify({ movements: pending.map(({event_id,product_id,movement_type,quantity_delta,note,occurred_at}) => ({event_id,product_id,movement_type,quantity_delta,note,occurred_at})) })
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || "Synchronization failed.");
      for (const item of result.results || []) await markMovement(item.event_id, "synced");
      await refreshLocal(); await refreshServer();
      setMessage("Synchronization complete. " + (result.accepted || 0) + " movements accepted.");
    } catch (e) { setMessage((e as Error).message); }
    finally { setBusy(false); }
  }
  const pendingCount = movements.filter(m => m.sync_status !== "synced").length;
  const stockMl = (id: string) => {
    const p = products.find(x => x.id === id); return (projected[id] || 0) * (p?.bottle_size_ml || 0);
  };
  return <section className="stockbook">
    <div className="stockbook-head"><div><p className="stockbook-kicker">ACE BAR MANAGEMENT · INVENTORY</p><h2>Quick Stockbook</h2><p className="stockbook-sub">Record bottles, loose millilitres and stock movements offline.</p></div><span className={online ? "connection online" : "connection offline"}>{online ? <Cloud size={15}/> : <CloudOff size={15}/>} {online ? "Online" : "Offline"}</span></div>
    <div className="stockbook-stats"><article><span>Products cached</span><b>{products.length}</b></article><article><span>Pending sync</span><b>{pendingCount}</b></article><article><span>Movements on device</span><b>{movements.length}</b></article></div>
    <div className="stockbook-actions">
      <div className="stockbook-card"><h3><ClipboardList size={18}/> Record movement</h3>
        <label>Product<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Choose product</option>{products.map(p=><option key={p.id} value={p.id}>{p.name} · {p.sku}</option>)}</select></label>
        <label>Movement type<select value={kind} onChange={e=>setKind(e.target.value as typeof kind)}><option value="purchase_receipt">Stock received</option><option value="stock_issue">Stock issued</option><option value="wastage">Wastage / breakage</option><option value="adjustment">Adjustment</option><option value="opening_balance">Opening balance</option></select></label>
        {kind === "adjustment" && <label>Adjustment direction<select value={adjustmentDirection} onChange={e=>setAdjustmentDirection(e.target.value as "increase"|"decrease")}><option value="increase">Increase counted stock</option><option value="decrease">Decrease counted stock</option></select></label>}
        <div className="stockbook-quantity"><label>Full bottles<input inputMode="decimal" type="number" min="0" step="0.001" value={bottles} onChange={e=>setBottles(e.target.value)}/></label><label>Loose quantity (ml)<input inputMode="decimal" type="number" min="0" step="1" value={looseMl} onChange={e=>setLooseMl(e.target.value)}/></label></div>
        <label>Note / reference<input value={note} onChange={e=>setNote(e.target.value)} placeholder="Supplier, shift, reason…"/></label>
        {product && <p className="stockbook-hint">1 bottle = {product.bottle_size_ml || "not set"} ml. Current estimated balance: {fmt(projected[product.id] || 0)} bottle equivalents ({fmt(stockMl(product.id))} ml).</p>}
        <button className="stockbook-primary" onClick={saveMovement}><Save size={16}/> Save movement offline</button>
      </div>
      <div className="stockbook-card"><h3><RefreshCw size={18}/> Synchronization</h3><p className="stockbook-sub">Movements are stored locally first. Synchronization uses unique event IDs to prevent duplicate posting.</p><button className="stockbook-secondary" disabled={busy || !online} onClick={syncNow}><RefreshCw size={16}/> {busy ? "Syncing…" : "Sync pending movements"}</button><button className="stockbook-secondary" onClick={()=>refreshServer().then(()=>setMessage("Server data refreshed.")).catch(e=>setMessage((e as Error).message))}>Refresh products and balances</button><div className="stockbook-warning"><AlertTriangle size={16}/> Offline entries are device-local until synchronized. Keep this device secure and do not clear browser storage.</div></div>
    </div>
    <p className="stockbook-message" role="status">{message}</p>
    <div className="stockbook-card"><h3>Stock ledger</h3><div className="stockbook-table-wrap"><table><thead><tr><th>Time</th><th>Product</th><th>Movement</th><th>Quantity (bottle eq.)</th><th>Status</th></tr></thead><tbody>{movements.slice(0,100).map(m=><tr key={m.event_id}><td>{new Date(m.occurred_at).toLocaleString("en-KE")}</td><td>{products.find(p=>p.id===m.product_id)?.name || m.product_id.slice(0,8)}</td><td>{m.movement_type.replaceAll("_"," ")}</td><td>{m.quantity_delta > 0 ? "+" : ""}{fmt(m.quantity_delta)}</td><td><span className={m.sync_status==="synced"?"sync-ok":"sync-pending"}>{m.sync_status}</span></td></tr>)}{!movements.length&&<tr><td colSpan={5}>No local movements recorded yet.</td></tr>}</tbody></table></div></div>
    <div className="stockbook-foot"><ArrowDownToLine size={14}/> Receipts add stock <ArrowUpFromLine size={14}/> Issues and wastage deduct stock. Loose ml is converted using each product's bottle size.</div>
  </section>;
}
