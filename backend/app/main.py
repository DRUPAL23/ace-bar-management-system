from decimal import Decimal, ROUND_HALF_UP
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.config import settings
from app.database import get_db
from app.models import Product, InventoryBalance, InventoryMovement, Sale, SaleItem, Payment
from app.schemas import ProductCreate, ProductRead, ReceiveStock, SaleCreate, OfflineStockSync
from app.security import Actor, current_actor, require_roles

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.cors_origins.split(",")], allow_credentials=True, allow_methods=["GET","POST"], allow_headers=["Authorization","Content-Type"])

@app.get("/health")
def health(): return {"status":"ok"}

@app.get(settings.api_v1_prefix + "/products", response_model=list[ProductRead])
def list_products(db: Session = Depends(get_db), actor: Actor = Depends(current_actor)):
    return db.scalars(select(Product).where(Product.organization_id == actor.organization_id, Product.is_active.is_(True)).order_by(Product.name)).all()

@app.post(settings.api_v1_prefix + "/products", response_model=ProductRead, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db), actor: Actor = Depends(require_roles("business_owner","manager","stock_controller"))):
    if payload.category_id:
        from app.models import ProductCategory
        category = db.scalar(select(ProductCategory).where(ProductCategory.id == payload.category_id, ProductCategory.organization_id == actor.organization_id))
        if not category: raise HTTPException(404, "Category not found")
    product = Product(organization_id=actor.organization_id, **payload.model_dump())
    db.add(product)
    try:
        db.commit(); db.refresh(product)
    except Exception:
        db.rollback(); raise HTTPException(409, "Product could not be created; check SKU uniqueness and references")
    return product

@app.post(settings.api_v1_prefix + "/inventory/receive", status_code=201)
def receive_stock(payload: ReceiveStock, db: Session = Depends(get_db), actor: Actor = Depends(require_roles("business_owner","manager","stock_controller"))):
    product = db.scalar(select(Product).where(Product.id == payload.product_id, Product.organization_id == actor.organization_id, Product.is_active.is_(True)))
    if not product: raise HTTPException(404, "Product not found")
    db.rollback()
    try:
        with db.begin():
            balance = db.scalar(select(InventoryBalance).where(InventoryBalance.organization_id == actor.organization_id, InventoryBalance.branch_id == actor.branch_id, InventoryBalance.product_id == product.id).with_for_update())
            if not balance:
                balance = InventoryBalance(organization_id=actor.organization_id, branch_id=actor.branch_id, product_id=product.id, quantity=0); db.add(balance); db.flush()
            balance.quantity += payload.quantity
            db.add(InventoryMovement(organization_id=actor.organization_id, branch_id=actor.branch_id, product_id=product.id, movement_type="purchase_receipt", quantity_delta=payload.quantity, reference_type="goods_receipt", actor_user_id=actor.user_id, note=payload.note))
    except Exception:
        db.rollback(); raise
    return {"product_id":product.id,"received":str(payload.quantity),"balance":str(balance.quantity)}

@app.post(settings.api_v1_prefix + "/sales", status_code=201)
def create_sale(payload: SaleCreate, db: Session = Depends(get_db), actor: Actor = Depends(current_actor)):
    product_ids = list({line.product_id for line in payload.items})
    products = {p.id:p for p in db.scalars(select(Product).where(Product.id.in_(product_ids), Product.organization_id == actor.organization_id, Product.is_active.is_(True))).all()}
    if len(products) != len(product_ids): raise HTTPException(404, "One or more products were not found")
    computed=[]; subtotal=Decimal("0")
    for line in payload.items:
        product=products[line.product_id]
        if line.sale_unit == "bottle": stock_qty, price = line.quantity, product.selling_price
        elif line.sale_unit == "serving":
            if not product.bottle_size_ml or not product.serving_size_ml: raise HTTPException(422, f"{product.name} has no serving conversion configured")
            stock_qty = line.quantity * Decimal(product.serving_size_ml) / Decimal(product.bottle_size_ml); price=product.serving_price
        else: stock_qty, price = line.quantity, product.selling_price
        line_total=(line.quantity*price).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP); subtotal += line_total
        computed.append((line,product,stock_qty,price,line_total))
    total=(subtotal-payload.discount).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    if total < 0: raise HTTPException(422,"Discount cannot exceed subtotal")
    paid=sum((p.amount for p in payload.payments),Decimal("0"))
    if paid != total: raise HTTPException(422,"Payment allocations must equal sale total")
    db.rollback()
    try:
        with db.begin():
            sale=Sale(organization_id=actor.organization_id,branch_id=actor.branch_id,cashier_user_id=actor.user_id,status="pending_payment" if any(p.method=="mpesa" for p in payload.payments) else "completed",subtotal=subtotal,discount=payload.discount,total=total)
            db.add(sale); db.flush()
            for line,product,stock_qty,price,line_total in computed:
                balance=db.scalar(select(InventoryBalance).where(InventoryBalance.organization_id==actor.organization_id,InventoryBalance.branch_id==actor.branch_id,InventoryBalance.product_id==product.id).with_for_update())
                if not balance or balance.quantity < stock_qty: raise HTTPException(409,f"Insufficient stock for {product.name}")
                balance.quantity -= stock_qty
                db.add(SaleItem(sale_id=sale.id,product_id=product.id,sale_unit=line.sale_unit,quantity=line.quantity,unit_price=price,line_total=line_total))
                db.add(InventoryMovement(organization_id=actor.organization_id,branch_id=actor.branch_id,product_id=product.id,movement_type="sale",quantity_delta=-stock_qty,reference_type="sale",reference_id=sale.id,actor_user_id=actor.user_id))
            for payment in payload.payments:
                db.add(Payment(sale_id=sale.id,method=payment.method,amount=payment.amount,status="pending_verification" if payment.method=="mpesa" else "recorded",external_reference=payment.external_reference))
            db.flush(); sale_id=sale.id
    except HTTPException:
        db.rollback(); raise
    except Exception:
        db.rollback(); raise HTTPException(500,"Sale could not be committed")
    return {"sale_id":sale_id,"subtotal":str(subtotal),"discount":str(payload.discount),"total":str(total),"payment_status":"pending_verification" if any(p.method=="mpesa" for p in payload.payments) else "recorded"}



@app.get(settings.api_v1_prefix + "/inventory/balances")
def inventory_balances(db: Session = Depends(get_db), actor: Actor = Depends(current_actor)):
    rows = db.execute(
        select(InventoryBalance.product_id, InventoryBalance.quantity)
        .where(InventoryBalance.organization_id == actor.organization_id, InventoryBalance.branch_id == actor.branch_id)
    ).all()
    return [{"product_id": row.product_id, "quantity": str(row.quantity)} for row in rows]


@app.post(settings.api_v1_prefix + "/inventory/offline-sync")
def sync_offline_stockbook(payload: OfflineStockSync, db: Session = Depends(get_db), actor: Actor = Depends(require_roles("owner", "business_owner", "manager", "bartender", "cashier"))):
    # One batch is atomic: a rejected event rolls back the entire batch so the client can reconcile safely.
    db.rollback()
    results = []
    try:
        with db.begin():
            for event in payload.movements:
                existing = db.scalar(select(InventoryMovement).where(InventoryMovement.client_event_id == event.event_id))
                if existing:
                    if existing.organization_id != actor.organization_id or existing.branch_id != actor.branch_id or existing.product_id != event.product_id or existing.movement_type != event.movement_type or existing.quantity_delta != event.quantity_delta:
                        raise HTTPException(409, "Offline event ID was already used for a different movement")
                    results.append({"event_id": event.event_id, "status": "duplicate"})
                    continue
                product = db.scalar(select(Product).where(
                    Product.id == event.product_id,
                    Product.organization_id == actor.organization_id,
                    Product.is_active.is_(True)
                ))
                if not product:
                    raise HTTPException(404, f"Product not found for event {event.event_id}")
                if event.quantity_delta == 0:
                    raise HTTPException(422, f"Movement quantity cannot be zero: {event.event_id}")
                if event.movement_type in ("purchase_receipt", "adjustment", "opening_balance") and actor.role not in ("owner", "business_owner", "manager"):
                    raise HTTPException(403, "Only an owner or manager can receive, open or adjust stock")
                if event.movement_type in ("purchase_receipt", "opening_balance") and event.quantity_delta < 0:
                    raise HTTPException(422, "Receipts and opening balances must increase stock")
                if event.movement_type in ("stock_issue", "wastage") and event.quantity_delta > 0:
                    raise HTTPException(422, "Issues and wastage must decrease stock")
                balance = db.scalar(select(InventoryBalance).where(
                    InventoryBalance.organization_id == actor.organization_id,
                    InventoryBalance.branch_id == actor.branch_id,
                    InventoryBalance.product_id == product.id
                ).with_for_update())
                if not balance:
                    balance = InventoryBalance(organization_id=actor.organization_id, branch_id=actor.branch_id, product_id=product.id, quantity=0)
                    db.add(balance)
                    db.flush()
                next_quantity = balance.quantity + event.quantity_delta
                if next_quantity < 0:
                    raise HTTPException(409, f"Insufficient stock for {product.name}; reconcile before retrying")
                balance.quantity = next_quantity
                db.add(InventoryMovement(
                    organization_id=actor.organization_id, branch_id=actor.branch_id,
                    product_id=product.id, movement_type=event.movement_type,
                    quantity_delta=event.quantity_delta, reference_type="offline_stockbook",
                    actor_user_id=actor.user_id, note=event.note,
                    client_event_id=event.event_id, occurred_at=event.occurred_at
                ))
                db.flush()
                results.append({"event_id": event.event_id, "status": "accepted"})
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(409, "Offline stock batch could not be committed; no events were applied")
    return {"accepted": sum(1 for item in results if item["status"] == "accepted"), "results": results}

@app.get(settings.api_v1_prefix + "/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db), actor: Actor = Depends(current_actor)):
    sales=db.execute(select(func.count(Sale.id),func.coalesce(func.sum(Sale.total),0)).where(Sale.organization_id==actor.organization_id,Sale.branch_id==actor.branch_id,Sale.status=="completed")).one()
    stock=db.execute(select(func.count(InventoryBalance.id),func.coalesce(func.sum(InventoryBalance.quantity),0)).where(InventoryBalance.organization_id==actor.organization_id,InventoryBalance.branch_id==actor.branch_id)).one()
    return {"transaction_count":sales[0],"gross_revenue_kes":str(sales[1]),"tracked_product_balances":stock[0],"total_stock_units":str(stock[1])}
