from decimal import Decimal
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    category_id: str | None = None
    brand: str | None = None
    barcode: str | None = None
    bottle_size_ml: int | None = Field(default=None, gt=0)
    serving_size_ml: int | None = Field(default=None, gt=0)
    purchase_price: Decimal = Field(ge=0)
    selling_price: Decimal = Field(ge=0)
    serving_price: Decimal = Field(default=0, ge=0)
    units_per_bottle: int = Field(default=1, gt=0)
    reorder_level: Decimal = Field(default=0, ge=0)

class ProductRead(ProductCreate):
    id: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class ReceiveStock(BaseModel):
    product_id: str
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
    note: str | None = None

class SaleLine(BaseModel):
    product_id: str
    sale_unit: Literal["bottle", "serving", "unit"]
    quantity: Decimal = Field(gt=0)

class PaymentInput(BaseModel):
    method: Literal["cash", "mpesa", "card", "bank_transfer", "approved_credit"]
    amount: Decimal = Field(gt=0)
    external_reference: str | None = None

class SaleCreate(BaseModel):
    items: list[SaleLine] = Field(min_length=1)
    discount: Decimal = Field(default=0, ge=0)
    payments: list[PaymentInput] = Field(min_length=1)


class OfflineStockMovement(BaseModel):
    event_id: str = Field(min_length=36, max_length=36)
    product_id: str
    movement_type: Literal["purchase_receipt", "stock_issue", "wastage", "adjustment", "opening_balance"]
    quantity_delta: Decimal
    note: str | None = Field(default=None, max_length=500)
    occurred_at: datetime

class OfflineStockSync(BaseModel):
    movements: list[OfflineStockMovement] = Field(min_length=1, max_length=100)
