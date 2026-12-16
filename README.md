# 冬青 OS · 个人网站

一个把个人主页做成「操作系统」的网站：**电脑上打开是 macOS 桌面，手机上打开是 iPhone 主屏**，同一个网址自动适配。文章、软件下载、网址导航、作品集、视频、名片……全部做成桌面上的应用和窗口，所有内容都能在后台修改，不用改代码。

基于 **ThinkPHP 8 + MySQL**，前台原生 JS、无构建步骤，首次打开只有约 40KB（不含壁纸）。

![桌面](docs/screenshots/02-desktop.jpg)

---

## 目录

- [界面预览](#界面预览)
- [功能一览](#功能一览)
- [环境要求](#环境要求)
- [本地搭建](#本地搭建)
- [部署到服务器（宝塔面板）](#部署到服务器宝塔面板)
- [后台使用](#后台使用)
- [SEO 与 AI 收录](#seo-与-ai-收录)
- [性能](#性能)
- [安全](#安全)
- [目录结构](#目录结构)
- [二次开发须知](#二次开发须知)
- [常见问题](#常见问题)
- [开源协议](#开源协议)

---

## 界面预览

| 锁屏 | 桌面 |
| --- | --- |
| ![锁屏](docs/screenshots/01-lockscreen.jpg) | ![桌面](docs/screenshots/02-desktop.jpg) |

| 文章窗口（每篇文章有独立网址） | 浏览器 · 网址导航（按分类） |
| --- | --- |
| ![文章](docs/screenshots/03-article.jpg) | ![浏览器](docs/screenshots/04-browser.jpg) |

| DQ Store · 软件下载 | 软件详情页 |
| --- | --- |
| ![DQ Store](docs/screenshots/05-store.jpg) | ![软件详情](docs/screenshots/06-software-detail.jpg) |

| 终端：用一句话搜全站 | 后台 · 桌面布局 |
| --- | --- |
| ![终端](docs/screenshots/07-terminal.jpg) | ![桌面布局](docs/screenshots/09-admin-desk.jpg) |

**手机版**：iPhone 主屏风格，左右滑动翻页；App 页、阅读页都针对手机排版。

![手机版](docs/screenshots/08-mobile.jpg)

**后台**：所有内容在后台维护，网址介绍用富文本编辑器（可插图）。

![后台编辑器](docs/screenshots/10-admin-editor.jpg)

---

## 功能一览

**电脑版（macOS 风格）**
- 锁屏（可关闭；解锁后 3 小时内刷新不再锁屏）、菜单栏、桌面图标、Dock、可拖动 / 缩放 / 最小化 / 最大化的窗口
- 系统应用：终端（关于我 + 站内搜索）、访达（文档）、浏览器（网址导航）、文章、DQ Store（软件下载）、作品集、视频、通讯录（名片）
- 自建应用：跳转链接 / 窗口内打开网页（可只裁剪显示网页的一部分）/ 窗口显示自定义 HTML
- **桌面布局**：后台统一决定电脑桌面、电脑 Dock、手机主屏、手机 Dock 上放哪些图标、什么顺序；文章、文档、软件、网址也能放上去
- 自定义右键菜单、可选拦截 F12、窗口主题配色（白 / 灰 / 绿 / 旧报纸 / 深色 / 自定义）

**手机版（iPhone 风格）**
- 主屏左右翻页，按屏幕高度自动排版；首次进入有滑动提示
- 自带 App 页（关于我、文件、作品集、视频、名片），阅读页适配手机
- 应用可单独设置手机上的名称、图标和打开方式
- Safari 上下栏颜色自动跟随壁纸；禁止缩放
- 个人主页链接（B 站、X、微博、知乎）在装了 App 的手机上直接打开 App

**内容**
- 文章：Markdown 编写，每篇独立网址，可同步到「访达」并按标签分组
- DQ Store：上传安装包 / 网盘链接（带提取码）/ 开源地址，每个软件一个详情页
- 网址导航：分类、富文本介绍页、点击计数；支持小程序码类型（电脑悬停、手机点击弹出二维码）
- 作品集、视频、访达文档、通讯录名片、Dock 社交链接（链接或二维码）
- 访问统计：浏览量、访客、来源、设备、点击排行、文章阅读排行

---

## 环境要求

| 项目 | 要求 |
| --- | --- |
| PHP | 8.0 及以上（开发环境 8.5） |
| PHP 扩展 | `pdo_mysql`、`mbstring`、`gd`（需支持 webp）；建议装 `opcache`（明显提速）、`fileinfo` |
| MySQL | 5.7 及以上，字符集 `utf8mb4` |
| Web 服务器 | Nginx（推荐）或 Apache，网站根目录指向 `public/` |
| Composer | 2.x |

---

## 本地搭建

```sh
# 1. 拉代码、装依赖
git clone <仓库地址> dongqing-os && cd dongqing-os
composer install

# 2. 建库建账号（库名、用户名、密码按需修改）
mysql -u root -p -e "
  CREATE DATABASE dongqing DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER 'dongqing'@'localhost' IDENTIFIED BY '你的密码';
  GRANT ALL PRIVILEGES ON dongqing.* TO 'dongqing'@'localhost';
  FLUSH PRIVILEGES;"

# 3. 导入建表脚本（含初始配置和示例内容）
mysql -u dongqing -p dongqing < database/install.sql

# 4. 配置
cp .example.env .env
#    改 .env：DB_NAME / DB_USER / DB_PASS；本地开发把 APP_DEBUG 改成 true、COOKIE_SECURE 改成 false

# 5. 启动
php think run -p 8000 --host 127.0.0.1
```

打开 <http://127.0.0.1:8000> 是前台，<http://127.0.0.1:8000/admin> 是后台。

- 初始后台账号 **`admin` / `dongqing123`**，**登录后马上在左下角「修改密码」改掉**
- 本地想看手机版：浏览器窗口拉窄到 740px 以下，或在网址后加 `?preview=ios`（只在调试模式下有效）

---

## 部署到服务器（宝塔面板）

1. **上传代码**：把项目上传到网站目录（不要带 `.env`、`runtime/`），在网站目录执行 `composer install --no-dev`（或连同 `vendor/` 一起上传）。
2. **网站设置**：
   - 「网站目录」选项目根目录，「运行目录」选 `/public`
   - 「伪静态」选 `thinkphp`（或填下面的 Nginx 规则）
   - 开启 HTTPS，并开启「强制 HTTPS」
3. **数据库**：新建数据库，导入 `database/install.sql`（全新安装）或你从本地导出的完整数据库（迁移）。
4. **配置**：复制 `.example.env` 为 `.env`，填数据库信息；保持 `APP_DEBUG = false`、`COOKIE_SECURE = true`。
5. **权限**：`runtime/`、`public/uploads/` 的所有者改成运行 PHP 的用户（宝塔是 `www`）。
6. **PHP 扩展**：宝塔「软件商店 → PHP → 设置 → 安装扩展」，装上 `opcache`、`fileinfo`。
7. **后台收尾**：登录后台改密码；「设置 → SEO 与分享」填网站域名（如 `https://example.com`）；把 `/sitemap.xml` 提交到百度、Google 站长平台。

**之后更新代码**：覆盖上传改动的文件 → 删掉服务器上的 `runtime/` 目录（尤其是**数据库加了字段、或导入了新数据库之后，必须删**）→ 后台随便保存一次设置（让访客浏览器拿到新数据）。

> 关闭调试模式（`APP_DEBUG = false`）时，框架会把每张表的字段清单缓存在 `runtime/cache/` 里，而且不会过期。数据库结构变了却不清缓存，新字段就读不到。

### Nginx 配置参考

```nginx
root /www/wwwroot/你的项目/public;
index index.php index.html;

# 伪静态：找不到的文件交给 ThinkPHP
location / {
    if (!-e $request_filename) {
        rewrite ^(.*)$ /index.php?s=$1 last;
    }
}

# 压缩
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;

# 静态资源长缓存（改了 CSS/JS 要更新模板里的 ?v= 版本号）
location ^~ /static/ {
    expires 30d;
    access_log off;
}

# 上传的文件名都是随机的，可以缓存很久；并禁止上传目录执行 PHP
location ^~ /uploads/ {
    expires 365d;
    add_header Cache-Control "public, immutable";
    location ~ \.php$ { deny all; }
}
```

上传大安装包时，PHP 的 `upload_max_filesize`、`post_max_size` 和 Nginx 的 `client_max_body_size` 都要调大（如 500M）。

---

## 后台使用

| 菜单 | 管什么 |
| --- | --- |
| 仪表板 / 访问统计 | 内容数量、最近操作；访问量、来源、设备、点击和阅读排行 |
| 文章管理 | 写文章（Markdown，支持插图、预览、定时发布），可同步到「访达」 |
| 软件下载 | DQ Store 里的软件：图标、平台、版本、下载方式（安装包 / 网盘 / 官网）、开源地址 |
| 网址导航 | 浏览器里的网址：分类、富文本介绍、网址 / 二维码两种类型 |
| 桌面应用 | 自建应用，三种打开方式；可单独设置手机上的名称、图标、打开方式；电脑 / 手机上显不显示和「桌面布局」同步 |
| 桌面视频 / 访达文档 / 作品案例 / 通讯录名片 | 对应窗口里的内容 |
| Dock 链接 | 社交主页链接、二维码（如微信） |
| 设置 → 桌面布局 | **所有图标放在哪、什么顺序都在这里管**：电脑桌面、电脑 Dock、手机主屏、手机 Dock 四个区域 |
| 设置 → 基本信息 | 站点名、你的名字和简介、终端「关于我」、备案号 |
| 设置 → 外观与壁纸 | 头像、电脑 / 手机壁纸、窗口主题配色 |
| 设置 → 系统应用 | 终端、访达等系统应用在电脑 / 手机上的名称和图标 |
| 设置 → 锁屏与启动 | 锁屏开关和样式、进入桌面后自动打开哪些窗口 |
| 设置 → SEO 与分享 | 标题、描述、关键词、网站域名、分享图 |
| 设置 → 右键与防护 | 右键菜单（自定义 / 禁止 / 浏览器默认）、F12 拦截 |

小提示：
- **图标的位置和顺序只在「桌面布局」里调**。应用的「电脑上 / 手机上」显示设置、文章和文档的「显示在电脑桌面」开关都和桌面布局双向同步；文章、软件、文档、网址列表自己的排序只影响页面里内容的顺序，和图标无关
- 手机上 Safari 的上下栏只能是纯色，**手机壁纸用纯色或上下边缘是纯色的图片**，衔接最好
- 「窗口打开网址」依赖对方网站允许被嵌入；X、微信等禁止嵌入的网站请用「跳转链接」
- 想让手机直接打开 App，链接填个人主页地址：B 站 `https://space.bilibili.com/UID`、X `https://x.com/用户名`、微博 `https://weibo.com/u/数字ID`、知乎 `https://www.zhihu.com/people/xxx`

---

## SEO 与 AI 收录

- 搜索引擎和 AI 爬虫（百度、Google、必应、GPTBot、ClaudeBot 等）访问时拿到的是**独立的 HTML 页面**：首页是介绍页，文章 / 软件 / 网址是完整的阅读页；普通访客看到的是桌面和窗口，内容是同一份
- 每篇文章、每个软件、每个网址都有独立网址、标题、描述、分享卡片和结构化数据（JSON-LD）
- `/sitemap.xml`（带真实更新日期和图片）、`/robots.txt`、`/feed.xml`（RSS）、`/llms.txt`（给 AI 看的网站说明）
- 页面按设备输出不同版本，响应带 `Vary: User-Agent, Cookie`；用 CDN 缓存 HTML 时要按这两项区分

---

## 性能

- 首次打开约 40KB（gzip 后，不含壁纸）：前台图标只打包用到的几十个（`public/static/lib/fa-lite/`），完整图标库只给后台用
- 桌面数据（应用、文章列表等）放在 `/os-data`，不塞进 HTML；按数据版本号让浏览器长期缓存，服务器端也缓存，后台保存内容时版本号自动更新
- 关闭调试模式后，首页每次只查 1 次数据库；单个 PHP 进程本地压测首页约 570 次/秒
- 前台不开会话、不发 Cookie；外站网页、视频播放器只在打开窗口时才加载
- 带宽小的服务器建议给 `/static`、`/uploads` 开 CDN，壁纸压缩到 100KB 以内

---

## 安全

- 后台：登录失败 5 次锁 15 分钟、登录后更换会话 ID、密码 bcrypt 加密、所有写操作校验 CSRF、所有增删改记录操作日志
- 前台输出全部转义；富文本按白名单过滤（去掉脚本、事件、`javascript:` 链接）；自定义 HTML 应用在沙箱 iframe 里运行
- 上传：扩展名白名单 + 校验真实图片类型；安装包只允许常见安装包格式；删除 / 更换软件时同时删除旧安装包
- 安全响应头：`X-Frame-Options`、`X-Content-Type-Options`、`Referrer-Policy`、`Permissions-Policy`
- 「禁止 F12」只能拦快捷键，从浏览器菜单仍可打开开发者工具，不能当作安全手段

---

## 目录结构

```
app/
  admin/              后台（控制器、Service、视图）
  home/               前台（控制器、Service、视图）
  common/
    model/            数据模型
    service/          公共服务：上传、富文本过滤、桌面布局、系统应用清单、数据版本、统计、日志……
  middleware/         安全响应头、CSRF、会话有效期
config/               框架配置（数据库读 .env）
database/install.sql  全新安装用的建表脚本（与当前表结构一致）
public/
  index.php           入口
  static/
    css/home/         前台样式：os.css 公共、mac.css 电脑版、ios.css 手机版、article.css 阅读页、icons.css 图标
    js/os/            前台脚本：common.js 公共、mac.js 电脑版、ios.js 手机版、icons.js 预设图标
    lib/              Vue 3、Font Awesome（后台）、fa-lite（前台精简图标）、SweetAlert2
  uploads/            上传的文件（不进仓库）
tools/build_icons.py  重新生成前台精简图标库
view/404.html         404 页面
```

分层约定：**路由 → 控制器（只取参数、调 Service、返回响应）→ Service（业务逻辑）→ 模型**；不直接用 `Db::` 查库，全部走模型。

---

## 二次开发须知

- **改了 CSS / JS**：更新模板里引用它的 `?v=` 版本号（用一个新值，不要复用旧值），否则访客浏览器会继续用缓存
- **前台用到新的 Font Awesome 图标**：重新生成精简图标库，再改模板里 `fa-lite.css` 的 `?v=`
  ```sh
  python3 -m venv /tmp/ftenv && /tmp/ftenv/bin/pip install fonttools brotli
  /tmp/ftenv/bin/python tools/build_icons.py
  ```
- **桌面数据 `/os-data` 的结构变了**（前台要用新字段）：改 `app/common/service/DataVersionService.php` 里的 `SCHEMA`，所有访客会重新下载
- **系统应用（终端、访达等）的名称、顺序**：只在 `app/common/service/SysAppService.php` 维护一份
- **改了表结构**：同步修改 `database/install.sql`
- ThinkPHP 模板里的内联脚本不要写 `{if`、`{foreach` 这类紧挨着的写法（会被当成模板标签），在 `{` 后加空格

---

## 常见问题

**上传图片提示「上传失败」或 `finfo` 相关错误**
服务器 PHP 没装 `fileinfo` 不影响（代码已兼容），多半是 `public/uploads/` 没有写权限：把它的所有者改成 `www`。

**部署后桌面卡在锁屏 / 手机上什么都没有**
桌面数据 `/os-data` 没加载出来。检查伪静态是否配置，以及 Nginx 是否把这个地址当成静态文件拦截了。

**某个页面白屏 / 报「页面错误」，但把 `APP_DEBUG` 改成 `true` 就好了**
多半是数据库加过字段，但 `runtime/cache/` 里还是旧的字段缓存（调试模式下不用这个缓存，所以正常）。删掉 `runtime/` 目录，再把 `APP_DEBUG` 改回 `false` 即可。具体错误可以看 `runtime/home/log/` 下当天的日志。

**改了内容，前台没变**
删掉服务器上 `runtime/` 下的缓存，并在后台随便保存一次设置。

**iPhone Safari 顶部 / 底部是深色条**
手机壁纸用纯色或上下边缘是纯色的图片，Safari 会取壁纸边缘的颜色。

**微信里点 B 站、X 打不开 App**
微信会拦截所有唤起 App 的方式，这是微信的限制，会照常打开网页。

---

## 开源协议

本项目以 [MIT 协议](LICENSE) 开源：可以自由使用、修改、商用，只需保留原版权声明。

项目用到的 ThinkPHP 框架和其他依赖各自遵循原有的开源协议（ThinkPHP 为 Apache-2.0）。
