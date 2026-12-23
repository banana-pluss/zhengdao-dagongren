"""《证道打工人》后端 API。

启动：uvicorn main:app --reload --port 8000
文档：http://localhost:8000/docs
"""
import asyncio
from collections import OrderedDict, deque
import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, date, timedelta

from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from pymysql.err import IntegrityError

import db
import config
import game
import market

app = FastAPI(title="证道打工人 API", version="0.3", docs_url=None, redoc_url=None, openapi_url=None)
# Single-worker deployment. Serialize gameplay operations that read a save before writing it.

# 证书技能说明：主动技按口才概率触发、伤害×1.5；被动技常驻计入战力分（不参与回合技触发）
SKILL_DESC = {
    "acc_c": "主动·报表直击：按口才概率发动，本次伤害 ×1.5，再追加 专业×2 的属性伤害（专业越高越疼）。",
    "builder_c": "主动·安全帽盾：按口才概率发动，本次伤害 ×1.5，再追加 体力×2.5 的属性伤害（血牛流核心）。",
    "chef_c": "主动·颠勺三连：按口才概率发动，本次伤害 ×1.5，再追加 体力×3 的属性伤害。",
    "civil_c": "主动·规则压制：按口才概率发动，本次伤害 ×1.5，再追加 精力×2.5 的属性伤害。",
    "doctor_c": "主动·回血处方：按口才概率发动，回复 体力×8 的血量，并轻补一刀（×1.2，奶盾流）。",
    "faka": "主动·法条压制：按口才概率发动，本次伤害 ×1.5，再追加 口才×2.5 的属性伤害。",
    "fin_c": "主动·K线预判：按口才概率发动，本次伤害 ×1.5，再追加 运气×3 的属性伤害（欧皇专属）。",
    "rider_c": "主动·闪电送单：按口才概率发动，本次伤害 ×1.5，再追加 精力×3 的属性伤害。",
    "ruankao_c": "主动·键盘连击：按口才概率发动，本次伤害 ×1.5，再追加 专业×2.5 的属性伤害；被动·bug免疫：常驻生效，计入战力分。",
    "teacher_c": "主动·板书鼓舞：按口才概率发动，本次伤害 ×1.5，再追加 口才×3 的属性伤害。",
    "chef_h": "被动·火候掌控：常驻生效，计入战力分（当前版本被动不单独触发回合技）。",
    "lawyer_h": "被动·庭辩加成：常驻生效，计入战力分（当前版本被动不单独触发回合技）。",
    "ruankao_h": "主动·架构重构：按口才概率发动，本次伤害 ×1.5，再追加 专业×3 的属性伤害。",
    "pmp": "被动·进度掌控：常驻生效，计入战力分（当前版本被动不单独触发回合技）。",
    "cpa": "被动·真实伤害穿透：常驻生效，计入战力分（当前版本被动不单独触发回合技）。",
}
game_actions = asyncio.Lock()
password_jobs = asyncio.Semaphore(3)
recent = OrderedDict()

@app.middleware("http")
async def request_guard(request: Request, call_next):
    path = request.url.path.rstrip("/")
    auth = path in ("/api/register", "/api/login")
    writing = request.method == "POST"
    if writing and request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "请从本站操作"}, status_code=403)
    if writing:
        ip = request.client.host if request.client else "unknown"
        key = (ip, auth)
        now = time.monotonic()
        hits = recent.setdefault(key, deque())
        recent.move_to_end(key)
        if len(recent) > 2048:
            recent.popitem(last=False)
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= (45 if auth else 480):
            return JSONResponse({"detail": "请求过于频繁，请稍后再试"}, status_code=429)
        hits.append(now)
    if auth:
        async with password_jobs:
            response = await call_next(request)
    elif writing or path == "/api/me":
        async with game_actions:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

@app.exception_handler(RequestValidationError)
async def bad_input(request, error):
    return JSONResponse({"detail": "请检查必填项、长度和输入格式"}, status_code=422)

@app.exception_handler(IntegrityError)
async def conflict(request, error):
    return JSONResponse({"detail": "记录已存在，请刷新后核对"}, status_code=409)

# ============ 认证工具 ============

def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, config.PBKDF2_ITER)
    return f"{salt.hex()}:{dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split(":")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), config.PBKDF2_ITER)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def make_token(account_id: int) -> str:
    raw = f"{account_id}:{int(time.time())}:{secrets.token_hex(8)}"
    sig = hmac.new(config.SESSION_KEY, raw.encode(), "sha256").hexdigest()
    return f"{raw}:{sig}"


def parse_token(token: str) -> int:
    try:
        parts = token.split(":")
        if len(parts) != 4:
            raise ValueError
        raw = ":".join(parts[:3])
        expect = hmac.new(config.SESSION_KEY, raw.encode(), "sha256").hexdigest()
        if not hmac.compare_digest(parts[3], expect):
            raise ValueError
        if not 0 <= time.time() - int(parts[1]) < 30 * 86400:
            raise ValueError
        return int(parts[0])
    except Exception:
        raise HTTPException(401, "登录已失效，请重新登录")


def current_account(authorization: str | None = Header(None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "请先登录")
    aid = parse_token(authorization[7:])
    if not db.one("SELECT id FROM accounts WHERE id=%s AND status=1", (aid,)):
        raise HTTPException(401, "请重新登录")
    return aid


def get_char(account_id: int):
    c = db.one("SELECT * FROM characters WHERE account_id=%s", (account_id,))
    if not c:
        raise HTTPException(404, "角色不存在")
    return c


def is_test_account(account_id: int) -> bool:
    """测试账号白名单：精力无限，方便反复试玩。"""
    names = getattr(config, "TEST_ACCOUNTS", set())
    if not names:
        return False
    acc = db.one("SELECT username FROM accounts WHERE id=%s", (account_id,))
    return bool(acc and acc["username"] in names)


def load_state(c: dict) -> dict:
    """组装前端需要的完整角色状态。"""
    d = db.one("SELECT * FROM destinies WHERE code=%s", (c["destiny_code"])) or {}
    r = db.one("SELECT * FROM realms WHERE code=%s", (c["realm_code"])) or {}
    job = db.one("SELECT * FROM jobs WHERE code=%s", (c["job_code"],)) if c["job_code"] else None
    certs = db.many(
        "SELECT cc.*, c.name, c.tier, c.job_code FROM character_certs cc "
        "JOIN certs c ON cc.cert_code=c.code WHERE cc.character_id=%s ORDER BY c.tier, cc.cert_code",
        (c["id"],),
    )
    talents = db.many(
        "SELECT t.* FROM character_talents ct JOIN talents t ON ct.talent_id=t.id "
        "WHERE ct.character_id=%s", (c["id"],),
    )
    equips = db.many(
        "SELECT ce.*, e.name, e.slot, e.rarity, e.base_attack FROM character_equipment ce "
        "JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s", (c["id"],),
    )
    attrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    today = date.today()
    game_day = today if datetime.now().hour >= 5 else today - timedelta(days=1)
    monthly = bool(c["monthly_card_until"] and c["monthly_card_until"] >= today)
    test = is_test_account(c["account_id"])
    e_cap = config.TEST_ENERGY if test else game.max_energy(c["attr_energy"], int(r.get("energy_bonus", 0)), monthly)
    # 当前等级对应的练级场所（可打的最高场所；越级不可，可回头刷低级）
    zone = db.one(
        "SELECT tz.*, m.name AS drop_material_name FROM training_zones tz "
        "LEFT JOIN materials m ON m.code=tz.drop_material_code COLLATE utf8mb4_unicode_ci "
        "WHERE tz.min_level<=%s ORDER BY tz.min_level DESC LIMIT 1",
        (c["level"],),
    )
    zones = db.many(
        "SELECT tz.*, m.name AS drop_material_name FROM training_zones tz "
        "LEFT JOIN materials m ON m.code=tz.drop_material_code COLLATE utf8mb4_unicode_ci ORDER BY tz.min_level"
    )
    zones = [dict(z, unlocked=(c["level"] >= z["min_level"])) for z in zones]
    signed_today = bool(c["last_signin_date"] and c["last_signin_date"] >= game_day)
    return {
        "tradeable": market.inventory(c["id"]),
        "id": c["id"], "name": c["name"], "seed": c["seed"], "gender": c["gender"],
        "level": c["level"], "exp": c["exp"], "exp_next": game.exp_to_next(c["level"]),
        "realm": r.get("name", "实习生"), "realm_code": c["realm_code"],
        "destiny": {"code": d.get("code"), "name": d.get("name", "?"),
                    "intro": d.get("intro_text", ""), "bonus": d.get("bonus_desc", "")},
        "job": job["name"] if job else "实习打工人", "job_code": c["job_code"],
        "attrs": attrs, "derived": game.derived_stats(attrs, energy_cap=e_cap),
        "performance_points": c["performance_points"], "reputation": c["reputation"],
        "current_energy": config.TEST_ENERGY if test else c["current_energy"],
        "max_energy": e_cap, "is_test_account": test,
        "signin_days": c["signin_days"], "signed_today": signed_today,
        "login_days": c["login_days"], "reroll_tickets": c["reroll_tickets"],
        "power_score": c["power_score"],
        "zones": zones, "current_zone": zone,
        "certs": certs, "talents": talents, "equips": equips,
        "salary_mul": float(r.get("salary_mul", 1)),
    }


def check_daily(c: dict):
    """每日 05:00 刷新：精力回满、登录天数+1（上线自动触发）。

    V0.3.1：不再发离线工资、不再重置行动点。
    绩效点只从签到出；修为只在打斗时出；PvP 零修为。
    """
    today = date.today()
    now = datetime.now()
    game_day = today if now.hour >= 5 else today - timedelta(days=1)
    # 测试账号：库内精力也维持无限值（展示层同样按无限处理）
    if is_test_account(c["account_id"]) and c["current_energy"] != config.TEST_ENERGY:
        with db.tx() as cur:
            cur.execute("UPDATE characters SET current_energy=%s WHERE id=%s", (config.TEST_ENERGY, c["id"]))
        return
    need_reset = (c["last_daily_reset"] is None) or (c["last_daily_reset"] < game_day)
    if not need_reset:
        return
    realm = db.one("SELECT * FROM realms WHERE code=%s", (c["realm_code"])) or {}
    monthly = bool(c["monthly_card_until"] and c["monthly_card_until"] >= today)
    e_cap = game.max_energy(c["attr_energy"], int(realm.get("energy_bonus", 0)), monthly)
    with db.tx() as cur:
        cur.execute(
            "UPDATE characters SET current_energy=%s,last_daily_reset=%s,login_days=login_days+1,"
            "last_offline_settle_at=%s WHERE id=%s",
            (e_cap, game_day, now, c["id"]),
        )


def add_exp(cur, c: dict, amount: int):
    """加经验并处理连续升级；升级自动分配属性点、按等级解锁天赋、自动晋升境界。"""
    level, exp = c["level"], c["exp"] + amount
    destiny = db.one("SELECT * FROM destinies WHERE code=%s", (c["destiny_code"]))
    attrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    levels_gained = 0
    while level < 60 and exp >= game.exp_to_next(level):
        exp -= game.exp_to_next(level)
        level += 1
        levels_gained += 1
        attrs = game.allocate_level_points(attrs, destiny, 1)
    # 天赋：每5级从专属池抽1个（不足则补抽）
    pool = db.many("SELECT * FROM talents WHERE pool=%s ORDER BY unlock_level", (destiny["talent_pool"],))
    have = {t["talent_id"] for t in db.many("SELECT talent_id FROM character_talents WHERE character_id=%s", (c["id"],))}
    expected = level // 5
    need = expected - len(have)
    if need > 0 and pool:
        import random
        r = game.rng_for(c["seed"], "talent_unlock")
        for t in r.sample(pool, min(need, len(pool))):
            if t["id"] not in have:
                cur.execute("INSERT IGNORE INTO character_talents(character_id,talent_id) VALUES(%s,%s)", (c["id"], t["id"]))
    # 境界自动晋升
    realm = db.one("SELECT * FROM realms WHERE min_level<=%s ORDER BY min_level DESC LIMIT 1", (level,))
    # 战力重算（装备攻击含锻造加成）
    equip_rows = db.many("SELECT e.base_attack, e.rarity, ce.forge_level FROM character_equipment ce "
                         "JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1", (c["id"],))
    EquipAtk = sum(game.effective_attack(r["base_attack"], r["rarity"], r["forge_level"]) for r in equip_rows)
    cert_n = db.one("SELECT COUNT(*) n FROM character_certs WHERE character_id=%s AND status=1", (c["id"],))["n"]
    ps = game.power_score(level, attrs, cert_n, EquipAtk)
    cur.execute(
        "UPDATE characters SET level=%s,exp=%s,attr_stamina=%s,attr_energy=%s,attr_eloquence=%s,"
        "attr_profession=%s,attr_luck=%s,realm_code=%s,power_score=%s WHERE id=%s",
        (level, exp, attrs["stamina"], attrs["energy"], attrs["eloquence"], attrs["profession"], attrs["luck"],
         realm["code"] if realm else c["realm_code"], ps, c["id"]),
    )
    return levels_gained


# ============ 请求模型 ============

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    nickname: str = Field(default="", max_length=64)


class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class ActionIn(BaseModel):
    pass


class GenderIn(BaseModel):
    gender: int  # 1男 2女


class RerollIn(BaseModel):
    pass


class ForgeIn(BaseModel):
    equipment_id: int


class MarketListIn(BaseModel):
    item_type: str
    item_ref: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=1000000)
    price: int = Field(ge=1, le=1000000000)


class MarketBuyIn(BaseModel):
    listing_id: int


# ============ 认证与角色 ============

@app.post("/api/register")
def register(inp: RegisterIn):
    if len(inp.username) < 3 or len(inp.password) < 6:
        raise HTTPException(400, "账号至少3字符，密码至少6字符")
    with db.tx() as cur:
        cur.execute("SELECT id FROM accounts WHERE username=%s", (inp.username,))
        if cur.fetchone():
            raise HTTPException(400, "账号已存在")
        cur.execute(
            "INSERT INTO accounts(username,password_hash,nickname) VALUES(%s,%s,%s)",
            (inp.username, hash_password(inp.password), inp.nickname or "打工人"),
        )
        aid = cur.lastrowid
        # 零选择开局：系统随机 seed + 命格
        seed = secrets.token_hex(8)
        destinies = db.many("SELECT * FROM destinies ORDER BY sort_order")
        destiny = game.pick_destiny(seed, destinies)
        attrs = game.roll_attributes(seed, destiny)
        names = ["张伟", "李娜", "王强", "赵敏", "陈默", "刘洋", "周杰", "吴悠"]
        r = game.rng_for(seed, "name")
        name = r.choice(names)
        # 初始战力：注册时就算好，否则首场打斗会被越级保护误判打折
        ps = game.power_score(1, attrs, 0, 0)
        cur.execute(
            "INSERT INTO characters(account_id,seed,destiny_code,name,attr_stamina,attr_energy,"
            "attr_eloquence,attr_profession,attr_luck,power_score) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (aid, seed, destiny["code"], name, attrs["stamina"], attrs["energy"],
             attrs["eloquence"], attrs["profession"], attrs["luck"], ps),
        )
    return {"token": make_token(aid), "message": "开局完成"}


@app.post("/api/login")
def login(inp: LoginIn):
    acc = db.one("SELECT * FROM accounts WHERE username=%s AND status=1", (inp.username,))
    if not acc or not verify_password(inp.password, acc["password_hash"]):
        raise HTTPException(401, "账号或密码错误")
    with db.tx() as cur:
        cur.execute("UPDATE accounts SET last_login_at=NOW() WHERE id=%s", (acc["id"],))
    return {"token": make_token(acc["id"])}


@app.get("/api/me")
def me(aid: int = Depends(current_account)):
    c = get_char(aid)
    check_daily(c)
    c = get_char(aid)
    return load_state(c)


@app.post("/api/gender")
def set_gender(inp: GenderIn, aid: int = Depends(current_account)):
    if inp.gender not in (1, 2):
        raise HTTPException(400, "性别只能是 1 或 2")
    with db.tx() as cur:
        cur.execute("UPDATE characters SET gender=%s WHERE account_id=%s", (inp.gender, aid))
    return {"ok": True}


@app.post("/api/reroll")
def reroll(inp: RerollIn, aid: int = Depends(current_account)):
    """改命符：只重抽命格与初始倾向，等级/证书/装备/天赋保留，不回退成长。"""
    c = get_char(aid)
    if c["reroll_tickets"] < 1:
        raise HTTPException(400, "没有改命符（低频道具，做日常或市场获得）")
    seed = c["seed"] + ":" + secrets.token_hex(4)
    destinies = db.many("SELECT * FROM destinies ORDER BY sort_order")
    destiny = game.pick_destiny(seed, destinies)
    attrs = game.roll_attributes(seed, destiny)
    with db.tx() as cur:
        cur.execute(
            "UPDATE characters SET seed=%s,destiny_code=%s,attr_stamina=attr_stamina+%s,"
            "attr_energy=attr_energy+%s,attr_profession=attr_profession+%s,attr_eloquence=attr_eloquence+%s,"
            "attr_luck=attr_luck+%s,reroll_tickets=reroll_tickets-1 WHERE id=%s",
            (seed, destiny["code"], attrs["stamina"] - 10, attrs["energy"] - 10,
             attrs["profession"] - 10, attrs["eloquence"] - 10, attrs["luck"] - 10, c["id"]),
        )
    return {"ok": True, "destiny": destiny["name"], "intro": destiny["intro_text"]}


# ============ 每日签到（V0.3.1：只发货币，零修为） ============

@app.post("/api/signin")
def signin(aid: int = Depends(current_account)):
    """每日签到：只给绩效点（唯一货币来源），7天循环、第7天给材料。严格不给修为。"""
    c = get_char(aid)
    check_daily(c)
    c = get_char(aid)
    today = date.today()
    game_day = today if datetime.now().hour >= 5 else today - timedelta(days=1)
    if c["last_signin_date"] and c["last_signin_date"] >= game_day:
        raise HTTPException(400, "今天已经签过了，明天 5:00 再来")
    # 连签判定：昨天签过则 +1，否则从头算
    yesterday = game_day - timedelta(days=1)
    if c["last_signin_date"] == yesterday:
        day_in_cycle = (c["signin_days"] % 7) + 1
    else:
        day_in_cycle = 1
    realm = db.one("SELECT salary_mul FROM realms WHERE code=%s", (c["realm_code"],))
    reward = game.signin_reward(day_in_cycle, 100, float(realm["salary_mul"]))
    perf = reward["performance"]
    with db.tx() as cur:
        cur.execute(
            "UPDATE characters SET signin_days=%s,last_signin_date=%s,performance_points=performance_points+%s,"
            "total_performance=total_performance+%s WHERE id=%s",
            (day_in_cycle, game_day, perf, perf, c["id"]),
        )
        cur.execute(
            "INSERT INTO points_ledger(character_id,change_type,amount,balance_after) VALUES(%s,'signin',%s,%s)",
            (c["id"], perf, c["performance_points"] + perf),
        )
        cur.execute(
            "INSERT INTO signin_logs(character_id,signin_date,day_in_cycle,perf_gain,bonus_json) VALUES(%s,%s,%s,%s,%s)",
            (c["id"], game_day, day_in_cycle, perf,
             __import__("json").dumps(reward["bonus"]) if reward["bonus"] else None),
        )
        # 第7天额外给材料
        if reward["bonus"] and reward["bonus"].get("material"):
            mcode = reward["bonus"]["material"]
            qty = reward["bonus"]["qty"]
            cur.execute(
                "INSERT INTO character_materials(character_id,material_code,qty) VALUES(%s,%s,%s) "
                "ON DUPLICATE KEY UPDATE qty=qty+%s",
                (c["id"], mcode, qty, qty),
            )
    msg = f"打卡成功！领到 {perf} 绩效。" + (reward["bonus"]["text"] if reward["bonus"] else "")
    return {"ok": True, "gain": {"绩效": perf, "修为": 0}, "day": day_in_cycle, "msg": msg}


@app.get("/api/zones")
def list_zones(aid: int = Depends(current_account)):
    """练级场所列表（唯一修为来源的载体，按等级门槛自动开放）。"""
    c = get_char(aid)
    zones = db.many(
        "SELECT tz.*, m.name AS drop_material_name FROM training_zones tz "
        "LEFT JOIN materials m ON m.code=tz.drop_material_code COLLATE utf8mb4_unicode_ci ORDER BY tz.min_level"
    )
    return [dict(z, unlocked=(c["level"] >= z["min_level"])) for z in zones]


# ============ 证书与职业（考证自然长成职业） ============

@app.get("/api/certs")
def list_certs(aid: int = Depends(current_account)):
    rows = db.many("SELECT * FROM certs ORDER BY job_code,tier,sort_order")
    out = []
    for r in rows:
        scale = None
        for seg in (r["skill_unlock"] or "").split("/"):
            if seg.startswith("主动"):
                sname = seg.split("：", 1)[-1].strip()
                sc = game.SKILL_SCALE.get(sname)
                if sc:
                    scale = {"attr": sc[0], "attr_cn": game.ATTR_CN[sc[0]],
                             "factor": sc[1], "heal": sname == game.HEAL_SKILL}
                break
        out.append(dict(r, skill_desc=SKILL_DESC.get(r["code"], r["skill_unlock"] or ""), scale=scale))
    return out


@app.post("/api/exam/{cert_code}")
def take_exam(cert_code: str, aid: int = Depends(current_account)):
    """考证（V0.3.1）：花绩效点自动通过，取消复习度、不给修为。"""
    c = get_char(aid)
    cert = db.one("SELECT * FROM certs WHERE code=%s", (cert_code,))
    if not cert:
        raise HTTPException(404, "证书不存在")
    row = db.one("SELECT * FROM character_certs WHERE character_id=%s AND cert_code=%s", (c["id"], cert_code))
    if row and row["status"] == 1:
        raise HTTPException(400, "这本证已经拿下了")
    cost = int(cert["exam_cost"])
    if c["performance_points"] < cost:
        raise HTTPException(400, f"绩效点不足（{c['performance_points']}/{cost}），先去签到攒钱")
    with db.tx() as cur:
        cur.execute(
            "INSERT INTO character_certs(character_id,cert_code,review_progress,status,passed_at) "
            "VALUES(%s,%s,100,1,NOW()) ON DUPLICATE KEY UPDATE review_progress=100,status=1,passed_at=NOW()",
            (c["id"], cert_code),
        )
        cur.execute("UPDATE characters SET performance_points=performance_points-%s WHERE id=%s", (cost, c["id"]))
        cur.execute(
            "INSERT INTO points_ledger(character_id,change_type,amount,balance_after) VALUES(%s,'exam',%s,%s)",
            (c["id"], -cost, c["performance_points"] - cost),
        )
        # 入门证 → 自动获得职业方向（零选择）；考证不改修为（修为只从打斗出）
        if cert["is_entry"] and not c["job_code"]:
            cur.execute("UPDATE characters SET job_code=%s WHERE id=%s", (cert["job_code"], c["id"]))
    job_row = db.one("SELECT name FROM jobs WHERE code=%s", (cert["job_code"],)) if cert["job_code"] else None
    job_name = job_row["name"] if job_row else ""
    skill_desc = SKILL_DESC.get(cert_code, cert["skill_unlock"] or "")
    return {"ok": True, "msg": f"叮！花 {cost} 绩效拿下【{cert['name']}】，解锁技能：{skill_desc}",
            "skill": cert["skill_unlock"], "skill_desc": skill_desc, "job": job_name, "cost": cost}


@app.post("/api/change-job/{job_code}")
def change_job(job_code: str, aid: int = Depends(current_account)):
    """转岗：需目标入门证 + 3天冷却，不回退成长（保留职业认同感）。"""
    c = get_char(aid)
    job = db.one("SELECT * FROM jobs WHERE code=%s", (job_code,))
    if not job:
        raise HTTPException(404, "职业方向不存在")
    has = db.one("SELECT id FROM character_certs WHERE character_id=%s AND cert_code=%s AND status=1", (c["id"], job["entry_cert"]))
    if not has:
        raise HTTPException(400, f"需先考下【{job['entry_cert']}】才能转岗")
    if c["last_job_change_at"] and (datetime.now() - c["last_job_change_at"]) < timedelta(days=3):
        raise HTTPException(400, "转岗冷却中（3天）")
    with db.tx() as cur:
        cur.execute("UPDATE characters SET job_code=%s,last_job_change_at=NOW() WHERE id=%s", (job_code, c["id"]))
    return {"ok": True, "msg": f"已转入【{job['name']}】方向。"}


# ============ 精力丹（绩效点买精力，应急补充） ============

PILL_COST = 200      # 一颗精力丹的绩效点价格
PILL_RESTORE = 50    # 一颗回复的精力值


@app.post("/api/energy/pill")
def energy_pill(aid: int = Depends(current_account)):
    """精力丹：花 200 绩效点回 50 精力（不超上限）。每日 5:00 仍自动回满，此为当日应急补充。"""
    c = get_char(aid)
    check_daily(c)
    c = get_char(aid)
    if is_test_account(aid):
        raise HTTPException(400, "测试号精力无限，不用吃丹")
    if c["performance_points"] < PILL_COST:
        raise HTTPException(400, f"绩效点不够，吃一颗精力丹要 {PILL_COST} 点")
    realm = db.one("SELECT energy_bonus FROM realms WHERE code=%s", (c["realm_code"],)) or {}
    monthly = bool(c["monthly_card_until"] and c["monthly_card_until"] >= date.today())
    cap = game.max_energy(c["attr_energy"], int(realm.get("energy_bonus", 0)), monthly)
    restored = min(PILL_RESTORE, cap - c["current_energy"])
    if restored <= 0:
        raise HTTPException(400, "精力已满，不用吃丹")
    with db.tx() as cur:
        cur.execute(
            "UPDATE characters SET performance_points=performance_points-%s, "
            "current_energy=current_energy+%s WHERE id=%s",
            (PILL_COST, restored, c["id"]),
        )
    return {"ok": True, "restored": restored, "cost": PILL_COST,
            "energy": c["current_energy"] + restored, "max_energy": cap,
            "msg": f"吃下精力丹，回复 {restored} 精力（-{PILL_COST} 绩效点）"}


# ============ 战斗与 PvP ============

@app.post("/api/battle")
def battle(zone_code: str | None = None, difficulty: str = "normal", aid: int = Depends(current_account)):
    """场所打斗（V0.3.2）：回合制真实打斗，胜负由武器/技能/五维决定，非战力比大小。"""
    import json
    c = get_char(aid)
    check_daily(c)
    c = get_char(aid)
    # 场所：默认当前等级对应的最高场所；可指定低级场所（回头刷），不可越级
    zone = db.one(
        "SELECT tz.*, m.name AS drop_material_name FROM training_zones tz "
        "LEFT JOIN materials m ON m.code=tz.drop_material_code COLLATE utf8mb4_unicode_ci WHERE tz.code=%s", (zone_code,)
    ) if zone_code else db.one(
        "SELECT tz.*, m.name AS drop_material_name FROM training_zones tz "
        "LEFT JOIN materials m ON m.code=tz.drop_material_code COLLATE utf8mb4_unicode_ci "
        "WHERE tz.min_level<=%s ORDER BY tz.min_level DESC LIMIT 1", (c["level"],)
    )
    if not zone:
        raise HTTPException(404, "练级场所不存在")
    if c["level"] < zone["min_level"]:
        raise HTTPException(400, f"等级不足，需 Lv.{zone['min_level']} 才能进入【{zone['name']}】")
    if difficulty not in game.DIFFICULTY:
        difficulty = "normal"
    diff = game.DIFFICULTY[difficulty]
    is_test = is_test_account(aid)
    if not is_test and c["current_energy"] < zone["energy_cost"]:
        raise HTTPException(400, "精力不足，明天 5:00 回满（或用绩效点买精力丹）")
    equips = db.many("SELECT e.*, ce.forge_level FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1", (c["id"],))
    weapon = equips[0] if equips else None
    weapon_name = (weapon["name"] + (f"+{weapon['forge_level']}" if weapon["forge_level"] else "")) if weapon else "巴掌"
    # 武器实际攻击 = 基础攻击 + 锻造加成（稀有度越高每级加得越多）
    weapon_atk = game.effective_attack(weapon["base_attack"], weapon["rarity"], weapon["forge_level"]) if weapon else 5
    attrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    # 已考下的证书技能（取主动技能名）
    cert_rows = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (c["id"],))
    skills = []
    for row in cert_rows:
        for seg in (row["skill_unlock"] or "").split("/"):
            seg = seg.strip()
            if seg.startswith("主动"):
                skills.append(seg.split("：", 1)[-1].strip())
    # 玩家战斗单位（真实五维 + 武器 + 技能，attrs 供技能属性加成取值）
    player = dict(game.combat_stats(attrs, weapon_attack=weapon_atk, level=c["level"]),
                  name=c["name"], weapon=weapon_name, skills=skills, attrs=attrs)
    # 心魔按场所门槛等级生成（场所最低级），再按所选难度缩放；越高层越强
    zlvl = int(zone["min_level"])
    enemy = dict(game.enemy_stats(zlvl, zone), name=zone["guardian_name"],
                 weapon="办公用品", skills=[], is_foe=True)
    game.apply_difficulty(enemy, difficulty)
    result = game.simulate_battle(player, enemy, c["seed"] + f"@{int(time.time())}")
    is_win = result["win"]
    # 修为：胜负系数 + 越级系数 + 难度系数（战力只做软性折扣，不再直接定胜负）
    power_ratio = min(1.0, c["power_score"] / max(1, zone["recommend_power"]))
    base_exp = game.battle_exp(c["level"], int(zone["exp_factor"]))
    exp = int(base_exp * (1.0 if is_win else 0.6) * max(0.5, power_ratio) * diff["exp"])
    # 逐回合战报存入 reward_json（前端按时间线展示）
    reward = {"rounds": result["rounds"], "hp_me": result["hp_me"], "hp_foe": result["hp_foe"],
              "hp_me_max": result["hp_me_max"], "hp_foe_max": result["hp_foe_max"],
              "rounds_count": result["rounds_count"], "skills": skills}
    r = game.rng_for(c["seed"], f"battle@{int(time.time())}")
    drop = zone["drop_material_code"]
    # 掉落：胜利必掉（困难掉 2 份）；失败按难度概率掉（简单 40% / 普通 50% / 困难 70%）
    drop_qty = diff["win_qty"] if is_win else 1
    got_drop = bool(drop and (is_win or r.random() < diff["lose_drop"]))
    with db.tx() as cur:
        cur.execute(
            "INSERT INTO battle_logs(character_id,battle_type,opponent,is_win,exp_gain,reward_json,report_text) "
            "VALUES(%s,1,%s,%s,%s,%s,%s)",
            (c["id"], zone["name"] + "·" + zone["guardian_name"], int(is_win), exp,
             json.dumps(reward, ensure_ascii=False),
             f"{'胜' if is_win else '负'} · {result['rounds_count']}回合 · 我方剩{result['hp_me']}/{result['hp_me_max']}血"),
        )
        if is_test:
            # 测试账号：不扣精力，始终维持在无限值
            cur.execute("UPDATE characters SET current_energy=%s WHERE id=%s", (config.TEST_ENERGY, c["id"]))
        else:
            cur.execute("UPDATE characters SET current_energy=current_energy-%s WHERE id=%s", (zone["energy_cost"], c["id"]))
        if got_drop:
            cur.execute(
                "INSERT INTO character_materials(character_id,material_code,qty) VALUES(%s,%s,%s) "
                "ON DUPLICATE KEY UPDATE qty=qty+%s",
                (c["id"], drop, drop_qty, drop_qty),
            )
        add_exp(cur, c, exp)
    return {"ok": True, "zone": zone["name"], "guardian": zone["guardian_name"],
            "difficulty": diff["cn"],
            "win": is_win, "exp": exp, "energy_cost": zone["energy_cost"],
            "drop": (zone.get("drop_material_name") or drop) if got_drop else None,
            "drop_code": drop if got_drop else None, "drop_qty": drop_qty if got_drop else 0,
            "result": result,
            "msg": f"{'打赢' if is_win else '不敌'}【{zone['guardian_name']}】（{diff['cn']}），{result['rounds_count']}回合，修为 +{exp}"}


@app.get("/api/battles")
def list_battles(aid: int = Depends(current_account)):
    c = get_char(aid)
    return db.many("SELECT * FROM battle_logs WHERE character_id=%s ORDER BY created_at DESC LIMIT 50", (c["id"],))


@app.post("/api/pvp")
def pvp(aid: int = Depends(current_account)):
    """PvP 切磋（V0.3.2）：真实回合制打斗，严格 0 修为，只给声望。"""
    import json
    c = get_char(aid)
    # 优先找其他玩家的镜像（同级附近），否则用同级合成对手
    other = db.one(
        "SELECT c.*, a.nickname FROM characters c JOIN accounts a ON c.account_id=a.id "
        "WHERE c.id<>%s AND c.level BETWEEN %s AND %s ORDER BY RAND() LIMIT 1",
        (c["id"], max(1, c["level"] - 3), c["level"] + 3),
    )
    if other:
        opp_name = other["nickname"] or other["name"]
        oattrs = {k: other[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
        oeq = db.one("SELECT e.base_attack, e.rarity, ce.forge_level FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1 LIMIT 1", (other["id"],))
        oskill = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (other["id"],))
        o_skills = [s["skill_unlock"].split("：")[-1].strip() for s in oskill if (s["skill_unlock"] or "").startswith("主动")]
        enemy = dict(game.combat_stats(oattrs, weapon_attack=(game.effective_attack(oeq["base_attack"], oeq["rarity"], oeq["forge_level"]) if oeq else 5), level=other["level"]),
                     name=opp_name, weapon="随身家伙", skills=o_skills, is_foe=True, attrs=oattrs)
    else:
        # 无其他玩家：合成同级对手（略弱于玩家）
        a = {k: max(1, int(c[f"attr_{k}"] * 0.85)) for k in ("stamina", "energy", "eloquence", "profession", "luck")}
        enemy = dict(game.combat_stats(a, weapon_attack=5 + c["level"], level=c["level"]),
                     name="镜像打工人", weapon="办公用品", skills=[], is_foe=True, attrs=a)
    # 玩家战斗单位
    p_weapon = db.one("SELECT e.name, e.base_attack, e.rarity, ce.forge_level FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1 LIMIT 1", (c["id"],))
    pattrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    pcert = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (c["id"],))
    p_skills = [s["skill_unlock"].split("：")[-1].strip() for s in pcert if (s["skill_unlock"] or "").startswith("主动")]
    player = dict(game.combat_stats(pattrs, weapon_attack=(game.effective_attack(p_weapon["base_attack"], p_weapon["rarity"], p_weapon["forge_level"]) if p_weapon else 5), level=c["level"]),
                  name=c["name"], weapon=(p_weapon["name"] if p_weapon else "巴掌"), skills=p_skills, attrs=pattrs)
    result = game.simulate_battle(player, enemy, c["seed"] + f"@pvp@{int(time.time())}")
    is_win = result["win"]
    rep = 20 if is_win else 8
    reward = {"rounds": result["rounds"], "hp_me": result["hp_me"], "hp_foe": result["hp_foe"],
              "hp_me_max": result["hp_me_max"], "hp_foe_max": result["hp_foe_max"],
              "rounds_count": result["rounds_count"], "reputation": rep}
    with db.tx() as cur:
        # exp_gain 硬编码 0：PvP 无论输赢都不给一丝修为（服务端强制，防误改）
        cur.execute(
            "INSERT INTO battle_logs(character_id,battle_type,opponent,is_win,exp_gain,reward_json,report_text) "
            "VALUES(%s,2,%s,%s,0,%s,%s)",
            (c["id"], enemy["name"], int(is_win), json.dumps(reward, ensure_ascii=False),
             f"{'胜' if is_win else '负'} · {result['rounds_count']}回合 · 声望+{rep} · 0修为"),
        )
        cur.execute("UPDATE characters SET reputation=reputation+%s WHERE id=%s", (rep, c["id"]))
    return {"ok": True, "opponent": enemy["name"], "win": is_win,
            "reputation": rep, "exp": 0, "result": result,
            "msg": f"切磋【{enemy['name']}】{'胜' if is_win else '负'}，{result['rounds_count']}回合，声望+{rep}（0修为）"}


# ============ 装备与锻造（确定性） ============

@app.get("/api/equipment")
def list_equipment():
    return db.many("SELECT * FROM equipment ORDER BY slot,rarity")


@app.post("/api/forge")
def forge(inp: ForgeIn, aid: int = Depends(current_account)):
    """确定性锻造：材料+绩效点 → 稳定升级，无洗练赌性。"""
    c = get_char(aid)
    eq = db.one("SELECT * FROM equipment WHERE id=%s", (inp.equipment_id,))
    if not eq:
        raise HTTPException(404, "装备不存在")
    owned = db.one("SELECT * FROM character_equipment WHERE character_id=%s AND equipment_id=%s", (c["id"], eq["id"]))
    if not owned:
        raise HTTPException(400, "尚未拥有这件装备")
    if not eq["forge_material"]:
        raise HTTPException(400, "此装备不可锻造")
    mat = db.one("SELECT qty FROM character_materials WHERE character_id=%s AND material_code=%s", (c["id"], eq["forge_material"]))
    if not mat or mat["qty"] < 1:
        raise HTTPException(400, f"材料不足：{eq['forge_material']}")
    if c["performance_points"] < eq["forge_cost"]:
        raise HTTPException(400, "绩效点不足")
    with db.tx() as cur:
        market.require_unlisted(cur, c["id"], owned["id"])
        cur.execute("UPDATE character_materials SET qty=qty-1 WHERE character_id=%s AND material_code=%s", (c["id"], eq["forge_material"]))
        cur.execute("UPDATE character_equipment SET forge_level=forge_level+1 WHERE id=%s", (owned["id"],))
        cur.execute("UPDATE characters SET performance_points=performance_points-%s WHERE id=%s", (eq["forge_cost"], c["id"]))
        cur.execute("INSERT INTO points_ledger(character_id,change_type,amount,balance_after) VALUES(%s,'forge',%s,%s)", (c["id"], -eq["forge_cost"], c["performance_points"] - eq["forge_cost"]))
    per = game.FORGE_ATK_PER_LEVEL.get(int(eq["rarity"] or 1), 4)
    new_lv = int(owned["forge_level"]) + 1
    return {"ok": True, "msg": f"【{eq['name']}】锻造 +{new_lv}：攻击 +{per}（{eq['base_attack']} → {game.effective_attack(eq['base_attack'], eq['rarity'], new_lv)}），每级稳定 +{per}。"}


@app.post("/api/equip/{ce_id}")
def equip(ce_id: int, aid: int = Depends(current_account)):
    c = get_char(aid)
    with db.tx() as cur:
        market.require_unlisted(cur, c["id"], ce_id)
        cur.execute("SELECT id FROM character_equipment WHERE id=%s AND character_id=%s", (ce_id,c["id"]))
        if not cur.fetchone():
            raise HTTPException(400, "当前角色未持有这件装备")
        cur.execute("UPDATE character_equipment SET is_equipped=0 WHERE character_id=%s", (c["id"],))
        cur.execute("UPDATE character_equipment SET is_equipped=1 WHERE id=%s AND character_id=%s", (ce_id, c["id"]))
    return {"ok": True}


# ============ 剧情连载 / 称号 / 排行榜 / 台账 ============

@app.get("/api/story")
def story(aid: int = Depends(current_account)):
    c = get_char(aid)
    arcs = db.many("SELECT * FROM story_arcs")
    out = []
    for a in arcs:
        prog = db.one("SELECT unlocked_ep FROM character_story_progress WHERE character_id=%s AND arc_code=%s", (c["id"], a["code"]))
        eps = db.many("SELECT ep_no,day_offset,text FROM story_episodes WHERE arc_code=%s ORDER BY ep_no", (a["code"],))
        out.append({"code": a["code"], "title": a["title"], "unlocked": prog["unlocked_ep"] if prog else 0, "episodes": eps})
    return out


@app.post("/api/story/advance/{arc_code}")
def advance_story(arc_code: str, aid: int = Depends(current_account)):
    """按日推进连载（线性，不选择）。"""
    c = get_char(aid)
    prog = db.one("SELECT * FROM character_story_progress WHERE character_id=%s AND arc_code=%s", (c["id"], arc_code))
    cur_ep = prog["unlocked_ep"] if prog else 0
    nxt = db.one("SELECT * FROM story_episodes WHERE arc_code=%s AND ep_no=%s", (arc_code, cur_ep + 1))
    if not nxt:
        raise HTTPException(400, "这本连载已追完")
    with db.tx() as cur:
        cur.execute("INSERT INTO character_story_progress(character_id,arc_code,unlocked_ep) VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE unlocked_ep=%s", (c["id"], arc_code, cur_ep + 1, cur_ep + 1))
        cur.execute("UPDATE characters SET reputation=reputation+%s WHERE id=%s", (20, c["id"]))
    return {"ok": True, "ep_no": nxt["ep_no"], "text": nxt["text"]}


@app.get("/api/titles")
def titles(aid: int = Depends(current_account)):
    c = get_char(aid)
    return db.many("SELECT t.*,ct.unlocked_at FROM titles t LEFT JOIN character_titles ct ON ct.title_code=t.code AND ct.character_id=%s ORDER BY t.code", (c["id"],))


@app.get("/api/leaderboard")
def leaderboard(aid: int = Depends(current_account)):
    return db.many(
        "SELECT c.name, c.destiny_code, d.name AS destiny_name, c.level, c.power_score, c.reputation "
        "FROM characters c LEFT JOIN destinies d ON d.code=c.destiny_code "
        "ORDER BY c.power_score DESC LIMIT 20"
    )


@app.get("/api/ledger")
def ledger(aid: int = Depends(current_account)):
    c = get_char(aid)
    with db.query() as cur:
        cur.execute("SELECT * FROM v_growth_ledger WHERE character_id=%s", (c["id"],))
        return cur.fetchone()


# ============ 跳蚤市场（玩家间买卖） ============

@app.get("/api/warehouse")
def warehouse(aid: int = Depends(current_account)):
    """材料仓库：全部家当（材料/外观/未装备法宝）+ 我的在售挂单，统一在此挂单上市场。"""
    c = get_char(aid)
    mats = db.many(
        "SELECT cm.material_code AS code, m.name, m.desc_text, cm.qty, m.is_tradeable "
        "FROM character_materials cm JOIN materials m ON m.code=cm.material_code "
        "WHERE cm.character_id=%s AND cm.qty>0 "
        "ORDER BY m.is_tradeable DESC, cm.qty DESC", (c["id"],),
    )
    items = db.many(
        "SELECT ci.item_code AS code, i.name, i.desc_text, ci.qty, i.tradeable AS is_tradeable "
        "FROM character_items ci JOIN items i ON i.code=ci.item_code "
        "WHERE ci.character_id=%s AND ci.qty>0 "
        "ORDER BY i.tradeable DESC, ci.qty DESC", (c["id"],),
    )
    equips = db.many(
        "SELECT ce.id, e.name, e.slot, e.rarity, e.base_attack, ce.forge_level "
        "FROM character_equipment ce JOIN equipment e ON e.id=ce.equipment_id "
        "WHERE ce.character_id=%s AND ce.is_equipped=0 ORDER BY ce.id DESC", (c["id"],),
    )
    listings = db.many(
        "SELECT ml.id, ml.item_type, ml.item_ref, ml.quantity, ml.price, ml.listed_at, "
        "CASE ml.item_type "
        "  WHEN 'material' THEN (SELECT name FROM materials WHERE code=ml.item_ref) "
        "  WHEN 'appearance' THEN (SELECT name FROM items WHERE code=ml.item_ref) "
        "  WHEN 'equipment' THEN (SELECT name FROM equipment WHERE id=CAST(ml.item_ref AS UNSIGNED)) "
        "END AS item_name "
        "FROM market_listings ml WHERE ml.seller_id=%s AND ml.status=1 "
        "ORDER BY ml.listed_at DESC", (c["id"],),
    )
    return {"materials": mats, "items": items, "equips": equips, "listings": listings}


@app.get("/api/market")
def market_list(aid: int = Depends(current_account)):
    return db.many(
        "SELECT ml.*, c.name seller_name, "
        "CASE ml.item_type "
        "  WHEN 'material' THEN (SELECT name FROM materials WHERE code=ml.item_ref) "
        "  WHEN 'appearance' THEN (SELECT name FROM items WHERE code=ml.item_ref) "
        "  WHEN 'equipment' THEN (SELECT name FROM equipment WHERE id=CAST(ml.item_ref AS UNSIGNED)) "
        "END AS item_name "
        "FROM market_listings ml JOIN characters c ON ml.seller_id=c.id "
        "WHERE ml.status=1 ORDER BY ml.listed_at DESC LIMIT 50"
    )


@app.post("/api/market/list")
def market_list_item(inp: MarketListIn, aid: int = Depends(current_account)):
    c = get_char(aid)
    if inp.item_type not in ("equipment", "material", "appearance"):
        raise HTTPException(400, "禁止交易命格/资质/证书")
    if inp.price <= 0:
        raise HTTPException(400, "价格必须为正")
    with db.tx() as cur:
        ref = market.reserve(cur,c["id"],inp)
        cur.execute("INSERT INTO market_listings(seller_id,item_type,item_ref,quantity,price) VALUES(%s,%s,%s,%s,%s)", (c["id"], inp.item_type, ref, inp.quantity, inp.price))
    return {"ok": True, "msg": "已挂单。"}


@app.post("/api/market/buy")
def market_buy(inp: MarketBuyIn, aid: int = Depends(current_account)):
    c = get_char(aid)
    market.settle(inp.listing_id,c["id"])
    return {"ok": True, "msg": "成交！物品已入账。"}


@app.post("/api/market/cancel/{listing_id}")
def market_cancel(listing_id: int, aid: int = Depends(current_account)):
    market.settle(listing_id,get_char(aid)["id"],cancel=True)
    return {"ok": True, "msg": "已撤单，物品已退还。"}


# ============ 工位模块（农场式挂机打工） ============

WEALTH_MULT_MAX = 0.5     # 财富倍率上限：A12 最高比基础多 50%
COFFEE_X2 = 2             # 咖啡增益：收获×2
WHIP_COST_ENERGY = 2      # 鞭打一次消耗精力
WHIP_REDUCE_MIN = 10      # 鞭打一次加速分钟数


def wealth_info(c: dict) -> dict:
    """按累计绩效定位财富等级 A1-A12。"""
    rows = db.many("SELECT * FROM wealth_levels ORDER BY sort_order")
    total = c["total_performance"] or 0
    cur = rows[0]
    nxt = None
    for i, w in enumerate(rows):
        if total >= w["min_performance"]:
            cur = w
            nxt = rows[i + 1] if i + 1 < len(rows) else None
    return {
        "code": cur["code"], "name": cur["name"], "sort": cur["sort_order"],
        "total": total, "slot_count": cur["workstation_count"],
        "next": ({"code": nxt["code"], "name": nxt["name"],
                  "min_performance": nxt["min_performance"],
                  "remain": nxt["min_performance"] - total} if nxt else None),
        "mult": round(1.0 + WEALTH_MULT_MAX * (cur["sort_order"] - 1) / 11, 4),
    }


def ensure_slots(cid: int, count: int):
    """按财富等级补齐工位行（新增等级自动多出工位）。"""
    have = {r["slot_no"] for r in db.many(
        "SELECT slot_no FROM character_workstations WHERE character_id=%s", (cid,))}
    with db.tx() as cur:
        for n in range(1, count + 1):
            if n not in have:
                cur.execute(
                    "INSERT IGNORE INTO character_workstations(character_id,slot_no) VALUES(%s,%s)",
                    (cid, n))


def slot_view(row: dict, works: dict, winfo: dict, now: datetime) -> dict:
    """工位行 → 前端视图（动态判定 working/done）。"""
    out = {"id": row["id"], "slot_no": row["slot_no"], "status": "idle",
           "coffee_used": bool(row["coffee_used"]), "whip_count": row["whip_count"]}
    if row["work_code"] and row["finish_at"]:
        wk = works[row["work_code"]]
        out["work"] = {"code": wk["code"], "name": wk["name"], "icon": wk["icon"],
                       "duration_minutes": wk["duration_minutes"]}
        out["reward_est"] = int(round(wk["base_reward"] * winfo["mult"] *
                                      (COFFEE_X2 if row["coffee_used"] else 1)))
        remain = int((row["finish_at"] - now).total_seconds())
        if remain <= 0:
            out["status"] = "done"
        else:
            out["status"] = "working"
            out["remain_seconds"] = remain
            total_sec = wk["duration_minutes"] * 60
            out["progress"] = min(100, max(0, round((1 - remain / total_sec) * 100)))
    return out


@app.get("/api/workstation")
def workstation(aid: int = Depends(current_account)):
    c = get_char(aid)
    winfo = wealth_info(c)
    ensure_slots(c["id"], winfo["slot_count"])
    works = {w["code"]: w for w in db.many("SELECT * FROM work_types")}
    rows = db.many("SELECT * FROM character_workstations WHERE character_id=%s ORDER BY slot_no", (c["id"],))
    now = datetime.now()
    coffee = db.one("SELECT qty FROM character_materials WHERE character_id=%s AND material_code='coffee_bean'", (c["id"],))
    return {
        "wealth": winfo,
        "slots": [slot_view(r, works, winfo, now) for r in rows],
        "works": sorted(works.values(), key=lambda w: w["duration_minutes"]),
        "coffee_qty": coffee["qty"] if coffee else 0,
        "mult_step": WEALTH_MULT_MAX,
    }


class WorkStartIn(BaseModel):
    work_code: str


def _own_slot(c: dict, slot_id: int) -> dict:
    row = db.one("SELECT * FROM character_workstations WHERE id=%s AND character_id=%s", (slot_id, c["id"]))
    if not row:
        raise HTTPException(404, "工位不存在")
    return row


@app.post("/api/work/start/{slot_id}")
def work_start(slot_id: int, inp: WorkStartIn, aid: int = Depends(current_account)):
    c = get_char(aid)
    winfo = wealth_info(c)
    ensure_slots(c["id"], winfo["slot_count"])
    row = _own_slot(c, slot_id)
    if row["work_code"]:
        raise HTTPException(400, "这个工位正在干活，先收获再接新活")
    wk = db.one("SELECT * FROM work_types WHERE code=%s", (inp.work_code,))
    if not wk:
        raise HTTPException(404, "工种不存在")
    if winfo["sort"] < wk["min_wealth"]:
        need = db.one("SELECT name FROM wealth_levels WHERE sort_order=%s", (wk["min_wealth"],))
        raise HTTPException(400, f"【{wk['name']}】需要财富等级 {need['name']}（{wk['min_wealth']} 级）才接得动")
    now = datetime.now()
    with db.tx() as cur:
        cur.execute(
            "UPDATE character_workstations SET work_code=%s,started_at=%s,finish_at=%s,"
            "coffee_used=0,whip_count=0 WHERE id=%s",
            (wk["code"], now, now + timedelta(minutes=wk["duration_minutes"]), slot_id))
    return {"ok": True, "msg": f"开工！【{wk['name']}】预计 {wk['duration_minutes']} 分钟完工，"
                               f"预计收获 {int(round(wk['base_reward'] * winfo['mult']))} 绩效。"}


@app.post("/api/work/collect/{slot_id}")
def work_collect(slot_id: int, aid: int = Depends(current_account)):
    c = get_char(aid)
    winfo = wealth_info(c)
    row = _own_slot(c, slot_id)
    if not row["work_code"] or not row["finish_at"]:
        raise HTTPException(400, "这个工位还没接活")
    now = datetime.now()
    if row["finish_at"] > now:
        remain = int((row["finish_at"] - now).total_seconds() // 60) + 1
        raise HTTPException(400, f"还没干完，还差约 {remain} 分钟（鞭打可以加速）")
    wk = db.one("SELECT * FROM work_types WHERE code=%s", (row["work_code"],))
    gain = int(round(wk["base_reward"] * winfo["mult"] *
                     (COFFEE_X2 if row["coffee_used"] else 1)))
    with db.tx() as cur:
        cur.execute("UPDATE characters SET performance_points=performance_points+%s,"
                    "total_performance=total_performance+%s WHERE id=%s",
                    (gain, gain, c["id"]))
        cur.execute("INSERT INTO points_ledger(character_id,change_type,amount,balance_after) "
                    "VALUES(%s,'work',%s,%s)", (c["id"], gain, c["performance_points"] + gain))
        cur.execute("UPDATE character_workstations SET work_code=NULL,started_at=NULL,finish_at=NULL,"
                    "coffee_used=0,whip_count=0 WHERE id=%s", (slot_id,))
    bonus = "，咖啡生效奖金翻倍！☕" if row["coffee_used"] else ""
    return {"ok": True, "gain": gain, "msg": f"💰【{wk['name']}】发奖金 +{gain}{bonus}"}


@app.post("/api/work/coffee/{slot_id}")
def work_coffee(slot_id: int, aid: int = Depends(current_account)):
    c = get_char(aid)
    row = _own_slot(c, slot_id)
    if not row["work_code"]:
        raise HTTPException(400, "工位没在干活，咖啡给谁喝？")
    if row["coffee_used"]:
        raise HTTPException(400, "这个工位已经灌过咖啡了，一杯管一单")
    stock = db.one("SELECT qty FROM character_materials WHERE character_id=%s AND material_code='coffee_bean'", (c["id"],))
    if not stock or stock["qty"] < 1:
        raise HTTPException(400, "咖啡豆不够了，去「茶水间」练级打几颗")
    with db.tx() as cur:
        cur.execute("UPDATE character_materials SET qty=qty-1 WHERE character_id=%s AND material_code='coffee_bean'", (c["id"],))
        cur.execute("UPDATE character_workstations SET coffee_used=1 WHERE id=%s", (slot_id,))
    return {"ok": True, "msg": "☕ 灌下一杯双倍浓缩，这一单收获 ×2！"}


@app.post("/api/work/whip/{slot_id}")
def work_whip(slot_id: int, aid: int = Depends(current_account)):
    c = get_char(aid)
    row = _own_slot(c, slot_id)
    if not row["work_code"]:
        raise HTTPException(400, "工位没在干活，别鞭尸")
    now = datetime.now()
    if row["finish_at"] <= now:
        raise HTTPException(400, "已经干完了，直接收获就行")
    if c["current_energy"] < WHIP_COST_ENERGY:
        raise HTTPException(400, f"精力不足，鞭一次要 {WHIP_COST_ENERGY} 精力")
    new_finish = row["finish_at"] - timedelta(minutes=WHIP_REDUCE_MIN)
    with db.tx() as cur:
        cur.execute("UPDATE characters SET current_energy=current_energy-%s WHERE id=%s",
                    (WHIP_COST_ENERGY, c["id"]))
        cur.execute("UPDATE character_workstations SET finish_at=%s,whip_count=whip_count+1 WHERE id=%s",
                    (new_finish, slot_id))
    remain = int((new_finish - now).total_seconds())
    done_now = remain <= 0
    return {"ok": True, "done_now": done_now, "remain_seconds": max(0, remain),
            "msg": "🪢 抽了一鞭子，进度提前 10 分钟！" + ("已经完工，快去收获！" if done_now else
                   f"还剩约 {remain // 60 + 1} 分钟完工。")}


@app.post("/api/work/fire/{slot_id}")
def work_fire(slot_id: int, aid: int = Depends(current_account)):
    """炒鱿鱼：把工位上干到一半的活直接铲掉，不结算（铲除语义，咖啡不退）。"""
    c = get_char(aid)
    row = _own_slot(c, slot_id)
    if not row["work_code"]:
        raise HTTPException(400, "工位本来就没活，炒不了")
    now = datetime.now()
    if row["finish_at"] <= now:
        raise HTTPException(400, "已经干完了，收获不香吗？别炒了")
    wk = db.one("SELECT name FROM work_types WHERE code=%s", (row["work_code"],))
    with db.tx() as cur:
        cur.execute("UPDATE character_workstations SET work_code=NULL,started_at=NULL,finish_at=NULL,"
                    "coffee_used=0,whip_count=0 WHERE id=%s", (slot_id,))
    note = "，这杯咖啡算是白灌了 ☹️" if row["coffee_used"] else ""
    return {"ok": True, "msg": f"🪓 已把【{wk['name']}】炒了，工位 {row['slot_no']} 恢复空闲，本单绩效不结算{note}"}


# ---- 一键批量操作 ----

def _slots_of(c: dict) -> list:
    return db.many("SELECT * FROM character_workstations WHERE character_id=%s ORDER BY slot_no", (c["id"],))


@app.post("/api/work/collect_all")
def work_collect_all(aid: int = Depends(current_account)):
    """一键发奖金：所有完工工位一起结算。"""
    c = get_char(aid)
    winfo = wealth_info(c)
    now = datetime.now()
    done = [r for r in _slots_of(c) if r["work_code"] and r["finish_at"] and r["finish_at"] <= now]
    if not done:
        raise HTTPException(400, "没有完工的活，发了寂寞")
    total, count, names = 0, 0, []
    with db.tx() as cur:
        for r in done:
            wk = db.one("SELECT * FROM work_types WHERE code=%s", (r["work_code"],))
            gain = int(round(wk["base_reward"] * winfo["mult"] * (COFFEE_X2 if r["coffee_used"] else 1)))
            cur.execute("UPDATE characters SET performance_points=performance_points+%s,"
                        "total_performance=total_performance+%s WHERE id=%s", (gain, gain, c["id"]))
            cur.execute("INSERT INTO points_ledger(character_id,change_type,amount,balance_after) "
                        "VALUES(%s,'work',%s,%s)", (c["id"], gain, c["performance_points"] + total + gain))
            cur.execute("UPDATE character_workstations SET work_code=NULL,started_at=NULL,finish_at=NULL,"
                        "coffee_used=0,whip_count=0 WHERE id=%s", (r["id"],))
            total += gain
            count += 1
            names.append(wk["name"])
    dbl = "（含咖啡翻倍）" if any(r["coffee_used"] for r in done) else ""
    return {"ok": True, "count": count, "gain": total,
            "msg": f"💰 给 {count} 个工位发了奖金{dbl}，共 +{total} 绩效：{'、'.join(names[:5])}{'等' if count > 5 else ''}"}


@app.post("/api/work/coffee_all")
def work_coffee_all(aid: int = Depends(current_account)):
    """一键喝咖啡：给所有没灌咖啡的在干工位各灌一杯（有多少豆灌多少）。"""
    c = get_char(aid)
    stock = db.one("SELECT qty FROM character_materials WHERE character_id=%s AND material_code='coffee_bean'", (c["id"],))
    beans = stock["qty"] if stock else 0
    if beans < 1:
        raise HTTPException(400, "咖啡豆不够了，去「茶水间」练级打几颗")
    targets = [r for r in _slots_of(c) if r["work_code"] and not r["coffee_used"]]
    if not targets:
        raise HTTPException(400, "所有在干的工位都已经灌过咖啡了")
    n = 0
    with db.tx() as cur:
        for r in targets:
            if n >= beans:
                break
            cur.execute("UPDATE character_materials SET qty=qty-1 WHERE character_id=%s AND material_code='coffee_bean'", (c["id"],))
            cur.execute("UPDATE character_workstations SET coffee_used=1 WHERE id=%s", (r["id"],))
            n += 1
    if n < len(targets):
        return {"ok": True, "count": n, "msg": f"☕ 灌了 {n} 杯（咖啡豆只剩 {n} 颗），这些单收获 ×2；其余 {len(targets)-n} 个没豆了"}
    return {"ok": True, "count": n, "msg": f"☕ 给 {n} 个在干的工位各灌了一杯双倍浓缩，收获全部 ×2！"}


@app.post("/api/work/whip_all")
def work_whip_all(aid: int = Depends(current_account)):
    """一键鞭打：给所有在干工位各抽一鞭（每鞭 -10 分钟、耗 2 精力，精力不够为止）。"""
    c = get_char(aid)
    targets = [r for r in _slots_of(c)
               if r["work_code"] and r["finish_at"] and r["finish_at"] > datetime.now()]
    if not targets:
        raise HTTPException(400, "没有正在干活的工位可鞭")
    n = 0
    with db.tx() as cur:
        for r in targets:
            row = db.one("SELECT current_energy FROM characters WHERE id=%s", (c["id"],))
            if row["current_energy"] < WHIP_COST_ENERGY:
                break
            cur.execute("UPDATE characters SET current_energy=current_energy-%s WHERE id=%s",
                        (WHIP_COST_ENERGY, c["id"]))
            cur.execute("UPDATE character_workstations SET finish_at=finish_at-INTERVAL %s MINUTE,"
                        "whip_count=whip_count+1 WHERE id=%s", (WHIP_REDUCE_MIN, r["id"]))
            n += 1
    msg = f"🪢 给 {n} 个工位各抽了一鞭，每单提前 {WHIP_REDUCE_MIN} 分钟（耗 {n*WHIP_COST_ENERGY} 精力）"
    if n < len(targets):
        msg += f"；{len(targets)-n} 个因精力不足没鞭成"
    return {"ok": True, "count": n, "msg": msg + "！"}


@app.post("/api/work/fire_all")
def work_fire_all(aid: int = Depends(current_account)):
    """一键炒鱿鱼：把所有干到一半的活全铲掉（完工的不动，等着发奖金）。"""
    c = get_char(aid)
    now = datetime.now()
    targets = [r for r in _slots_of(c) if r["work_code"] and r["finish_at"] and r["finish_at"] > now]
    if not targets:
        raise HTTPException(400, "没有干到一半的活可炒")
    wasted_coffee = sum(1 for r in targets if r["coffee_used"])
    with db.tx() as cur:
        for r in targets:
            cur.execute("UPDATE character_workstations SET work_code=NULL,started_at=NULL,finish_at=NULL,"
                        "coffee_used=0,whip_count=0 WHERE id=%s", (r["id"],))
    note = f"，{wasted_coffee} 杯咖啡白灌了 ☹️" if wasted_coffee else ""
    return {"ok": True, "count": len(targets),
            "msg": f"🪓 一口气炒了 {len(targets)} 个工位的鱿鱼，全部恢复空闲，绩效不结算{note}"}


@app.post("/api/work/start_all")
def work_start_all(inp: WorkStartIn, aid: int = Depends(current_account)):
    """一键接活：所有空闲工位接同一份工（等级不够的自动跳过）。"""
    c = get_char(aid)
    winfo = wealth_info(c)
    ensure_slots(c["id"], winfo["slot_count"])
    wk = db.one("SELECT * FROM work_types WHERE code=%s", (inp.work_code,))
    if not wk:
        raise HTTPException(404, "工种不存在")
    idle = [r for r in _slots_of(c) if not r["work_code"]]
    if not idle:
        raise HTTPException(400, "没有空闲工位，先发奖金或炒鱿鱼腾地方")
    now = datetime.now()
    n, skipped = 0, 0
    with db.tx() as cur:
        for r in idle:
            if winfo["sort"] < wk["min_wealth"]:
                skipped += 1
                continue
            cur.execute("UPDATE character_workstations SET work_code=%s,started_at=%s,finish_at=%s,"
                        "coffee_used=0,whip_count=0 WHERE id=%s",
                        (wk["code"], now, now + timedelta(minutes=wk["duration_minutes"]), r["id"]))
            n += 1
    if n == 0:
        need = db.one("SELECT name FROM wealth_levels WHERE sort_order=%s", (wk["min_wealth"],))
        raise HTTPException(400, f"【{wk['name']}】需要财富等级 {need['name']}（{wk['min_wealth']} 级），一个工位都接不动")
    low = f"（{skipped} 个低级工位跳过）" if skipped else ""
    return {"ok": True, "count": n,
            "msg": f"📋 {n} 个空闲工位全部接下【{wk['name']}】{low}，预计 {wk['duration_minutes']} 分钟后发奖金"}


@app.get("/api/health")
def health():
    if not db.one("SELECT code FROM training_zones LIMIT 1"):
        raise HTTPException(503, "数据尚未就绪")
    return {"ok": True, "service": "证道打工人"}


dist = config.BASE_DIR.parent / "web" / "dist"
if (dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    @app.get("/disguise")
    def frontend():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/play")
    @app.get("/play/")
    def old_bookmark():
        return RedirectResponse("/", status_code=302)
