"""Reserve real inventory at listing time and deliver it in the payment transaction."""
from fastapi import HTTPException
import db

# Only identifier constants from this module are used to build queries.
STACKS = {
    'material': ('character_materials', 'material_code', 'materials', 'is_tradeable'),
    'appearance': ('character_items', 'item_code', 'items', 'tradeable'),
}


def inventory(cid):
    rows = []
    for kind, (inventory, field, catalog, flag) in STACKS.items():
        rows.extend(db.many(
            f"SELECT %s item_type, i.{field} item_ref, t.name, i.qty "
            f"FROM {inventory} i JOIN {catalog} t ON t.code=i.{field} "
            f"WHERE i.character_id=%s AND t.{flag}=1 AND i.qty>0", (kind, cid)))
    rows.extend(db.many(
        "SELECT 'equipment' item_type, CAST(ce.id AS CHAR) item_ref, e.name, 1 qty "
        "FROM character_equipment ce JOIN equipment e ON e.id=ce.equipment_id "
        "WHERE ce.character_id=%s AND ce.is_equipped=0 AND NOT EXISTS "
        "(SELECT 1 FROM market_listings l WHERE l.seller_id=ce.character_id AND l.status=1 "
        "AND l.item_type='equipment' AND l.item_ref=CAST(ce.id AS BINARY))", (cid,)))
    return rows


def require_unlisted(cur, cid, eid):
    cur.execute("SELECT id FROM market_listings WHERE item_type='equipment' "
                "AND seller_id=%s AND item_ref=%s AND status=1 FOR UPDATE", (cid,str(eid)))
    if cur.fetchone():
        raise HTTPException(400, "这件装备正在出售，请先撤单")


def reserve(cur, cid, item):
    if item.item_type == 'equipment':
        if not item.item_ref.isascii() or not item.item_ref.isdecimal() or len(item.item_ref)>19 or item.quantity!=1:
            raise HTTPException(400, "请选择一件未装备的物品")
        eid = int(item.item_ref)
        cur.execute("SELECT id FROM character_equipment WHERE character_id=%s AND id=%s "
                    "AND is_equipped=0 FOR UPDATE", (cid, eid))
        if not cur.fetchone():
            raise HTTPException(400, "该装备不可出售")
        require_unlisted(cur, cid, eid)
        return str(eid)
    inv, field, catalog, flag = STACKS[item.item_type]
    cur.execute(f"UPDATE {inv} i JOIN {catalog} t ON i.{field}=t.code "
                f"SET i.qty=i.qty-%s WHERE i.character_id=%s AND i.{field}=%s "
                f"AND t.{flag}=1 AND i.qty>=%s", (item.quantity,cid,item.item_ref,item.quantity))
    if cur.rowcount!=1:
        raise HTTPException(400, "没有足够的可交易物品")
    return item.item_ref


def deliver(cur, listing, cid):
    kind = listing['item_type']
    if kind == 'equipment':
        if cid == listing['seller_id']:
            return  # cancellation unlocks the original instance
        cur.execute("SELECT equipment_id FROM character_equipment WHERE id=%s AND character_id=%s "
                    "AND is_equipped=0 FOR UPDATE", (listing['item_ref'],listing['seller_id']))
        eq=cur.fetchone()
        if not eq:
            raise HTTPException(400, "装备状态已改变，未扣费")
        cur.execute("SELECT id FROM character_equipment WHERE character_id=%s AND equipment_id=%s",
                    (cid,eq['equipment_id']))
        if cur.fetchone():
            raise HTTPException(400, "你已拥有相同装备，未扣费")
        cur.execute("UPDATE character_equipment SET character_id=%s WHERE id=%s", (cid,listing['item_ref']))
        return
    inv,field,_,_ = STACKS[kind]
    cur.execute(f"INSERT INTO {inv}(character_id,{field},qty) VALUES(%s,%s,%s) "
                "ON DUPLICATE KEY UPDATE qty=qty+%s",
                (cid,listing['item_ref'],listing['quantity'],listing['quantity']))


def settle(listing_id, cid, cancel=False):
    with db.tx() as cur:
        cur.execute("SELECT * FROM market_listings WHERE id=%s AND status=1 FOR UPDATE", (listing_id,))
        item=cur.fetchone()
        if not item:
            raise HTTPException(404, "挂单已成交或下架")
        seller=item['seller_id']
        if cancel:
            if seller!=cid:
                raise HTTPException(403, "只能撤销自己的挂单")
            deliver(cur,item,seller)
            cur.execute("UPDATE market_listings SET status=3 WHERE id=%s",(listing_id,))
            return
        if seller==cid:
            raise HTTPException(400, "不能买自己的挂单")
        price=item['price']
        fee=price//20
        cur.execute("SELECT id,performance_points FROM characters WHERE id IN (%s,%s) "
                    "ORDER BY id FOR UPDATE",(seller,cid))
        balances={r['id']:r['performance_points'] for r in cur.fetchall()}
        if seller not in balances or cid not in balances or balances[cid]<price:
            raise HTTPException(400, "余额不足或交易已失效")
        deliver(cur,item,cid)
        cur.execute("UPDATE market_listings SET status=2,sold_at=NOW() WHERE id=%s", (listing_id,))
        cur.execute("INSERT INTO market_transactions(listing_id,seller_id,buyer_id,price,fee) "
                    "VALUES(%s,%s,%s,%s,%s)", (listing_id,seller,cid,price,fee))
        for owner,amount,reason in ((cid,-price,'market_buy'),(seller,price-fee,'market_sell')):
            # 卖家收入计入累计绩效（财富等级依据），买家支出不计
            extra = ",total_performance=total_performance+%s" % amount if reason == 'market_sell' else ""
            cur.execute("UPDATE characters SET performance_points=performance_points+%s"+extra+" WHERE id=%s",
                        (amount,owner) if not extra else (amount,amount,owner))
            cur.execute("INSERT INTO points_ledger(character_id,change_type,amount,balance_after,ref_id) "
                        "VALUES(%s,%s,%s,%s,%s)",(owner,reason,amount,balances[owner]+amount,str(listing_id)))
