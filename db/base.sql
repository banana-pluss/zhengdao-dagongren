-- ============================================================
-- 《证道打工人》成长性设计文档 V0.3 —— 数据库表结构
-- 数据库：MySQL 8.0  字符集：utf8mb4  引擎：InnoDB
-- 设计口径：完全对齐 V0.3 文档（成长驱动 / 零选择开局 / 随机命格 / 绩效点单一货币 / 跳蚤市场）
-- 说明：静态配置表（destinies/jobs/certs 等）对应文档 11.1 的 *.json，
--       新增职业/证书/事件只 INSERT 配置行，不改代码。
-- ============================================================

CREATE DATABASE IF NOT EXISTS `zhengdao_dagongren`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
USE `zhengdao_dagongren`;

-- ============================================================
-- 一、账号与角色（文档 §2 / §4 / §11.1）
-- ============================================================

-- 1.1 账号表：登录凭证，一个账号对应一个游戏角色
CREATE TABLE `accounts` (
  `id`           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '账号ID',
  `username`     VARCHAR(64)  NOT NULL COMMENT '登录名',
  `password_hash` VARCHAR(255) NOT NULL COMMENT '密码哈希（bcrypt/argon2，禁止明文）',
  `nickname`     VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '展示昵称',
  `status`       TINYINT      NOT NULL DEFAULT 1 COMMENT '1正常 0封禁',
  `last_login_at` DATETIME    DEFAULT NULL COMMENT '最后登录时间',
  `created_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB COMMENT='账号表';

-- 1.2 角色表：核心存档，seed 派生命格/初始属性/天赋（文档 §4.3.3 可复现）
CREATE TABLE `characters` (
  `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '角色ID',
  `account_id`        BIGINT UNSIGNED NOT NULL COMMENT '所属账号',
  `seed`              VARCHAR(64)  NOT NULL COMMENT '随机种子：派生命格/初始五维/天赋抽取，可复现可分享',
  `destiny_code`      VARCHAR(32)  NOT NULL COMMENT '命格code（见 destinies），开局系统随机抽，不卖不改',
  `name`              VARCHAR(64)  NOT NULL DEFAULT '张伟' COMMENT '随机生成的角色名（默认实习打工人）',
  `gender`            TINYINT      NOT NULL DEFAULT 0 COMMENT '0随机 1男 2女；仅文案称谓与外观，零数值差异，设置里可改',

  `level`             INT          NOT NULL DEFAULT 1 COMMENT '修为等级 Lv.1~60（曲线 100×等级^1.2）',
  `exp`               BIGINT       NOT NULL DEFAULT 0 COMMENT '修为（经验），只增不减',
  `realm_code`        VARCHAR(32)  NOT NULL DEFAULT 'intern' COMMENT '当前境界/职级code（见 realms），等级+证书自动达标',

  -- 五维属性：开局随机基线（±3~5）+ 每级2点按命格权重自动分配 + 证书加成
  `attr_stamina`      INT          NOT NULL DEFAULT 10 COMMENT '体力：影响HP上限与生存',
  `attr_energy`       INT          NOT NULL DEFAULT 10 COMMENT '精力属性：影响精力上限',
  `attr_eloquence`    INT          NOT NULL DEFAULT 10 COMMENT '口才：影响先手与事件收益',
  `attr_profession`   INT          NOT NULL DEFAULT 10 COMMENT '专业：影响技能伤害与考证速度',
  `attr_luck`         INT          NOT NULL DEFAULT 10 COMMENT '运气：影响暴击、掉落、摸鱼事件',
  `attr_points_spent` INT          NOT NULL DEFAULT 0 COMMENT '已自动分配的升级点数（每级2点，用于校验）',

  -- 资源（绩效点为唯一通用货币，其余不流通，见 §9.3）
  `performance_points` BIGINT      NOT NULL DEFAULT 300 COMMENT '绩效点（硬通货）：产出消费闭环核心',
  `reputation`         BIGINT      NOT NULL DEFAULT 1000 COMMENT '声望：排行榜荣誉分，不能花',
  `current_energy`     INT          NOT NULL DEFAULT 50 COMMENT '当前精力（行动资源）：闭关养神回复，上限=50+精力属性×5',
  `review_points`      INT          NOT NULL DEFAULT 0 COMMENT '当前复习度池：复习满100可一键考证（每本证进度另见 character_certs）',

  -- 职业与转岗（§4.4：需目标入门证+3天冷却，保职业认同感）
  `job_code`           VARCHAR(32)  DEFAULT NULL COMMENT '当前职业方向code（NULL=实习打工人），考证自然长成',
  `last_job_change_at` DATETIME     DEFAULT NULL COMMENT '上次转岗时间，冷却3天',

  -- 日常与时间（§8：每日05:00刷新，3点行动点随境界+1上限6）
  `action_points`       TINYINT     NOT NULL DEFAULT 3 COMMENT '今日剩余行动点',
  `last_daily_reset`    DATE        DEFAULT NULL COMMENT '上次日常刷新日（05:00口径），首次进入由应用层写入',
  `last_offline_settle_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上次离线工资结算时间（上限8h）',
  `login_days`          INT         NOT NULL DEFAULT 1 COMMENT '累计登录天数（断签不惩罚，§4.7）',
  `monthly_card_until`  DATE        DEFAULT NULL COMMENT '月卡到期日：每天+1行动点，只影响次数不影响单次收益',

  -- 道具与验证
  `reroll_tickets`      INT         NOT NULL DEFAULT 0 COMMENT '改命符数量：低频重掷，只重抽命格与初始倾向不回退成长',
  `power_score`         INT         NOT NULL DEFAULT 0 COMMENT '战力分缓存（等级/属性/证书/装备派生），供匹配与排行榜',
  `created_at`          DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`          DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_account` (`account_id`),
  KEY `idx_destiny` (`destiny_code`),
  KEY `idx_realm` (`realm_code`),
  KEY `idx_power` (`power_score` DESC)
) ENGINE=InnoDB COMMENT='角色存档表（核心）';

-- ============================================================
-- 二、静态配置表：命格 / 天赋 / 职业 / 证书 / 境界 / 称号（§4）
-- ============================================================

-- 2.1 命格表（§4.3.1，6个命格，已实算无绝对最优）
CREATE TABLE `destinies` (
  `code`         VARCHAR(32)  NOT NULL COMMENT '命格code',
  `name`         VARCHAR(32)  NOT NULL COMMENT '命格名：卷王命/摸鱼圣体/…',
  `main_attr`    VARCHAR(16)  DEFAULT NULL COMMENT '主属性：专业/精力/口才/体力/运气；NULL=五维均匀',
  `main_bonus`   SMALLINT     NOT NULL DEFAULT 0 COMMENT '开局主属性加成（+6；平平无奇为0）',
  `growth_weight` DECIMAL(4,3) NOT NULL DEFAULT 0.200 COMMENT '成长点投向主属性的权重（0.42；其余四维均分）',
  `bonus_desc`   VARCHAR(128) NOT NULL DEFAULT '' COMMENT '成长加成描述：复习速度+20%/摸鱼恢复×2/暴击+5%…',
  `intro_text`   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '开局弹的一行趣味介绍文案',
  `talent_pool`  VARCHAR(32)  NOT NULL COMMENT '专属天赋池标识（见 talents.pool）',
  `dim_strongest` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '独霸维度（平衡验证用）：战斗输出/考证效率/…',
  `sort_order`   TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='命格配置表';

-- 2.2 天赋表（§4.2：每5级从专属池随机抽1个，非开局三选一）
CREATE TABLE `talents` (
  `id`          INT          NOT NULL AUTO_INCREMENT,
  `code`        VARCHAR(32)  NOT NULL COMMENT '天赋code',
  `name`        VARCHAR(32)  NOT NULL COMMENT '天赋名：抗压/摸鱼天赋/老好人/卷王…',
  `pool`        VARCHAR(32)  NOT NULL DEFAULT 'common' COMMENT '所属天赋池：命格专属池code 或 common通用池',
  `effect_desc` VARCHAR(128) NOT NULL DEFAULT '' COMMENT '效果文案：加班伤害-15%/摸鱼恢复×2…',
  `effect_json` JSON         DEFAULT NULL COMMENT '结构化效果（如 {"attr":"stamina","add":10} 或 {"mod":"overtime_dmg","mul":0.85}）',
  `unlock_level` TINYINT     NOT NULL DEFAULT 5 COMMENT '最早可解锁等级（5/10/15/20…）',
  `sort_order`  TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`),
  KEY `idx_pool` (`pool`)
) ENGINE=InnoDB COMMENT='天赋配置表（按命格分池）';

-- 2.3 角色天赋表：已解锁天赋实例（随机抽取结果存档）
CREATE TABLE `character_talents` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `talent_id`   INT          NOT NULL,
  `unlocked_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '解锁时间（随升级自动获得）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_talent` (`character_id`, `talent_id`),
  KEY `idx_char` (`character_id`)
) ENGINE=InnoDB COMMENT='角色已解锁天赋';

-- 2.4 职业方向表（§4.4：10个方向，入门证映射，非开局选择）
CREATE TABLE `jobs` (
  `code`          VARCHAR(32)  NOT NULL COMMENT '职业code',
  `name`          VARCHAR(32)  NOT NULL COMMENT '职业名：程序员/律师/…',
  `entry_cert`    VARCHAR(64)  NOT NULL COMMENT '入门证书（考下即具备该方向，转岗门槛），对应 certs.code',
  `growth_style`  VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '成长手感：均衡多段/控制爆发/速攻多段…',
  `skill_hint`    VARCHAR(128) NOT NULL DEFAULT '' COMMENT '默认技能与后续路线提示',
  `is_hidden`     TINYINT      NOT NULL DEFAULT 0 COMMENT '是否隐藏职业（公务员=1）',
  `sort_order`    TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='职业方向配置表';

-- 2.5 证书表（§4.4：四阶，复习度满即通过，无掷骰无挂科）
CREATE TABLE `certs` (
  `code`         VARCHAR(64)  NOT NULL COMMENT '证书code',
  `name`         VARCHAR(64)  NOT NULL COMMENT '证书名：软考初级/法考/…',
  `job_code`     VARCHAR(32)  DEFAULT NULL COMMENT '所属职业方向（NULL=通用）',
  `tier`         TINYINT      NOT NULL DEFAULT 1 COMMENT '阶数：1初级 2中级 3高级 4专家',
  `is_entry`     TINYINT      NOT NULL DEFAULT 0 COMMENT '是否入门证（职业方向门槛）',
  `review_days`  INT          NOT NULL DEFAULT 1 COMMENT '复习所需天数（每阶递增，长线目标）',
  `skill_unlock` VARCHAR(128) NOT NULL DEFAULT '' COMMENT '通过后解锁的主动+被动技能',
  `sort_order`   TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (`code`),
  KEY `idx_job` (`job_code`),
  KEY `idx_tier` (`tier`)
) ENGINE=InnoDB COMMENT='证书配置表';

-- 2.6 角色证书表：拥有/复习进度
CREATE TABLE `character_certs` (
  `id`           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `cert_code`    VARCHAR(64)  NOT NULL,
  `review_progress` INT       NOT NULL DEFAULT 0 COMMENT '该证复习度 0~100，满100即可一键考（自动通过）',
  `status`       TINYINT      NOT NULL DEFAULT 0 COMMENT '0复习中 1已通过',
  `passed_at`    DATETIME     DEFAULT NULL COMMENT '通过时间（含搞笑挂科彩蛋仅多读段子，不扣进度）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_cert` (`character_id`, `cert_code`),
  KEY `idx_char` (`character_id`)
) ENGINE=InnoDB COMMENT='角色证书与复习进度';

-- 2.7 境界/职级表（§4.6：等级+证书门槛自动达标）
CREATE TABLE `realms` (
  `code`          VARCHAR(32)  NOT NULL COMMENT '境界code',
  `name`          VARCHAR(32)  NOT NULL COMMENT '境界名：实习生/正式员工/…/打工人之神',
  `min_level`     INT          NOT NULL COMMENT '等级门槛',
  `min_cert_tier` TINYINT      NOT NULL DEFAULT 0 COMMENT '证书门槛：0无 1任一初级 2任一中级 3任一高级 4任一专家 5双路线专家 6全路线专家',
  `action_points` TINYINT      NOT NULL DEFAULT 3 COMMENT '该境界行动点基数',
  `salary_mul`    DECIMAL(4,2) NOT NULL DEFAULT 1.00 COMMENT '工资倍率：1.0~5.0',
  `realm_text`    VARCHAR(128) NOT NULL DEFAULT '' COMMENT '突破境界文案（叙事奖励）',
  `sort_order`    TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='境界/职级配置表';

-- 2.8 称号表（§4.7：微小buff，长线收集钩子）
CREATE TABLE `titles` (
  `code`        VARCHAR(32)  NOT NULL COMMENT '称号code',
  `name`        VARCHAR(32)  NOT NULL COMMENT '称号名：考证收集癖/挂科大王/…',
  `condition_desc` VARCHAR(128) NOT NULL DEFAULT '' COMMENT '解锁条件文案',
  `buff_desc`   VARCHAR(128) NOT NULL DEFAULT '' COMMENT '微小buff文案：专业+3/运气+2…',
  `buff_json`   JSON         DEFAULT NULL COMMENT '结构化buff',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='称号配置表';

-- 2.9 角色称号表
CREATE TABLE `character_titles` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `title_code`  VARCHAR(32)  NOT NULL,
  `unlocked_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_title` (`character_id`, `title_code`)
) ENGINE=InnoDB COMMENT='角色已解锁称号';

-- ============================================================
-- 三、装备 / 材料 / 锻造（§4.5：确定性锻造，武器熟练度核心）
-- ============================================================

CREATE TABLE `equipment` (
  `id`          INT          NOT NULL AUTO_INCREMENT,
  `code`        VARCHAR(64)  NOT NULL COMMENT '装备code',
  `name`        VARCHAR(64)  NOT NULL COMMENT '装备名',
  `slot`        TINYINT      NOT NULL COMMENT '槽位：1主武器 2防具 3副武器 4饰品 5座驾（3~5后期开放）',
  `rarity`      TINYINT      NOT NULL DEFAULT 1 COMMENT '稀有度：1地摊货W1 2正品W2 3定制W3 4传说W4',
  `base_attack` INT          NOT NULL DEFAULT 0 COMMENT '基础攻击（攻击力=武器攻击×(1+专业×1%)）',
  `lore_text`   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '来历文本：这把键盘来自一位离职的架构师…',
  `forge_material` VARCHAR(64) DEFAULT NULL COMMENT '锻造所需材料code（顶级战力靠副本材料，钱买不到）',
  `forge_cost`  INT          NOT NULL DEFAULT 0 COMMENT '锻造所需绩效点',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`)
) ENGINE=InnoDB COMMENT='装备模板表';

CREATE TABLE `character_equipment` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `equipment_id` INT          NOT NULL,
  `is_equipped` TINYINT      NOT NULL DEFAULT 0 COMMENT '是否装备中',
  `forge_level` INT          NOT NULL DEFAULT 0 COMMENT '确定性锻造等级（属性固定提升，无洗练赌性）',
  `proficiency` INT          NOT NULL DEFAULT 0 COMMENT '熟练度场次：10/30/100场解锁额外被动',
  `obtained_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_equip` (`character_id`, `equipment_id`),
  KEY `idx_char` (`character_id`)
) ENGINE=InnoDB COMMENT='角色装备实例（含熟练度）';

CREATE TABLE `materials` (
  `code`        VARCHAR(64)  NOT NULL COMMENT '材料code',
  `name`        VARCHAR(64)  NOT NULL COMMENT '材料名：螺丝/咖啡渍/A4纸…',
  `desc_text`   VARCHAR(128) NOT NULL DEFAULT '' COMMENT '趣味描述',
  `is_tradeable` TINYINT     NOT NULL DEFAULT 1 COMMENT '是否可在跳蚤市场交易（材料可，命格/资质/证书禁）',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='材料配置表';

CREATE TABLE `character_materials` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `material_code` VARCHAR(64) NOT NULL,
  `qty`         INT          NOT NULL DEFAULT 0 COMMENT '持有数量',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_mat` (`character_id`, `material_code`)
) ENGINE=InnoDB COMMENT='角色材料库存';

-- ============================================================
-- 四、事件 / 剧情连载（§5：去选择，自动结算+剧情播报）
-- ============================================================

CREATE TABLE `events` (
  `id`          INT          NOT NULL AUTO_INCREMENT,
  `code`        VARCHAR(64)  NOT NULL COMMENT '事件code',
  `title`       VARCHAR(64)  NOT NULL COMMENT '事件标题：老板突袭…',
  `text`        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '事件文本 ≤80字（文案宪法）',
  `weight`      TINYINT      NOT NULL DEFAULT 15 COMMENT '权重：常见15~25，稀有彩蛋1~3',
  `min_level`   INT          NOT NULL DEFAULT 1 COMMENT '触发等级条件',
  `job_limit`   VARCHAR(32)  DEFAULT NULL COMMENT '职业方向条件（避免实习生遇董事会）',
  `time_window` VARCHAR(32)  DEFAULT NULL COMMENT '时间段条件',
  `reward_json` JSON         DEFAULT NULL COMMENT '确定性奖励：{"reputation":20,"energy":-10,"material":...}',
  `story_arc`   VARCHAR(64)  DEFAULT NULL COMMENT '关联剧情连载code',
  `is_easter`   TINYINT      NOT NULL DEFAULT 0 COMMENT '是否搞笑挂科/彩蛋类（无惩罚只多读段子）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`)
) ENGINE=InnoDB COMMENT='事件池配置表';

CREATE TABLE `story_arcs` (
  `code`        VARCHAR(64)  NOT NULL COMMENT '连载code',
  `title`       VARCHAR(64)  NOT NULL COMMENT '连载名：老王记仇…',
  `total_eps`   TINYINT      NOT NULL DEFAULT 1 COMMENT '总幕数',
  `desc_text`   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '连载简介',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='剧情连载配置表';

CREATE TABLE `story_episodes` (
  `id`          INT          NOT NULL AUTO_INCREMENT,
  `arc_code`    VARCHAR(64)  NOT NULL,
  `ep_no`       TINYINT      NOT NULL COMMENT '第几幕',
  `day_offset`  INT          NOT NULL DEFAULT 1 COMMENT '第几天解锁（按日推进，线性连载）',
  `text`        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '该幕文本',
  `reward_json` JSON         DEFAULT NULL COMMENT '每幕奖励（声望/材料，递增）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_arc_ep` (`arc_code`, `ep_no`)
) ENGINE=InnoDB COMMENT='剧情连载分幕表';

CREATE TABLE `character_story_progress` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `arc_code`    VARCHAR(64)  NOT NULL,
  `unlocked_ep` TINYINT      NOT NULL DEFAULT 0 COMMENT '已解锁到第几幕（只前进不回退）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_arc` (`character_id`, `arc_code`)
) ENGINE=InnoDB COMMENT='角色剧情连载进度';

CREATE TABLE `event_logs` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `event_id`    INT          NOT NULL,
  `triggered_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_char_time` (`character_id`, `triggered_at`)
) ENGINE=InnoDB COMMENT='事件触发日志（用于24小时去重）';

-- ============================================================
-- 五、战斗 / PvP / 排行榜（§6：自动战斗检阅养成）
-- ============================================================

CREATE TABLE `battle_logs` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `battle_type` TINYINT      NOT NULL DEFAULT 1 COMMENT '1单机自动战斗 2镜像对战PvP',
  `opponent`    VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '对手描述/镜像对手名',
  `is_win`      TINYINT      NOT NULL DEFAULT 0 COMMENT '胜负（输了也给经验，只少一点）',
  `exp_gain`    INT          NOT NULL DEFAULT 0 COMMENT '获得修为（每场=40×当前等级）',
  `reward_json` JSON         DEFAULT NULL COMMENT '材料/声望奖励',
  `report_text` TEXT         COMMENT '战报文本（交手记录，含≥1条金句）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_char_time` (`character_id`, `created_at`)
) ENGINE=InnoDB COMMENT='战斗记录表（战报检阅成长）';

-- 镜像对手：M1~M3 本地镜像库，零后端即可玩；M4 可升级真人约战（双方提交角色服务端结算）
CREATE TABLE `pvp_mirrors` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `mirror_name` VARCHAR(64)  NOT NULL COMMENT '镜像对手名',
  `power_score` INT          NOT NULL DEFAULT 0 COMMENT '战力分（按战力匹配）',
  `snapshot`    JSON         NOT NULL COMMENT '角色快照：等级/五维/证书/装备/天赋，用于自动结算',
  `is_real`     TINYINT      NOT NULL DEFAULT 0 COMMENT '0本地镜像 1真人提交（M4）',
  `source_char_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '真人来源角色ID（M4）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_power` (`power_score`)
) ENGINE=InnoDB COMMENT='PvP镜像对手库';

-- 排行榜：由角色表战力派生，快照留存供展示（战力榜/考证速度榜/胜场榜）
CREATE TABLE `leaderboard_snapshots` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `board_type`  VARCHAR(32)  NOT NULL COMMENT '榜单：power战力 / cert_speed考证速度 / win胜场',
  `character_id` BIGINT UNSIGNED NOT NULL,
  `score`       BIGINT       NOT NULL DEFAULT 0 COMMENT '榜单分数',
  `rank_no`     INT          NOT NULL DEFAULT 0 COMMENT '名次',
  `snapshot_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_board_rank` (`board_type`, `rank_no`)
) ENGINE=InnoDB COMMENT='成长排行榜快照';

-- ============================================================
-- 六、经济：绩效点流水 / 道具 / 跳蚤市场（§9.3，玩家间买卖）
-- ============================================================

-- 绩效点流水：所有产出与消费留痕，便于通胀控制与防作弊对账
CREATE TABLE `points_ledger` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `change_type` VARCHAR(32)  NOT NULL COMMENT '类型：work工资 / event事件 / battle战斗 / forge锻造 / market交易 / shop外观 / monthly月卡…',
  `amount`      BIGINT       NOT NULL COMMENT '变动量（正=产出 负=消费）',
  `balance_after` BIGINT     NOT NULL COMMENT '变动后余额（对账）',
  `ref_id`      VARCHAR(64)  DEFAULT NULL COMMENT '关联业务ID（订单/战斗/锻造）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_char_time` (`character_id`, `created_at`)
) ENGINE=InnoDB COMMENT='绩效点流水账（唯一货币，通胀控制）';

CREATE TABLE `items` (
  `code`        VARCHAR(32)  NOT NULL COMMENT '道具code',
  `name`        VARCHAR(32)  NOT NULL COMMENT '道具名：改命符…',
  `desc_text`   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '说明',
  `tradeable`   TINYINT      NOT NULL DEFAULT 0 COMMENT '可否在跳蚤市场流通（改命符=1高价流通但不直接售卖）',
  `freq`        VARCHAR(32)  NOT NULL DEFAULT 'low' COMMENT '获取频率：low低频 / normal',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB COMMENT='道具配置表';

CREATE TABLE `character_items` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `item_code`   VARCHAR(32)  NOT NULL,
  `qty`         INT          NOT NULL DEFAULT 0 COMMENT '持有数量',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_item` (`character_id`, `item_code`)
) ENGINE=InnoDB COMMENT='角色道具背包';

-- 跳蚤市场挂单：开放玩家间买卖，绩效点结算+手续费（§9.3.2.1）；禁交易命格/资质/证书
CREATE TABLE `market_listings` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `seller_id`   BIGINT UNSIGNED NOT NULL COMMENT '卖家角色ID',
  `item_type`   VARCHAR(16)  NOT NULL COMMENT '物品类型：equipment装备 / material材料 / appearance外观（禁命格/资质/证书）',
  `item_ref`    VARCHAR(64)  NOT NULL COMMENT '物品引用（装备实例ID/材料code/外观code）',
  `quantity`    INT          NOT NULL DEFAULT 1 COMMENT '数量（材料可多件）',
  `price`       BIGINT       NOT NULL COMMENT '标价（绩效点）',
  `status`      TINYINT      NOT NULL DEFAULT 1 COMMENT '1在售 2已成交 3已下架',
  `listed_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `sold_at`     DATETIME     DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_status` (`status`),
  KEY `idx_seller` (`seller_id`)
) ENGINE=InnoDB COMMENT='跳蚤市场挂单表';

-- 成交记录：服务端转账，防复制/刷单（M4 校验）
CREATE TABLE `market_transactions` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `listing_id`  BIGINT UNSIGNED NOT NULL,
  `seller_id`   BIGINT UNSIGNED NOT NULL,
  `buyer_id`    BIGINT UNSIGNED NOT NULL COMMENT '买家角色ID',
  `price`       BIGINT       NOT NULL COMMENT '成交价（绩效点）',
  `fee`         BIGINT       NOT NULL DEFAULT 0 COMMENT '市场手续费（货币回收阀，抑制通胀）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_listing` (`listing_id`),
  KEY `idx_buyer` (`buyer_id`)
) ENGINE=InnoDB COMMENT='跳蚤市场成交记录';

-- ============================================================
-- 七、视图：成长台账 / 排行榜（§10 成长可视化）
-- ============================================================

-- 成长台账视图：玩家每次上线看到不断变长的一行（战力/证书数/装备等）
CREATE OR REPLACE VIEW `v_growth_ledger` AS
SELECT
  c.id                AS character_id,
  c.name              AS 角色名,
  d.name              AS 命格,
  c.level             AS 修为等级,
  r.name              AS 境界,
  j.name              AS 职业方向,
  c.performance_points AS 绩效,
  c.reputation        AS 声望,
  c.power_score       AS 战力,
  (SELECT COUNT(*) FROM character_certs cc WHERE cc.character_id=c.id AND cc.status=1) AS 证书数,
  (SELECT COUNT(*) FROM character_talents ct WHERE ct.character_id=c.id) AS 天赋数,
  (SELECT COALESCE(SUM(ce.proficiency),0) FROM character_equipment ce WHERE ce.character_id=c.id) AS 总熟练度,
  c.login_days        AS 累计登录天数,
  c.updated_at        AS 最近成长时间
FROM characters c
LEFT JOIN destinies d ON c.destiny_code = d.code
LEFT JOIN realms r ON c.realm_code = r.code
LEFT JOIN jobs j ON c.job_code = j.code;

-- 战力榜视图
CREATE OR REPLACE VIEW `v_leaderboard_power` AS
SELECT
  c.id AS character_id,
  c.name AS 角色名,
  d.name AS 命格,
  c.power_score AS 战力,
  c.level AS 等级,
  RANK() OVER (ORDER BY c.power_score DESC) AS 名次
FROM characters c
LEFT JOIN destinies d ON c.destiny_code = d.code;

-- ============================================================
-- 八、静态配置数据 INSERT（对应 11.1 的 *.json）
-- ============================================================

-- 8.1 命格（6个，平衡验证：各霸一维，离散度11.7%）
INSERT INTO `destinies` (`code`,`name`,`main_attr`,`main_bonus`,`growth_weight`,`bonus_desc`,`intro_text`,`talent_pool`,`dim_strongest`,`sort_order`) VALUES
('juanwang',   '卷王命',   '专业', 6, 0.420, '复习速度+20%', '据说你上辈子是考证机器。',        'pool_juanwang',   '考证效率', 1),
('moyu',       '摸鱼圣体', '精力', 6, 0.420, '摸鱼恢复×2',   '你天生就会在忙里偷闲中满血复活。',  'pool_moyu',       '续航恢复', 2),
('shejiao',    '社交牛人', '口才', 6, 0.420, '事件收益+15%', '走到哪儿都能跟人聊成道友。',        'pool_shejiao',    '事件收益', 3),
('tieren',     '铁人',     '体力', 6, 0.420, '加班伤害-20%', '渡劫如洗澡，加班如泡茶。',          'pool_tieren',     '生存耐力', 4),
('tianxuan',   '天选之子', '运气', 6, 0.420, '暴击率+5%',    '出门捡钱的体质，连摸鱼都爆装备。',  'pool_tianxuan',   '战斗输出', 5),
('pingdan',    '平平无奇', NULL,   0, 0.200, '升级经验+10%', '平平无奇，但成长略快一点点。',      'pool_pingdan',    '成长速度', 6);

-- 8.2 境界/职级（7阶）
INSERT INTO `realms` (`code`,`name`,`min_level`,`min_cert_tier`,`action_points`,`salary_mul`,`realm_text`,`sort_order`) VALUES
('intern',   '实习生',     1,  0, 3, 1.00, '初入江湖，先摸清工位。', 1),
('staff',    '正式员工',  10,  1, 4, 1.50, 'KPI达标，筑基成功，晋升正式员工。', 2),
('supervisor','主管',     20,  2, 4, 2.20, '带上了小小的徒子徒孙。', 3),
('manager',  '经理',      30,  3, 5, 3.00, '开会终于轮到你主持了。', 4),
('director', '总监',      45,  4, 5, 4.00, '你的日程表开始比长江还长。', 5),
('vp',       'VP',        55,  5, 6, 5.00, '头衔三个字母，气势拉满。', 6),
('god',      '打工人之神',60,  6, 6, 5.00, '从实习生到神，你只用了无数个加班夜。', 7);

-- 8.3 职业方向（10个）
INSERT INTO `jobs` (`code`,`name`,`entry_cert`,`growth_style`,`skill_hint`,`is_hidden`,`sort_order`) VALUES
('coder',    '程序员',   '软考初级',     '均衡多段', '默认技能：键盘连击；路线 软考高级→PMP→系统架构师', 0,1),
('lawyer',   '律师',     '法考',         '控制爆发', '默认技能：法条压制；路线 执业证→涉外律师证', 0,2),
('chef',     '厨师',     '中式烹调师初级','速攻多段','默认技能：颠勺三连；路线 高级→营养师→食品安全管理师', 0,3),
('accountant','会计',    '初级会计',     '真实伤害', '默认技能：报表直击；路线 中级→CPA→ACCA', 0,4),
('doctor',   '医生',     '执业医师',     '续航复活', '默认技能：回血处方；路线 规培→主治→副高', 0,5),
('teacher',  '教师',     '教师资格证',   'AOE增益',  '默认技能：板书鼓舞；路线 二级→一级→特级', 0,6),
('builder',  '建筑工人', '特种作业证',   '召唤防御', '默认技能：安全帽盾；路线 二建→一建→增项', 0,7),
('rider',    '外卖骑手', '健康证',       '极速闪避', '默认技能：闪电送单；路线 摩托车驾照→站长认证', 0,8),
('finance',  '金融狗',   '证券从业',     '经济概率', '默认技能：K线预判；路线 基金从业→AFP/CFP→CFA', 0,9),
('civil',    '公务员',   '行测',         '规则压制', '隐藏职业；路线 申论→面试→政审', 1,10);

-- 8.4 证书（每职业入门证+1~2张后续证，四阶示例）
INSERT INTO `certs` (`code`,`name`,`job_code`,`tier`,`is_entry`,`review_days`,`skill_unlock`,`sort_order`) VALUES
('ruankao_c', '软考初级', 'coder', 1,1, 2,'主动：键盘连击 / 被动：bug免疫',1),
('ruankao_h', '软考高级', 'coder', 3,0, 6,'主动：架构重构',2),
('pmp',       'PMP',      'coder', 3,0, 8,'被动：进度掌控',3),
('faka',      '法考',     'lawyer',1,1, 4,'主动：法条压制',1),
('lawyer_h',  '执业证',   'lawyer',2,0, 6,'被动：庭辩加成',2),
('chef_c',    '中式烹调师初级','chef',1,1,2,'主动：颠勺三连',1),
('chef_h',    '高级烹调师','chef',2,0,5,'被动：火候掌控',2),
('acc_c',     '初级会计', 'accountant',1,1,2,'主动：报表直击',1),
('cpa',       'CPA',      'accountant',4,0,12,'被动：真实伤害穿透',2),
('doctor_c',  '执业医师', 'doctor',1,1,5,'主动：回血处方',1),
('teacher_c', '教师资格证','teacher',1,1,3,'主动：板书鼓舞',1),
('builder_c', '特种作业证','builder',1,1,2,'主动：安全帽盾',1),
('rider_c',   '健康证',   'rider',1,1,1,'主动：闪电送单',1),
('fin_c',     '证券从业', 'finance',1,1,2,'主动：K线预判',1),
('civil_c',   '行测',     'civil',1,1,3,'主动：规则压制',1);

-- 8.5 天赋（示例：每命格专属池2个 + 通用池4个，文档示例命名）
INSERT INTO `talents` (`code`,`name`,`pool`,`effect_desc`,`effect_json`,`unlock_level`,`sort_order`) VALUES
('yakang',      '抗压',   'pool_tieren',   '体力+10，加班伤害-15%', JSON_OBJECT('attr','stamina','add',10), 5,1),
('tieren_hard', '铁骨',   'pool_tieren',   '生存+20%',             JSON_OBJECT('mod','survival','mul',1.20), 10,2),
('moyu_talent', '摸鱼天赋','pool_moyu',    '摸鱼恢复×2',           JSON_OBJECT('mod','moyu_recover','mul',2.0), 5,1),
('moyu_zen',   '闭关达人','pool_moyu',    '闭关养神+15精力',       JSON_OBJECT('mod','meditate','add',15), 10,2),
('juanwang',   '卷王',   'pool_juanwang', '复习速度+30%',         JSON_OBJECT('mod','review_speed','mul',1.30), 5,1),
('juan_fast',  '早出技能','pool_juanwang','考证经验+20%',         JSON_OBJECT('mod','cert_exp','mul',1.20), 10,2),
('shejiao_nice','老好人', 'pool_shejiao', '事件负面-20%',         JSON_OBJECT('mod','event_negative','mul',0.80), 5,1),
('shejiao_gift','道友遍天下','pool_shejiao','事件收益+10%',       JSON_OBJECT('mod','event_gain','mul',1.10), 10,2),
('tianxuan_crit','欧皇',  'pool_tianxuan', '暴击率+5%',           JSON_OBJECT('mod','crit','add',0.05), 5,1),
('tianxuan_drop','捡钱体质','pool_tianxuan','材料掉落+15%',       JSON_OBJECT('mod','drop','mul',1.15), 10,2),
('pingdan_steady','稳中求进','pool_pingdan','全属性+2',           JSON_OBJECT('mod','all_attr','add',2), 5,1),
('laohaoren',  '老好人',  'common',        '事件负面-20%',        JSON_OBJECT('mod','event_negative','mul',0.80), 15,1),
('juanwang_c', '卷王',    'common',        '复习速度+30%',        JSON_OBJECT('mod','review_speed','mul',1.30), 20,2),
('moyu_c',     '摸鱼天赋','common',        '摸鱼恢复×2',          JSON_OBJECT('mod','moyu_recover','mul',2.0), 25,3);

-- 8.6 称号（5个）
INSERT INTO `titles` (`code`,`name`,`condition_desc`,`buff_desc`,`buff_json`) VALUES
('cert_hoarder','考证收集癖','集齐10本证','专业+3', JSON_OBJECT('attr','profession','add',3)),
('fail_king',  '挂科大王',  '触发10次搞笑挂科彩蛋','运气+2', JSON_OBJECT('attr','luck','add',2)),
('moyu_caught','摸鱼未遂',  '被老板抓5次','事件负面-10%', JSON_OBJECT('mod','event_negative','mul',0.90)),
('zero_zero_seven','007勋章','累计登录30天','精力上限+10', JSON_OBJECT('mod','energy_cap','add',10)),
('client_killer','甲方克星','通关需求变更10次','对Boss伤害+5%', JSON_OBJECT('mod','boss_dmg','mul',1.05));

-- 8.7 材料 / 装备模板 / 道具（示例）
INSERT INTO `materials` (`code`,`name`,`desc_text`,`is_tradeable`) VALUES
('screw','螺丝','从报废键盘上拧下来的，还带着余温。',1),
('coffee_stain','咖啡渍','第三杯咖啡留下的封印，擦不掉。',1),
('a4_paper','A4纸','打印了正面，背面还能摸鱼写字。',1),
('boss_drop','心魔碎片','渡劫后掉的，顶级装备必需——钱买不到。',1);

INSERT INTO `equipment` (`code`,`name`,`slot`,`rarity`,`base_attack`,`lore_text`,`forge_material`,`forge_cost`) VALUES
('keyboard_1','二手键盘',1,1,10,'前任主人离职那天，把它留在了工位上。','screw',50),
('keyboard_3','定制机械键盘',1,3,35,'据说敲下去的每一下，都在替人加班。','boss_drop',300),
('mouse_2','人体工学鼠标',1,2,20,'握久了会想起那些没写完的周报。','coffee_stain',120),
('laptop_w4','传说笔记本',1,4,80,'开机画面是假的，性能也是假的，只有战力是真的。','boss_drop',1000),
('helmet_1','安全帽',2,1,5,'戴上它，工位的天花板都温柔了些。','screw',40);

INSERT INTO `items` (`code`,`name`,`desc_text`,`tradeable`,`freq`) VALUES
('reroll','改命符','使用后只重抽命格与初始倾向，等级/证书/装备/天赋全部保留，不回退成长。',1,'low');

-- 8.8 事件 / 剧情连载（示例）
INSERT INTO `events` (`code`,`title`,`text`,`weight`,`min_level`,`reward_json`,`story_arc`,`is_easter`) VALUES
('boss_raid','老板突袭','老板从背后拍了拍你的肩："这个需求很简单。"你疯狂切窗口，所幸有惊无险。',20,1, JSON_OBJECT('reputation',20,'current_energy',-10), 'laowang',0),
('easy_demand','简单的需求','"就改个颜色。"——这是本周第17次听到这句话。',25,1, JSON_OBJECT('reputation',10), NULL,0),
('fail_easter','考试翻车','成绩单上写着"再接再厉"，你盯着它发了十分钟呆。',2,1, JSON_OBJECT('reputation',5), NULL,1);

INSERT INTO `story_arcs` (`code`,`title`,`total_eps`,`desc_text`) VALUES
('laowang','老王记仇',4,'从需求被甩给老王，到那杯和解的咖啡。');

INSERT INTO `story_episodes` (`arc_code`,`ep_no`,`day_offset`,`text`,`reward_json`) VALUES
('laowang',1,1,'需求被甩给老王，他笑了笑，没说话。', JSON_OBJECT('reputation',10)),
('laowang',2,2,'老王开始冷淡，路过你的工位时加快了脚步。', JSON_OBJECT('reputation',15)),
('laowang',3,3,'老王在会上点了你的名，语气客气得像冬天。', JSON_OBJECT('reputation',20)),
('laowang',4,4,'你帮老王递了杯咖啡，故事翻篇。', JSON_OBJECT('reputation',30,'material','coffee_stain'));

-- ============================================================
-- 九、完成
-- ============================================================
-- 建表 30 张 + 视图 2 个 + 静态配置数据若干
-- 业务开局流程：INSERT accounts → INSERT characters(seed/destiny) →
--   系统按 seed 派生初始五维 → 做事写 points_ledger → 复习写 character_certs →
--   考证写 character_certs + jobs → 战斗写 battle_logs → 市场写 market_*
