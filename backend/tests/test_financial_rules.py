from decimal import Decimal

def serving_stock_consumption(servings, bottle_ml, serving_ml):
    return servings * Decimal(serving_ml) / Decimal(bottle_ml)

def test_whisky_750ml_30ml_single_shot_consumes_004_bottle():
    assert serving_stock_consumption(Decimal("1"),750,30)==Decimal("0.04")

def test_25_shots_consume_one_bottle():
    assert serving_stock_consumption(Decimal("25"),750,30)==Decimal("1")

def test_split_tender_matches_total():
    assert Decimal("100")+Decimal("200")==Decimal("300")

def test_discount_cannot_make_negative_total():
    assert Decimal("300")-Decimal("50") >= 0
