"""游戏逻辑纯函数：经验曲线、属性派生、命格派生、战报生成、工资结算。

全部为纯函数，M4 可原样搬到服务端复用。所有随机由 seed 派生 → 可复现、可分享。
"""
import hashlib
import math
import random

# ---------- 经验与成长（文档 §4.1 / §9.1） ----------

def exp_to_next(level: int) -> int:
    """升到下一级所需经验 = 100 × 等级^1.2。"""
    return int(100 * (level ** 1.2))


def battle_exp(level: int, exp_factor: int = 45) -> int:
    """每场打斗修为 = 场所系数 × 当前等级（场所系数45~50，见 training_zones）。

    V0.3.1：修为唯一来源是场所打斗，签到与 PvP 均不产出修为。
    """
    return exp_factor * level


def max_energy(attr_energy: int, realm_bonus: int = 0, monthly: bool = False) -> int:
    """精力上限 = 100 + 精力属性×5 + 境界加成 + (月卡?25:0)，每日5:00回满。"""
    return 100 + attr_energy * 5 + realm_bonus + (25 if monthly else 0)


def signin_reward(day_in_cycle: int, base: int = 100, salary_mul: float = 1.0) -> dict:
    """签到奖励（V0.3.1：只发绩效点，零修为）。

    7天循环：第1~6天给绩效点（含小额递增），第7天额外给材料。
    """
    perf = int(base * salary_mul) + (day_in_cycle - 1) * 10
    bonus = None
    if day_in_cycle == 7:
        bonus = {"material": "boss_drop", "qty": 2, "text": "连签7天，额外奖励稀有材料×2"}
    return {"performance": perf, "bonus": bonus}


def derived_stats(attr: dict, weapon_attack: int = 0, energy_cap: int | None = None) -> dict:
    """属性派生（文档 §9.2）。energy_cap 传入则用它，否则用旧公式兜底。"""
    return {
        "hp_max": 100 + attr["stamina"] * 10,
        "energy_max": energy_cap if energy_cap is not None else max_energy(attr["energy"]),
        "attack": round(weapon_attack * (1 + attr["profession"] * 0.01), 1),
        "crit_rate": round(0.05 + attr["luck"] * 0.005, 4),
    }


# ---------- 随机派生（seed → 可复现） ----------

# 命格表 main_attr 存中文，属性字典用英文 key
ATTR_CN2EN = {"体力": "stamina", "精力": "energy", "口才": "eloquence", "专业": "profession", "运气": "luck"}


def _main_key(destiny: dict) -> str | None:
    return ATTR_CN2EN.get(destiny.get("main_attr")) if destiny.get("main_attr") else None


def rng_for(seed: str, salt: str = "") -> random.Random:
    """由 seed(+salt) 派生确定性随机流，保证同种子结果一致。"""
    digest = hashlib.sha256(f"{seed}::{salt}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def roll_attributes(seed: str, destiny: dict) -> dict:
    """开局五维：基线10 + 随机浮动(±3~5) + 命格主属性加成(+6)。

    同 seed + 同命格 → 完全一致的起点（对齐 4.3.3 可复现）。
    """
    r = rng_for(seed, "attrs")
    attrs = {}
    for key in ("stamina", "energy", "eloquence", "profession", "luck"):
        attrs[key] = 10 + r.randint(-5, 5)
    main = _main_key(destiny)
    if main:
        attrs[main] += destiny.get("main_bonus", 0)
    return attrs


def allocate_level_points(attrs: dict, destiny: dict, times: int = 1) -> dict:
    """每级 2 点，按命格权重自动分配（主属性吃 42%，其余四维均分）。"""
    out = dict(attrs)
    main = _main_key(destiny)
    w = float(destiny.get("growth_weight", 0.2))
    for _ in range(times):
        if main:
            out[main] += round(2 * w)
            each = round(2 * (1 - w) / 4)
            for k in out:
                if k != main:
                    out[k] += each
        else:
            each = round(2 / 5)
            for k in out:
                out[k] += each
    return out


def pick_destiny(seed: str, destinies: list[dict]) -> dict:
    """由 seed 在命格表中等概率抽一个（系统随机，玩家不参与）。"""
    r = rng_for(seed, "destiny")
    return r.choice(destinies)


def pick_talents(seed: str, pool: list[dict], level: int) -> list[dict]:
    """每 5 级从专属池随机抽 1 个（Lv.5/10/15...），不重复。"""
    unlocked = []
    for lv in range(5, level + 1, 5):
        r = rng_for(seed, f"talent@{lv}")
        candidates = [t for t in pool if t["unlock_level"] <= lv]
        if candidates:
            unlocked.append(r.choice(candidates))
    return unlocked


# ---------- 战报生成（文档 §6.2：词库 + 模板 + 金句闸门） ----------

VERBS = ["敲下", "挥动", "甩出", "轻点", "猛击", "pushes".replace("pushes", "推出")]
SOUNDS = ["噼里啪啦", "咔哒", "唰", "咚", "啪叽"]
TAUNTS = [
    "这一下，敲出了他职业生涯的黄昏。",
    "场面一度非常失控，像极了周一早上的群消息。",
    "对手陷入沉思：我为什么要加班到这里。",
    "围观同事默默打开了招聘软件。",
    "据说这一招，来自某位离职架构师的临别赠言。",
    "伤害不高，侮辱性极强。",
]


def make_report(attacker: str, weapon: str, skill: str | None, dmg: int,
                crit: bool, seed: str) -> str:
    """生成一段战斗文本（≤50字/条，含≥1条金句）。"""
    r = rng_for(seed, "report")
    verb = r.choice(VERBS)
    sound = r.choice(SOUNDS)
    taunt = r.choice(TAUNTS)
    if crit:
        head = f"{attacker} {verb}【{weapon}】，正中要害！造成 {dmg} 点暴击伤害。"
    elif skill:
        head = f"{attacker} 发动【{skill}】，{sound}，造成 {dmg} 点伤害。"
    else:
        head = f"{attacker} {verb}【{weapon}】，{sound}，造成 {dmg} 点伤害。"
    return head + taunt


# ---------- 工资结算（文档 §8：离线8h上限，无疲惫惩罚） ----------

def settle_wage(seconds: int, salary_mul: float, base_daily: int = 100) -> int:
    """按离线秒数结算工资，上限 8 小时。"""
    capped = min(seconds, 8 * 3600)
    return int(base_daily * salary_mul * capped / 86400)


# ---------- 战力分（用于匹配与排行榜） ----------

def power_score(level: int, attrs: dict, cert_count: int, equip_attack: int) -> int:
    base = level * 20
    stat = sum(attrs.values()) * 2
    return int(base + stat + cert_count * 15 + equip_attack * 3)


# ---------- 锻造加成（确定性）：每锻一级按稀有度固定加攻击，无赌性 ----------
# 稀有度 1 地摊货 / 2 正品 / 3 定制 / 4 传说 → 每级 +4 / +6 / +10 / +15 攻击
FORGE_ATK_PER_LEVEL = {1: 4, 2: 6, 3: 10, 4: 15}


def effective_attack(base_attack: int, rarity: int, forge_level: int) -> int:
    """装备实际攻击力 = 基础攻击 + 锻造等级 × 稀有度每级加成。"""
    return int(base_attack) + FORGE_ATK_PER_LEVEL.get(int(rarity or 1), 4) * int(forge_level or 0)


# ---------- 难度选择：简单/普通/困难，影响心魔强度、修为与掉落 ----------
DIFFICULTY = {
    "easy":   {"cn": "简单", "hp": 0.85, "atk": 0.80, "df": 0.80, "exp": 0.7, "lose_drop": 0.4, "win_qty": 1},
    "normal": {"cn": "普通", "hp": 1.00, "atk": 1.00, "df": 1.00, "exp": 1.0, "lose_drop": 0.5, "win_qty": 1},
    "hard":   {"cn": "困难", "hp": 1.20, "atk": 1.25, "df": 1.15, "exp": 1.6, "lose_drop": 0.7, "win_qty": 2},
}


def apply_difficulty(enemy: dict, difficulty: str) -> dict:
    """按难度缩放心魔属性：血量/攻击/防御；暴击闪避技能率不变。"""
    d = DIFFICULTY.get(difficulty, DIFFICULTY["normal"])
    enemy["hp_max"] = max(1, int(enemy["hp_max"] * d["hp"]))
    enemy["attack"] = max(1, int(enemy["attack"] * d["atk"]))
    enemy["defense"] = round(enemy["defense"] * d["df"], 1)
    return enemy


# ---------- 回合制战斗引擎（Q宠乐斗式，胜负由真实属性决定） ----------
# 五维 → 战斗属性映射（文档 §9.2 扩展）
#   体力 → HP上限 + 防御    精力 → 闪避 + 行动
#   口才 → 技能触发率       专业 → 攻击加成       运气 → 暴击率
def combat_stats(attrs: dict, weapon_attack: int = 0, level: int = 1) -> dict:
    """把五维 + 武器 + 等级折算成战斗属性。"""
    st, en = attrs["stamina"], attrs["energy"]
    el, pr, lu = attrs["eloquence"], attrs["profession"], attrs["luck"]
    return {
        "hp_max": 100 + st * 10 + level * 5,
        # 徒手也有基础战力（10），避免新号巴掌伤害个位数打不动
        "attack": max(10, int(weapon_attack + pr * 1.2 + level * 2)),
        "defense": round(st * 0.4 + en * 0.2, 1),
        "crit": round(min(0.5, 0.05 + lu * 0.008), 4),
        "dodge": round(min(0.35, 0.02 + en * 0.006), 4),
        "skill_rate": round(min(0.6, 0.15 + el * 0.01), 4),
    }


def enemy_stats(level: int, zone: dict) -> dict:
    """按场所推荐等级生成心魔（≈同级普通玩家、略弱），保证正常养成能赢、越级会输。"""
    g = int(zone.get("exp_factor", 45))
    base = 6 + int(level * 1.3)  # 心魔五维略低于同级玩家，养成有稳定优势
    attrs = {
        "stamina": base,
        "energy": max(1, base - 2),
        "eloquence": max(1, base - 2),
        "profession": base,
        "luck": max(1, base - 1),
    }
    # 心魔武器约同级玩家的 7 成，给养成留出稳定优势空间
    st = combat_stats(attrs, weapon_attack=int((g // 3 + level) * 0.7), level=level)
    st["attrs"] = attrs  # 供技能属性加成取值
    return st


# 功法属性搭配：主动技能触发时追加「属性×系数」的属性伤害（治疗技为回复）。
# 触发率仍由口才统一决定；属性伤害部分暴击时同样 ×1.6。
SKILL_SCALE = {
    # 专业系（攻击手）：吃得痛
    "报表直击": ("profession", 2.0),
    "键盘连击": ("profession", 2.5),
    "架构重构": ("profession", 3.0),
    # 体力系（血牛/贴脸流）
    "安全帽盾": ("stamina", 2.5),
    "颠勺三连": ("stamina", 3.0),
    # 精力系（速攻流）
    "规则压制": ("energy", 2.5),
    "闪电送单": ("energy", 3.0),
    # 口才系（嘴炮流）
    "法条压制": ("eloquence", 2.5),
    "板书鼓舞": ("eloquence", 3.0),
    # 运气系（欧皇流）
    "K线预判": ("luck", 3.0),
    # 治疗技：回复 体力×8，并轻补一刀（×1.2，不吃属性加成）
    "回血处方": ("stamina", 8.0),
}
HEAL_SKILL = "回血处方"
ATTR_CN = {"stamina": "体力", "energy": "精力", "eloquence": "口才",
           "profession": "专业", "luck": "运气"}


def _one_hit(attacker: dict, defender: dict, r: random.Random,
             skills: list[str] | None = None) -> dict:
    """单次出手：闪避 → 技能 → 暴击 → 伤害，返回一条回合明细。

    技能伤害 = (攻击×浮动×1.5×暴击) + 属性×系数×(暴击×1.6) − 对方防御
    """
    name = attacker["name"]
    side = "foe" if attacker.get("is_foe") else "me"
    # 闪避
    if r.random() < defender["dodge"]:
        return {"side": side, "type": "dodge", "heal": 0,
                "text": f"{defender['name']} 身形一晃，躲过了这招！", "dmg": 0}
    # 技能触发
    skill = None
    if skills and r.random() < attacker["skill_rate"]:
        skill = r.choice(skills)
    crit = r.random() < attacker["crit"]
    raw = attacker["attack"] * r.uniform(0.9, 1.1)
    heal = 0
    attr_bonus = 0
    scale = SKILL_SCALE.get(skill) if skill else None
    if skill:
        raw *= 1.2 if skill == HEAL_SKILL else 1.5
    if crit:
        raw *= 1.6
    if scale and skill != HEAL_SKILL:
        av = (attacker.get("attrs") or {}).get(scale[0], 0)
        attr_bonus = int(av * scale[1] * (1.6 if crit else 1.0))
    dmg = max(1, int(raw + attr_bonus - defender["defense"]))
    if skill == HEAL_SKILL:
        heal = int((attacker.get("attrs") or {}).get("stamina", 0) * scale[1])
        text = f"{name} 发动【{skill}】，妙手回春回复 {heal} 点血量，顺手补了 {dmg} 点伤害。"
    elif scale:
        text = f"{name} 发动【{skill}】，{ATTR_CN[scale[0]]}之力灌注招式（+{attr_bonus}），造成 {dmg} 点伤害。"
    elif skill:
        text = f"{name} 发动【{skill}】，一套连招行云流水，造成 {dmg} 点伤害。"
    elif crit:
        text = f"{name} 瞅准破绽，正中要害！暴击造成 {dmg} 点伤害。"
    else:
        text = f"{name} 挥动【{attacker.get('weapon','巴掌')}】，造成 {dmg} 点伤害。"
    return {"side": side, "type": "skill" if skill else ("crit" if crit else "hit"),
            "skill": skill, "dmg": dmg, "heal": heal, "text": text}


def simulate_battle(player: dict, enemy: dict, seed: str,
                    max_rounds: int = 30) -> dict:
    """完整回合制战斗：双方轮流出手，HP 归零判负；超时按剩余血量比例判。

    player / enemy 结构：{name, hp_max, attack, defense, crit, dodge,
                          skill_rate, weapon, skills, is_foe}
    """
    r = rng_for(seed, "battle_sim")
    p, e = dict(player), dict(enemy)
    p["hp"], e["hp"] = p["hp_max"], e["hp_max"]
    rounds: list[dict] = []
    winner = None
    for rnd in range(1, max_rounds + 1):
        # 玩家出手
        hit = _one_hit(p, e, r, p.get("skills"))
        e["hp"] -= hit["dmg"]
        if hit.get("heal"):
            p["hp"] = min(p["hp_max"], p["hp"] + hit["heal"])
        hit.update(round=rnd, hp_me=p["hp"], hp_foe=max(0, e["hp"]))
        rounds.append(hit)
        if e["hp"] <= 0:
            winner = "me"
            break
        # 敌人出手
        hit = _one_hit(e, p, r, e.get("skills"))
        p["hp"] -= hit["dmg"]
        if hit.get("heal"):
            e["hp"] = min(e["hp_max"], e["hp"] + hit["heal"])
        hit.update(round=rnd, hp_me=max(0, p["hp"]), hp_foe=max(0, e["hp"]))
        rounds.append(hit)
        if p["hp"] <= 0:
            winner = "foe"
            break
    if winner is None:
        winner = "me" if (p["hp"] / p["hp_max"]) >= (e["hp"] / e["hp_max"]) else "foe"
    return {
        "win": winner == "me",
        "rounds": rounds,
        "rounds_count": (len(rounds) + 1) // 2,
        "hp_me": max(0, p["hp"]), "hp_foe": max(0, e["hp"]),
        "hp_me_max": p["hp_max"], "hp_foe_max": e["hp_max"],
    }
