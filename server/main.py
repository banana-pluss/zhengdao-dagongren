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
        "SELECT * FROM training_zones WHERE min_level<=%s ORDER BY min_level DESC LIMIT 1",
        (c["level"],),
    )
    zones = db.many("SELECT * FROM training_zones ORDER BY min_level")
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
    # 战力重算
    EquipAtk = db.one("SELECT COALESCE(SUM(e.base_attack),0) a FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1", (c["id"],))["a"]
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
            "UPDATE characters SET signin_days=%s,last_signin_date=%s,performance_points=performance_points+%s WHERE id=%s",
            (day_in_cycle, game_day, perf, c["id"]),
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
    zones = db.many("SELECT * FROM training_zones ORDER BY min_level")
    return [dict(z, unlocked=(c["level"] >= z["min_level"])) for z in zones]


# ============ 证书与职业（考证自然长成职业） ============

@app.get("/api/certs")
def list_certs(aid: int = Depends(current_account)):
    return db.many("SELECT * FROM certs ORDER BY job_code,tier,sort_order")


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
    job_name = cert["job_code"] or ""
    return {"ok": True, "msg": f"叮！花 {cost} 绩效拿下【{cert['name']}】，解锁技能。", "skill": cert["skill_unlock"], "job": job_name, "cost": cost}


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


# ============ 战斗与 PvP ============

@app.post("/api/battle")
def battle(zone_code: str | None = None, aid: int = Depends(current_account)):
    """场所打斗（V0.3.2）：回合制真实打斗，胜负由武器/技能/五维决定，非战力比大小。"""
    import json
    c = get_char(aid)
    check_daily(c)
    c = get_char(aid)
    # 场所：默认当前等级对应的最高场所；可指定低级场所（回头刷），不可越级
    zone = db.one("SELECT * FROM training_zones WHERE code=%s", (zone_code,)) if zone_code else \
           db.one("SELECT * FROM training_zones WHERE min_level<=%s ORDER BY min_level DESC LIMIT 1", (c["level"],))
    if not zone:
        raise HTTPException(404, "练级场所不存在")
    if c["level"] < zone["min_level"]:
        raise HTTPException(400, f"等级不足，需 Lv.{zone['min_level']} 才能进入【{zone['name']}】")
    is_test = is_test_account(aid)
    if not is_test and c["current_energy"] < zone["energy_cost"]:
        raise HTTPException(400, "精力不足，明天 5:00 回满（或用绩效点买精力丹）")
    equips = db.many("SELECT e.* FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1", (c["id"],))
    weapon = equips[0] if equips else None
    weapon_name = weapon["name"] if weapon else "巴掌"
    weapon_atk = weapon["base_attack"] if weapon else 5
    attrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    # 已考下的证书技能（取主动技能名）
    cert_rows = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (c["id"],))
    skills = []
    for row in cert_rows:
        for seg in (row["skill_unlock"] or "").split("/"):
            seg = seg.strip()
            if seg.startswith("主动"):
                skills.append(seg.split("：", 1)[-1].strip())
    # 玩家战斗单位（真实五维 + 武器 + 技能）
    player = dict(game.combat_stats(attrs, weapon_attack=weapon_atk, level=c["level"]),
                  name=c["name"], weapon=weapon_name, skills=skills)
    # 心魔按场所门槛等级生成（场所最低级），越高层越强；在本场所等级段内可稳赢
    zlvl = int(zone["min_level"])
    enemy = dict(game.enemy_stats(zlvl, zone), name=zone["guardian_name"],
                 weapon="办公用品", skills=[], is_foe=True)
    result = game.simulate_battle(player, enemy, c["seed"] + f"@{int(time.time())}")
    is_win = result["win"]
    # 修为：胜负系数 + 越级系数（战力只做软性折扣，不再直接定胜负）
    power_ratio = min(1.0, c["power_score"] / max(1, zone["recommend_power"]))
    base_exp = game.battle_exp(c["level"], int(zone["exp_factor"]))
    exp = int(base_exp * (1.0 if is_win else 0.6) * max(0.5, power_ratio))
    # 逐回合战报存入 reward_json（前端按时间线展示）
    reward = {"rounds": result["rounds"], "hp_me": result["hp_me"], "hp_foe": result["hp_foe"],
              "hp_me_max": result["hp_me_max"], "hp_foe_max": result["hp_foe_max"],
              "rounds_count": result["rounds_count"], "skills": skills}
    r = game.rng_for(c["seed"], f"battle@{int(time.time())}")
    drop = zone["drop_material_code"]
    got_drop = bool(drop and (is_win or r.random() < 0.5))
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
                "INSERT INTO character_materials(character_id,material_code,qty) VALUES(%s,%s,1) "
                "ON DUPLICATE KEY UPDATE qty=qty+1",
                (c["id"], drop),
            )
        add_exp(cur, c, exp)
    return {"ok": True, "zone": zone["name"], "guardian": zone["guardian_name"],
            "win": is_win, "exp": exp, "energy_cost": zone["energy_cost"],
            "drop": drop if got_drop else None, "result": result,
            "msg": f"{'打赢' if is_win else '不敌'}【{zone['guardian_name']}】，{result['rounds_count']}回合，修为 +{exp}"}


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
        oeq = db.one("SELECT e.base_attack FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1 LIMIT 1", (other["id"],))
        oskill = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (other["id"],))
        o_skills = [s["skill_unlock"].split("：")[-1].strip() for s in oskill if (s["skill_unlock"] or "").startswith("主动")]
        enemy = dict(game.combat_stats(oattrs, weapon_attack=(oeq["base_attack"] if oeq else 5), level=other["level"]),
                     name=opp_name, weapon="随身家伙", skills=o_skills, is_foe=True)
    else:
        # 无其他玩家：合成同级对手（略弱于玩家）
        a = {k: max(1, int(c[f"attr_{k}"] * 0.85)) for k in ("stamina", "energy", "eloquence", "profession", "luck")}
        enemy = dict(game.combat_stats(a, weapon_attack=5 + c["level"], level=c["level"]),
                     name="镜像打工人", weapon="办公用品", skills=[], is_foe=True)
    # 玩家战斗单位
    p_weapon = db.one("SELECT e.name,e.base_attack FROM character_equipment ce JOIN equipment e ON ce.equipment_id=e.id WHERE ce.character_id=%s AND ce.is_equipped=1 LIMIT 1", (c["id"],))
    pattrs = {k: c[f"attr_{k}"] for k in ("stamina", "energy", "eloquence", "profession", "luck")}
    pcert = db.many("SELECT ce.skill_unlock FROM character_certs cc JOIN certs ce ON cc.cert_code=ce.code WHERE cc.character_id=%s AND cc.status=1", (c["id"],))
    p_skills = [s["skill_unlock"].split("：")[-1].strip() for s in pcert if (s["skill_unlock"] or "").startswith("主动")]
    player = dict(game.combat_stats(pattrs, weapon_attack=(p_weapon["base_attack"] if p_weapon else 5), level=c["level"]),
                  name=c["name"], weapon=(p_weapon["name"] if p_weapon else "巴掌"), skills=p_skills)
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
    return {"ok": True, "msg": f"【{eq['name']}】锻造 +1，属性稳定提升。"}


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
    return db.many("SELECT name,destiny_code,level,power_score,reputation FROM characters ORDER BY power_score DESC LIMIT 20")


@app.get("/api/ledger")
def ledger(aid: int = Depends(current_account)):
    c = get_char(aid)
    with db.query() as cur:
        cur.execute("SELECT * FROM v_growth_ledger WHERE character_id=%s", (c["id"],))
        return cur.fetchone()


# ============ 跳蚤市场（玩家间买卖） ============

@app.get("/api/market")
def market_list(aid: int = Depends(current_account)):
    return db.many("SELECT ml.*,c.name seller_name FROM market_listings ml JOIN characters c ON ml.seller_id=c.id WHERE ml.status=1 ORDER BY ml.listed_at DESC LIMIT 50")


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
