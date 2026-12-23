-- ============================================================
-- 《证道打工人》V0.3.1 成长来源重构 - 数据库增量迁移
-- 库：zhengdao_dagongren
-- 变更：签到取代日常三件事、考证改花绩效点、打斗绑定练级场所
--       行动点取消→精力机制、PvP 严格 0 修为
-- ============================================================

USE `zhengdao_dagongren`;

-- ------------------------------------------------------------
-- 1. characters 表：新增签到字段、精力字段，调整语义
-- ------------------------------------------------------------
ALTER TABLE `characters`
  ADD COLUMN `signin_days`        INT  NOT NULL DEFAULT 0  COMMENT '连续签到天数（7天循环，断签归零）' AFTER `login_days`,
  ADD COLUMN `last_signin_date`   DATE DEFAULT NULL        COMMENT '上次签到日期（每日一次判定）' AFTER `signin_days`,
  ADD COLUMN `max_energy`         INT  NOT NULL DEFAULT 100 COMMENT '精力上限：基础100+精力属性×5+(月卡?25:0)，每日5:00回满' AFTER `current_energy`,
  MODIFY COLUMN `current_energy`  INT  NOT NULL DEFAULT 100 COMMENT '当前精力：打斗每场耗20，每日5:00回满至max_energy',
  MODIFY COLUMN `review_points`   INT  NOT NULL DEFAULT 0  COMMENT '[废弃] 原复习度池，考证改为花绩效点，保留字段兼容旧数据',
  MODIFY COLUMN `action_points`   TINYINT NOT NULL DEFAULT 0 COMMENT '[废弃] 原行动点，三件事合并签到后取消，保留字段兼容旧数据',
  MODIFY COLUMN `monthly_card_until` DATE DEFAULT NULL      COMMENT '月卡到期日：每日精力上限+25（原+1行动点），只影响场次不影响单次收益';

-- ------------------------------------------------------------
-- 2. certs 表：新增考证定价（花绩效点，绩效够即通过）
-- ------------------------------------------------------------
ALTER TABLE `certs`
  ADD COLUMN `exam_cost` INT NOT NULL DEFAULT 300 COMMENT '考证花费绩效点：初级300/中级800/高级2000/专家5000，绩效够即通过' AFTER `review_days`,
  MODIFY COLUMN `review_days` INT NOT NULL DEFAULT 1 COMMENT '[废弃] 原复习所需天数，考证改为花绩效点，保留字段兼容';

UPDATE `certs` SET `exam_cost` = CASE `tier`
  WHEN 1 THEN 300 WHEN 2 THEN 800 WHEN 3 THEN 2000 WHEN 4 THEN 5000 ELSE 300 END;

-- ------------------------------------------------------------
-- 3. realms 表：action_points 列语义改为"精力上限增量"
-- ------------------------------------------------------------
ALTER TABLE `realms`
  CHANGE COLUMN `action_points` `energy_bonus` TINYINT NOT NULL DEFAULT 0
  COMMENT '精力上限增量（原行动点基数）：实习生0/正式员工20/主管40/经理60/总监80/VP100/打工人之神120';

UPDATE `realms` SET `energy_bonus` = CASE `code`
  WHEN 'intern' THEN 0 WHEN 'staff' THEN 20 WHEN 'supervisor' THEN 40
  WHEN 'manager' THEN 60 WHEN 'director' THEN 80 WHEN 'vp' THEN 100
  WHEN 'god' THEN 120 ELSE 0 END;

-- ------------------------------------------------------------
-- 4. 新增：签到记录表（每日签到流水，可追溯连签）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `signin_logs` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `signin_date` DATE NOT NULL COMMENT '签到日期',
  `day_in_cycle` TINYINT NOT NULL COMMENT '7天循环中的第几天(1~7)',
  `perf_gain`   INT NOT NULL DEFAULT 0 COMMENT '本次获得绩效点',
  `bonus_json`  JSON DEFAULT NULL COMMENT '额外奖励（第7天给材料等）',
  `created_at`  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_char_date` (`character_id`, `signin_date`),
  KEY `idx_char` (`character_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='每日签到流水（只发货币，零修为）';

-- ------------------------------------------------------------
-- 5. 新增：练级场所表（唯一修为来源的载体，按等级固定）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `training_zones` (
  `id`            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `code`          VARCHAR(32) NOT NULL COMMENT '场所code',
  `name`          VARCHAR(64) NOT NULL COMMENT '场所名（趣味化）',
  `min_level`     INT NOT NULL COMMENT '解锁等级门槛（达级自动开放）',
  `max_level`     INT NOT NULL COMMENT '等级段上限',
  `guardian_name` VARCHAR(64) NOT NULL COMMENT '镇守怪名（趣味化）',
  `exp_factor`    INT NOT NULL COMMENT '单场修为系数：修为=exp_factor×当前等级(45~50)',
  `recommend_power` INT NOT NULL DEFAULT 0 COMMENT '推荐战力（低于则胜率/修为打折，但不回退）',
  `drop_material_code` VARCHAR(64) DEFAULT NULL COMMENT '掉落材料code（见 materials）',
  `energy_cost`   INT NOT NULL DEFAULT 20 COMMENT '每场精力消耗',
  `sort_order`    TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`),
  KEY `idx_level` (`min_level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='练级场所配置（按等级固定，唯一修为来源）';

INSERT INTO `training_zones` (`code`,`name`,`min_level`,`max_level`,`guardian_name`,`exp_factor`,`recommend_power`,`drop_material_code`,`energy_cost`,`sort_order`) VALUES
('zone_cubicle', '工位秘境',   1, 10, '卡纸纸灵',       45, 100,  'paperclip',  20, 1),
('zone_pantry',  '茶水间',     11,20, '咖啡渍妖',       46, 300,  'coffee_bean',20, 2),
('zone_meeting', '大会议室',   21,30, '例会心魔',       47, 600,  'meeting_note',20,3),
('zone_openspace','开放工区',  31,40, '夺命连环 call',  48, 1000, 'headphone',  20, 4),
('zone_boss',    '老板办公室', 41,50, '需求变更怪',     49, 1600, 'req_doc',    20, 5),
('zone_board',   '顶楼董事会', 51,60, '年度述职 BOSS',  50, 2400, 'review_ppt', 20, 6)
ON DUPLICATE KEY UPDATE `name`=VALUES(`name`), `exp_factor`=VALUES(`exp_factor`);

-- ------------------------------------------------------------
-- 6. materials 表：补齐场所掉落材料（若原表没有则插入）
-- ------------------------------------------------------------
INSERT INTO `materials` (`code`,`name`,`desc_text`,`is_tradeable`)
VALUES
('paperclip','回形针','工位秘境产出，基础锻造材料',1),
('coffee_bean','咖啡豆','茶水间产出，锻造材料',1),
('meeting_note','会议纪要','大会议室产出，中级锻造材料',1),
('headphone','降噪耳机','开放工区产出，高级锻造材料',1),
('req_doc','需求文档','老板办公室产出，稀有锻造材料',1),
('review_ppt','述职 PPT','顶楼董事会产出，顶级锻造材料（钱买不到）',1)
ON DUPLICATE KEY UPDATE `name`=VALUES(`name`);

-- ------------------------------------------------------------
-- 7. battle_logs 表：强化 PvP 零修为约束（exp_gain 默认0 + 校验）
-- ------------------------------------------------------------
ALTER TABLE `battle_logs`
  MODIFY COLUMN `exp_gain` INT NOT NULL DEFAULT 0 COMMENT '修为获得：PvE场所>0；PvP对战强制0（硬规则）';

-- ------------------------------------------------------------
-- 8. points_ledger：新增签到流水类型注释（change_type 值扩展）
-- ------------------------------------------------------------
-- change_type 枚举扩展：signin(签到) / exam(考证花费) / forge(锻造花费) / market(市场) / work(旧数据)
-- 字段本身为字符串，无需改结构；此处仅记录约定。

SELECT '迁移完成：签到字段 + 考证定价 + 练级场所表 + 6个场所 + 6种材料 + PvP零修为约束' AS result;

-- ============================================================
-- 9. 工位模块（农场式挂机打工）：财富等级 + 工种 + 工位状态
-- ============================================================

-- 9.1 characters：累计获得绩效（财富等级依据，只增不减）
ALTER TABLE `characters`
  ADD COLUMN `total_performance` BIGINT NOT NULL DEFAULT 0 COMMENT '累计获得绩效（财富等级A1-A12依据）';

UPDATE `characters` c
SET c.`total_performance` = (
  SELECT COALESCE(SUM(pl.amount),0) FROM `points_ledger` pl
  WHERE pl.character_id = c.id AND pl.amount > 0
);

-- 9.2 财富等级 A1-A12：每升一级多 1 个工位（A1 两个，A12 十三个）
CREATE TABLE IF NOT EXISTS `wealth_levels` (
  `code` VARCHAR(8) NOT NULL COMMENT '等级编码 A1..A12',
  `sort_order` INT NOT NULL DEFAULT 1 COMMENT '序号1-12',
  `name` VARCHAR(32) NOT NULL COMMENT '称号',
  `min_performance` BIGINT NOT NULL DEFAULT 0 COMMENT '累计绩效门槛',
  `workstation_count` INT NOT NULL DEFAULT 2 COMMENT '可用工位数',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='财富等级（决定工位数量）';

INSERT INTO `wealth_levels` (`code`,`sort_order`,`name`,`min_performance`,`workstation_count`) VALUES
('A1', 1,  '月光实习生', 0,           2),
('A2', 2,  '精算学徒',   2000,        3),
('A3', 3,  '铜牌社畜',   10000,       4),
('A4', 4,  '银牌社畜',   50000,       5),
('A5', 5,  '金牌社畜',   200000,      6),
('A6', 6,  '部门卷王',   800000,      7),
('A7', 7,  '公司卷王',   3000000,     8),
('A8', 8,  '行业卷王',   10000000,    9),
('A9', 9,  '绩效狂魔',   30000000,    10),
('A10',10, '打工宗师',   100000000,   11),
('A11',11, '年薪传说',   300000000,   12),
('A12',12, '打工皇帝',   1000000000,  13)
ON DUPLICATE KEY UPDATE `name`=VALUES(`name`), `min_performance`=VALUES(`min_performance`), `workstation_count`=VALUES(`workstation_count`);

-- 9.3 工种配置：时间越长绩效越多，高级工种需要更高财富等级
CREATE TABLE IF NOT EXISTS `work_types` (
  `code` VARCHAR(32) NOT NULL,
  `name` VARCHAR(32) NOT NULL,
  `icon` VARCHAR(8) NOT NULL DEFAULT '💼',
  `duration_minutes` INT NOT NULL,
  `base_reward` BIGINT NOT NULL,
  `min_wealth` INT NOT NULL DEFAULT 1 COMMENT '需要的财富等级序号',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工种配置（不同时长不同绩效）';

INSERT INTO `work_types` (`code`,`name`,`icon`,`duration_minutes`,`base_reward`,`min_wealth`) VALUES
('tidy',     '整理工位', '🧹', 5,    15,    1),
('report',   '填写周报', '📝', 15,   50,    1),
('print',    '跑腿打印', '🖨', 30,   110,   2),
('excel',    '熬制表格', '📊', 60,   250,   3),
('ppt',      '深夜做PPT','📽', 120,  550,   4),
('overtime', '通宵上线', '🌙', 240,  1200,  5),
('codeship', '闭关写代码','💻', 480, 3000,  7)
ON DUPLICATE KEY UPDATE `name`=VALUES(`name`), `duration_minutes`=VALUES(`duration_minutes`), `base_reward`=VALUES(`base_reward`), `min_wealth`=VALUES(`min_wealth`);

-- 9.4 工位状态：每个角色最多 13 个工位，按财富等级逐步开放
CREATE TABLE IF NOT EXISTS `character_workstations` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `character_id` BIGINT UNSIGNED NOT NULL,
  `slot_no` INT NOT NULL COMMENT '工位序号 1..N',
  `work_code` VARCHAR(32) NULL COMMENT '当前工种',
  `started_at` DATETIME NULL,
  `finish_at` DATETIME NULL,
  `coffee_used` TINYINT NOT NULL DEFAULT 0 COMMENT '咖啡增益：收获×2',
  `whip_count` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_char_slot` (`character_id`,`slot_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工位状态（农场式挂机打工）';

SELECT '迁移完成：工位模块（财富等级A1-A12 + 7种工种 + 工位状态表）' AS result;
