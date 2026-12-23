# 打工证道台部署记录

2026-12-22 已在原服务器切换到 `2026-12-22-13-35-43.zip` 提供的 Vue 3 前端和 FastAPI 后端。原文件未经修改，SHA-256 为 `02ae448f1bbd61f89be3696dd7712ba0b662af3d7dbe6383371149b04471cdad`。

## 玩家入口

- [游戏首页](https://82.156.139.106/)支持公开注册。选择「注册一个新号」，用户名至少 3 个字符，密码至少 6 个字符。请使用独立的长密码。原有的两个账号和存档留在旧库，未导入新版。
- [表格伪装页](https://82.156.139.106/disguise)的标签页标题为「区域销售费用汇总」。在输入框和下拉框外按空格切换，也可双击表格返回游戏。旧书签 `/play` 自动跳转至首页。

## 上线内容

- MySQL 8.4 独立库 `zhengdao_dagongren` 有 30 张表和 2 个视图。应用仅通过本机套接字访问。服务配置和登录签名密钥由系统从 `/etc/zhengdao/app.env` 加载，源码包及运行包均不包含线上凭据和玩家数据。
- 关闭原包的无限精力测试账号，修正 MySQL 排序规则冲突，加入登录限流和会话过期校验。修复市场成交时只扣款、未交付物品的问题，支持上架时预留物品和撤单返还。修正刷新后伪装页的切换和提示显示。
- 切换前用两个临时账号验证了切磋、市场交割和撤单。公网验证了注册、登录、签到、战斗、退出后重登、进度保留和表格切换。验证账号已经清理。未进行多人并发压测或完整成长周期测试。

## 服务器维护

Ubuntu 上的 Caddy 通过 `/etc/caddy/Caddyfile` 将 HTTPS 请求转到 `127.0.0.1:8326`。应用单进程运行，部分读写使用进程内锁，扩容前须先处理跨进程并发。当前版本目录为 `/opt/zhengdao/releases/20261222-083948`，服务通过 `/opt/zhengdao/current` 启动。

```bash
systemctl is-active zhengdao mysql caddy zhengdao-backup.timer xingjian-cert.timer
sudo journalctl -u zhengdao.service -n 50 --no-pager
curl -fsS https://82.156.139.106/api/health
sudo systemctl start zhengdao-backup.service
sudo ls -lh /var/backups/zhengdao/
```

每天北京时间 04:15 执行 MySQL 备份。压缩文件 `/var/backups/zhengdao/game-*.sql.gz` 保留约 14 天。已试跑并检查压缩文件完整性。备份只在本机，未配置异地副本。

旧服务 `xingjian.service` 和旧定时备份 `xingjian-backup.timer` 已停用。旧数据库保留，旧程序、入口配置、服务文件和停服后的 `last-xingjian.sql.gz` 存放在 `/var/backups/zhengdao/previous/office-PqVUBHSe/`。不要将旧 SQL 直接导入新库。

HTTPS 仍使用 `xingjian-cert.timer` 续期，切换后模拟续期成功。保留公网 80、443 端口以及 `/opt/xingjian/certbot`、`/var/www/xingjian-acme`、`/etc/caddy/xingjian-tls`、`/usr/local/sbin/xingjian-renewed`。不要随旧应用删除这些组件。

## 重新构建与更新

在工作区根目录执行以下 PowerShell 命令。如果使用单独的源码包，先解压到名为 `zhengdao` 的子目录。

```powershell
Set-Location zhengdao/web
npm.cmd ci --ignore-scripts
npm.cmd run build
Set-Location ../..
python zhengdao/deploy/package.py
Get-FileHash -LiteralPath release/zhengdao-ubuntu.tar.gz -Algorithm SHA256
```

`release/zhengdao-source.tar.gz` 用于保留源码。`release/zhengdao-ubuntu.tar.gz` 包含构建好的前端、后端、初始化 SQL 和 systemd 安装脚本。本次上线运行包的 SHA-256 为 `ab78f4e9e239a2088c28a64acc05505cb8cb5b0e98f7bb554c649f9582715e0c`。重新打包后请使用新生成的校验值。

运行包用于已有 MySQL、systemd 和 Python 环境的服务器。当前服务器已配好 Python 3.14 虚拟环境 `/opt/zhengdao/venv`。首次准备环境或有依赖变更时，在已核对校验值并解压的运行包目录执行以下命令。

```bash
sudo python3.14 -m venv /opt/zhengdao/venv
sudo /opt/zhengdao/venv/bin/python -m pip install -r server/requirements-linux.txt
```

常规更新在新运行包解压目录执行以下命令。脚本使用本机 MySQL 管理权限，首次装机会创建独立数据库并按顺序导入两个 SQL 文件。已有配置时先备份，随后更新服务。不要手动重复导入初始化脚本。将来涉及表结构变动的版本需要单独准备增量迁移。入口和证书由 Caddy 与 Certbot 单独维护。

```bash
sudo bash deploy/install.sh
curl -fsS http://127.0.0.1:8326/api/health
curl -fsS https://82.156.139.106/api/health
```
