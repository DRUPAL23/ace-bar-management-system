from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
import enum
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine, String, Integer, Boolean, DateTime, ForeignKey, Numeric, Enum, Text, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session, relationship
from jose import jwt, JWTError
from passlib.context import CryptContext

class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://abms:change-me@db:5432/abms"
    jwt_secret: str = "CHANGE_THIS_SECRET"
    cors_origins: str = "http://localhost:5173"
    access_token_minutes: int = 480
    class Config: env_file = ".env"
cfg=Settings()
engine=create_engine(cfg.database_url,pool_pre_ping=True)
SessionLocal=sessionmaker(engine,autoflush=False,autocommit=False)
class Base(DeclarativeBase): pass
def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()
def now(): return datetime.now(timezone.utc)
class Role(str,enum.Enum):
    owner="owner"; manager="manager"; bartender="bartender"; cashier="cashier"; stock_controller="stock_controller"
class PayMethod(str,enum.Enum): cash="cash"; mpesa="mpesa"
class PayStatus(str,enum.Enum): confirmed="confirmed"; pending="pending"
class Unit(str,enum.Enum): bottle="bottle"; serving="serving"
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    username:Mapped[str]=mapped_column(String(80),unique=True,index=True)
    full_name:Mapped[str]=mapped_column(String(160))
    password_hash:Mapped[str]=mapped_column(String(255))
    role:Mapped[Role]=mapped_column(Enum(Role),default=Role.bartender)
    active:Mapped[bool]=mapped_column(Boolean,default=True)
class Product(Base):
    __tablename__="products"
    id:Mapped[int]=mapped_column(primary_key=True)
    sku:Mapped[str]=mapped_column(String(60),unique=True,index=True)
    name:Mapped[str]=mapped_column(String(160),index=True)
    category:Mapped[str]=mapped_column(String(80),default="Other")
    bottle_ml:Mapped[int]=mapped_column(Integer,default=750)
    serving_ml:Mapped[int]=mapped_column(Integer,default=30)
    bottle_price:Mapped[Decimal]=mapped_column(Numeric(12,2))
    serving_price:Mapped[Decimal]=mapped_column(Numeric(12,2))
    unit_cost:Mapped[Decimal]=mapped_column(Numeric(12,2),default=0)
    stock_ml:Mapped[int]=mapped_column(Integer,default=0)
    low_stock_ml:Mapped[int]=mapped_column(Integer,default=1500)
    active:Mapped[bool]=mapped_column(Boolean,default=True)
class Movement(Base):
    __tablename__="inventory_movements"
    id:Mapped[int]=mapped_column(primary_key=True)
    product_id:Mapped[int]=mapped_column(ForeignKey("products.id"),index=True)
    movement_type:Mapped[str]=mapped_column(String(30))
    quantity_ml:Mapped[int]=mapped_column(Integer)
    balance_after_ml:Mapped[int]=mapped_column(Integer)
    reference:Mapped[str|None]=mapped_column(String(100),nullable=True)
    note:Mapped[str|None]=mapped_column(Text,nullable=True)
    actor_id:Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class Sale(Base):
    __tablename__="sales"
    id:Mapped[int]=mapped_column(primary_key=True)
    receipt_no:Mapped[str]=mapped_column(String(40),unique=True,index=True)
    total:Mapped[Decimal]=mapped_column(Numeric(12,2))
    payment_method:Mapped[PayMethod]=mapped_column(Enum(PayMethod))
    payment_status:Mapped[PayStatus]=mapped_column(Enum(PayStatus))
    cashier_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    lines:Mapped[list["SaleLine"]]=relationship(back_populates="sale",cascade="all, delete-orphan")
class SaleLine(Base):
    __tablename__="sale_lines"
    id:Mapped[int]=mapped_column(primary_key=True)
    sale_id:Mapped[int]=mapped_column(ForeignKey("sales.id"))
    product_id:Mapped[int]=mapped_column(ForeignKey("products.id"))
    unit:Mapped[Unit]=mapped_column(Enum(Unit))
    quantity:Mapped[int]=mapped_column(Integer)
    quantity_ml:Mapped[int]=mapped_column(Integer)
    unit_price:Mapped[Decimal]=mapped_column(Numeric(12,2))
    line_total:Mapped[Decimal]=mapped_column(Numeric(12,2))
    sale:Mapped[Sale]=relationship(back_populates="lines")
Base.metadata.create_all(engine)
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto")
oauth=OAuth2PasswordBearer(tokenUrl="/api/auth/login")
app=FastAPI(title="ACE Bar Management System",version="0.1.0")
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in cfg.cors_origins.split(",")],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
class Login(BaseModel):
    username:str
    password:str
class ProductIn(BaseModel):
    sku:str; name:str; category:str="Other"
    bottle_ml:int=Field(default=750,gt=0); serving_ml:int=Field(default=30,gt=0)
    bottle_price:Decimal=Field(gt=0); serving_price:Decimal=Field(gt=0)
    unit_cost:Decimal=Decimal("0"); low_stock_ml:int=1500
class StockIn(BaseModel):
    product_id:int; quantity_ml:int=Field(gt=0); note:str|None=None
class LineIn(BaseModel):
    product_id:int; unit:Unit; quantity:int=Field(gt=0,le=1000)
class SaleIn(BaseModel):
    lines:list[LineIn]=Field(min_length=1); payment_method:PayMethod
def current_user(token:str=Depends(oauth),db:Session=Depends(get_db)):
    try: uid=int(jwt.decode(token,cfg.jwt_secret,algorithms=["HS256"])["sub"])
    except (JWTError,ValueError,KeyError): raise HTTPException(401,"Invalid or expired session")
    u=db.get(User,uid)
    if not u or not u.active: raise HTTPException(401,"Inactive user")
    return u
def roles(*allowed):
    def check(u:User=Depends(current_user)):
        if u.role not in allowed: raise HTTPException(403,"Insufficient permissions")
        return u
    return check
def token_for(u):
    exp=now()+timedelta(minutes=cfg.access_token_minutes)
    return jwt.encode({"sub":str(u.id),"role":u.role.value,"exp":exp},cfg.jwt_secret,algorithm="HS256")
@app.get("/health")
def health(): return {"status":"ok","service":"abms"}
@app.post("/api/auth/bootstrap-owner")
def bootstrap(username:str,full_name:str,password:str,db:Session=Depends(get_db)):
    if db.scalar(select(func.count(User.id)))>0: raise HTTPException(409,"Owner bootstrap already completed")
    if len(password)<12: raise HTTPException(400,"Password must be at least 12 characters")
    u=User(username=username,full_name=full_name,password_hash=pwd.hash(password),role=Role.owner)
    db.add(u);db.commit();db.refresh(u)
    return {"id":u.id,"username":u.username,"role":u.role.value}
@app.post("/api/auth/login")
def login(data:Login,db:Session=Depends(get_db)):
    u=db.scalar(select(User).where(User.username==data.username))
    if not u or not u.active or not pwd.verify(data.password,u.password_hash): raise HTTPException(401,"Incorrect username or password")
    return {"access_token":token_for(u),"token_type":"bearer","user":{"id":u.id,"username":u.username,"full_name":u.full_name,"role":u.role.value}}
@app.get("/api/auth/me")
def me(u:User=Depends(current_user)): return {"id":u.id,"username":u.username,"full_name":u.full_name,"role":u.role.value}
@app.get("/api/products")
def products(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return list(db.scalars(select(Product).where(Product.active.is_(True)).order_by(Product.name)))
@app.post("/api/products")
def add_product(data:ProductIn,db:Session=Depends(get_db),u:User=Depends(roles(Role.owner,Role.manager,Role.stock_controller))):
    if db.scalar(select(Product).where(Product.sku==data.sku)): raise HTTPException(409,"SKU already exists")
    p=Product(**data.model_dump());db.add(p);db.commit();db.refresh(p);return p
@app.post("/api/inventory/receive")
def receive(data:StockIn,db:Session=Depends(get_db),u:User=Depends(roles(Role.owner,Role.manager,Role.stock_controller))):
    p=db.scalar(select(Product).where(Product.id==data.product_id).with_for_update())
    if not p: raise HTTPException(404,"Product not found")
    p.stock_ml+=data.quantity_ml
    db.add(Movement(product_id=p.id,movement_type="receive",quantity_ml=data.quantity_ml,balance_after_ml=p.stock_ml,note=data.note,actor_id=u.id));db.commit()
    return {"product_id":p.id,"stock_ml":p.stock_ml}
@app.post("/api/inventory/adjust-out")
def adjust(data:StockIn,db:Session=Depends(get_db),u:User=Depends(roles(Role.owner,Role.manager))):
    p=db.scalar(select(Product).where(Product.id==data.product_id).with_for_update())
    if not p: raise HTTPException(404,"Product not found")
    if p.stock_ml<data.quantity_ml: raise HTTPException(409,"Insufficient stock")
    p.stock_ml-=data.quantity_ml
    db.add(Movement(product_id=p.id,movement_type="adjustment_out",quantity_ml=-data.quantity_ml,balance_after_ml=p.stock_ml,note=data.note,actor_id=u.id));db.commit()
    return {"product_id":p.id,"stock_ml":p.stock_ml}
@app.post("/api/sales")
def sell(data:SaleIn,db:Session=Depends(get_db),u:User=Depends(roles(Role.owner,Role.manager,Role.bartender,Role.cashier))):
    try:
        prepared=[];total=Decimal("0.00")
        for item in data.lines:
            p=db.scalar(select(Product).where(Product.id==item.product_id,Product.active.is_(True)).with_for_update())
            if not p: raise HTTPException(404,f"Product {item.product_id} not found")
            ml=(p.bottle_ml if item.unit==Unit.bottle else p.serving_ml)*item.quantity
            if p.stock_ml<ml: raise HTTPException(409,f"Insufficient stock: {p.name}")
            price=p.bottle_price if item.unit==Unit.bottle else p.serving_price
            amount=price*item.quantity;total+=amount;prepared.append((p,item,ml,price,amount))
        state=PayStatus.confirmed if data.payment_method==PayMethod.cash else PayStatus.pending
        receipt="ACE-"+uuid4().hex[:10].upper()
        s=Sale(receipt_no=receipt,total=total,payment_method=data.payment_method,payment_status=state,cashier_id=u.id)
        db.add(s);db.flush()
        for p,item,ml,price,amount in prepared:
            p.stock_ml-=ml
            db.add(SaleLine(sale_id=s.id,product_id=p.id,unit=item.unit,quantity=item.quantity,quantity_ml=ml,unit_price=price,line_total=amount))
            db.add(Movement(product_id=p.id,movement_type="sale",quantity_ml=-ml,balance_after_ml=p.stock_ml,reference=receipt,actor_id=u.id))
        db.commit()
        return {"receipt_no":receipt,"total_ksh":str(total),"payment_method":data.payment_method.value,"payment_status":state.value}
    except Exception:
        db.rollback();raise
@app.get("/api/dashboard")
def dashboard(db:Session=Depends(get_db),u:User=Depends(current_user)):
    sales=db.scalar(select(func.coalesce(func.sum(Sale.total),0)).where(func.date(Sale.created_at)==func.current_date(),Sale.payment_status==PayStatus.confirmed))
    low=db.scalars(select(Product).where(Product.active.is_(True),Product.stock_ml<=Product.low_stock_ml)).all()
    return {"confirmed_sales_today_ksh":str(sales),"low_stock":[{"id":p.id,"name":p.name,"stock_ml":p.stock_ml,"threshold_ml":p.low_stock_ml} for p in low]}
@app.get("/api/inventory/movements")
def ledger(limit:int=100,db:Session=Depends(get_db),u:User=Depends(current_user)):
    rows=db.scalars(select(Movement).order_by(Movement.created_at.desc()).limit(min(max(limit,1),500)))
    return [{"id":m.id,"product_id":m.product_id,"type":m.movement_type,"quantity_ml":m.quantity_ml,"balance_after_ml":m.balance_after_ml,"reference":m.reference,"note":m.note,"created_at":m.created_at} for m in rows]
