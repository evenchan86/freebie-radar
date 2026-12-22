#!/usr/bin/env python3
"""生成每日福利 HTML 日报 v6（只读汇总，不代领不下单）。

每条带中文「是什么 / 怎么用 / 适合 / 注意 / 领取入口 / 数据核对时间」，
词条来自 ../data/glossary.json；无词条时退到按 category/specialty 的通用说明
（GENERAL 表，标「通用说明」，不冒充服务专属说明）。

输入（由 fetch_sources.py 抓取，目录由 WL_DATA 指定，默认脚本所在目录）：
  openrouter_models.json  ffd_flat.json  fq_services.json  byok.md
输出：
  WL_OUT 指定的路径（默认 /tmp/wl_daily.html），单文件自包含 HTML（零外部依赖）
  WL_FALLBACK 指定路径（默认 ~/.orca/bots/bot-2/daily.html；设为空则跳过）
用法：WL_DATA=<dir> WL_OUT=<file> WL_FALLBACK= python3 -I build_digest.py
"""
import json
import html
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('WL_DATA', HERE)
sys.path.insert(0, HERE)
from reasons_zh import zh_reason  # noqa: E402

OUT = os.environ.get('WL_OUT', '/tmp/wl_daily.html')
FALLBACK = os.environ.get('WL_FALLBACK', os.path.expanduser('~/.orca/bots/bot-2/daily.html'))
GLOSSARY = os.path.join(os.path.dirname(HERE), 'data', 'glossary.json')

# 无词条时的通用说明（按 category / specialty），页面标「通用说明」
GENERAL = {
    'llm-api': ('大模型 API 服务，用 OpenAI 兼容方式调用对话/补全', ['注册拿 API key', 'base_url 指向服务文档给的端点', '模型填该服务的模型 id']),
    'ai-coding': ('AI 编码工具/平台，帮写代码、审查或自动改仓库', ['注册账号', '装客户端/扩展或连仓库', '派任务或直接在编辑器里用']),
    'ai-app': ('AI 应用生成器，描述需求生成可运行的应用', ['注册账号', '输入需求描述', '在线迭代并发布']),
    'database': ('数据库服务，存业务数据并提供查询 API', ['注册建实例', '拿连接串或 API key', '建表后读写']),
    'hosting': ('应用/站点托管平台，把代码部署上线', ['注册连仓库', '配置构建与部署', '绑定域名']),
    'storage': ('对象/文件存储服务，存图片、备份等文件', ['注册建 bucket', '拿 access key', '用 SDK/API 上传下载']),
    'search': ('搜索服务，给产品加站内搜索能力', ['注册建索引', '灌入数据', '前端接搜索组件']),
    'voice': ('语音服务：转文字、配音或语音 agent', ['注册拿 key', '按文档调对应端点', '上传音频或传文本']),
    'images': ('图像生成/编辑服务，输入提示词出图', ['注册账号', '输入提示词', '生成并下载']),
    'video': ('视频生成服务，输入提示词出视频', ['注册账号', '输入提示词', '生成并下载']),
    'music': ('音乐生成服务，输入描述出人声歌曲', ['注册账号', '输入歌词或描述', '生成并下载']),
    'email': ('邮件发送服务，发事务/营销邮件', ['注册配发信域名', '拿 key', '用 API/SDK 发送']),
    'monitoring': ('监控/日志服务，看服务健康与错误', ['注册接入数据源', '配告警', '在面板查看']),
    'auth': ('认证/用户管理服务，接管登录注册', ['注册建应用', '配回调域名', '前端接 SDK']),
    'analytics': ('数据分析服务，看产品用量与漏斗', ['注册接入埋点', '看报表', '配事件']),
    # 补全 freequota 全部 category（验收要求：通用说明要有信息量，不许空话）
    'ai-coding': ('AI 编码工具/平台：补全、对话、审查或自动改仓库代码', ['注册账号', '装 IDE 扩展/CLI 或连仓库', '在编辑器里派任务或直接对话']),
    'ai-education': ('AI 学习/教育服务：讲解、出题、批改或陪练', ['注册账号', '输入问题或上传材料', '获取讲解/题目/反馈']),
    'llm-api': ('大模型 API：用 OpenAI 兼容方式调用对话、补全、向量化', ['注册拿 API key', 'base_url 指向服务文档给的端点', '模型填该服务的模型 id']),
    'ai-productivity': ('AI 效率工具：整理笔记、日程、邮件或文档工作流', ['注册账号', '接入数据源或导入内容', '用 AI 自动整理/生成']),
    'ai-app': ('AI 应用生成器或 AI 助手网页/App：描述需求生成应用或直接对话', ['注册账号', '网页/App 登录', '输入需求或对话使用']),
    'ai-design': ('AI 设计服务：生成界面、海报、logo 或设计素材', ['注册账号', '输入提示词或选模板', '生成并编辑导出']),
    'speech': ('语音服务：语音转文字、文字转语音或语音 agent', ['注册拿 API key', '按文档调对应端点', '上传音频或传文本']),
    'ai-video': ('AI 视频生成/编辑：数字人、字幕、剪辑或文生视频', ['注册账号', '上传素材或输入脚本/提示词', '生成并导出']),
    'ai-image-editing': ('AI 图像生成/编辑：文生图、修图或风格化', ['注册账号', '输入提示词或上传图片', '生成并下载']),
    'image': ('图片服务：存储、变换、优化与 CDN 分发', ['注册建账户/桶', '上传媒体', '用 URL 参数或 SDK 处理分发']),
    'hosting': ('应用/站点托管：把代码部署上线并对外提供访问', ['注册连 Git 仓库', '配置构建与部署', '绑定域名看日志']),
    'ai-agents': ('AI agent 平台：派任务给 agent 自动搜索、执行或生成', ['注册账号', '描述任务或连接工具', 'agent 自动完成并汇报']),
    'database': ('数据库服务：存业务数据并提供查询 API/连接', ['注册建实例', '拿连接串或 API key', '建表后读写']),
    'ai-audio': ('音频服务：配音、消音、stem 分离或语音合成', ['注册账号', '上传音频或输入文本', '生成并下载']),
    'search-api': ('搜索 API：给产品加网页/站内搜索与结果接口', ['注册拿 API key', '按文档调搜索端点', '前端展示结果']),
    'video': ('视频服务：生成、编辑、字幕或转码', ['注册账号', '上传素材或输入提示词', '生成并导出']),
    'ai-marketing': ('AI 营销服务：生成文案、素材或自动化营销流程', ['注册账号', '接入品牌/产品资料', '生成内容并投放']),
    'ai-writing': ('AI 写作服务：起草、改写、润色或续写文本', ['注册账号', '输入要点或粘贴草稿', '生成并修改']),
    'ai-resume': ('AI 简历/求职服务：改简历、写求职信或模拟面试', ['注册账号', '粘贴经历或上传简历', '生成优化版本']),
    'other-dev': ('开发者工具/后端服务：见链接文档确定具体用法', ['注册拿 key', '按文档接入', '在代码里调用']),
    'scraping': ('网页抓取/数据提取服务：把网页变成结构化数据', ['注册拿 API key', '提交目标 URL', '取回结构化结果']),
    'ai-data': ('AI 数据服务：数据标注、清洗、嵌入或数据集处理', ['注册账号', '上传或接入数据', '按任务处理导出']),
    'embeddings': ('向量化服务：把文本/图片转成向量供检索与聚类', ['注册拿 API key', '调 embedding 端点', '存入向量库检索']),
    'email': ('邮件服务：发事务/营销邮件或做邮件营销', ['注册配发信域名', '拿 key 或导入联系人', '用 API/面板发送']),
    'auth': ('认证/用户管理：接管登录注册、SSO 与权限', ['注册建应用', '配回调域名', '前端接 SDK/组件']),
    'cms': ('无头 CMS：用 API 管理并下发内容到任意前端', ['注册建空间/项目', '建内容模型', '用 API/GraphQL 取内容']),
    'observability': ('可观测性：指标、日志、追踪看系统健康', ['注册接入数据源', '配仪表盘与告警', '在面板排查']),
    'ai-presentations': ('AI 演示服务：生成幻灯片、文档或演示稿', ['注册账号', '输入主题或大纲', '生成并编辑']),
    'ai-finance': ('AI 金融数据/分析：行情、财报或金融问答', ['注册拿 key', '调数据/分析端点', '取回结果']),
    'maps': ('地图服务：地理编码、路线或地图展示', ['注册拿 API key', '按文档调端点', '前端展示地图']),
    'music-audio': ('音乐/音频生成：作曲、配乐或音频处理', ['注册账号', '输入描述或上传素材', '生成并下载']),
    'ai-infra': ('AI 基础设施：GPU、推理编排或模型部署', ['注册账号', '选模型/资源', '部署或调用端点']),
    'ai-translation': ('AI 翻译服务：多语言翻译与本地化', ['注册拿 key', '输入文本或接入内容', '取回译文']),
    'storage': ('对象/文件存储：存图片、备份、上传等文件', ['注册建桶拿 key', '用 SDK/API 上传', '按需分发']),
    'analytics': ('数据分析：产品用量、漏斗与会话回放', ['注册接入埋点 SDK', '定义事件', '看报表与回放']),
    'ci': ('CI/CD：代码推送后自动构建、测试、部署', ['连代码仓库', '写流水线配置', '看运行日志']),
    'workflow-automation': ('工作流自动化：连接多应用自动执行任务', ['注册选触发器', '连应用与动作', '运行并调试流程']),
    'ai-ecommerce': ('AI 电商服务：商品文案、图片或客服自动化', ['注册账号', '接入商品资料', '生成内容或自动回复']),
    'ai-support': ('AI 客服服务：自动回复、工单或知识库问答', ['注册接入渠道', '导入知识库', '配置自动回复']),
    'ai-health': ('AI 健康服务：健康数据解读或医疗问答（仅供参考）', ['注册账号', '输入问题或数据', '获取参考解读']),
    'ai-real-estate': ('AI 房产服务：房源描述、估价或图像', ['注册账号', '输入房源信息', '生成内容']),
    'error-tracking': ('错误追踪：捕获应用报错并告警定位', ['注册接 SDK', '复现/上报错误', '在面板定位修复']),
    'feature-flags': ('功能开关：灰度发布、A/B 与远程配置', ['注册建 flag', '代码接 SDK 读取', '面板切换开关']),
    'forms': ('表单服务：收集提交、防 spam 并通知', ['注册建表单', '把 form 指向后端 endpoint', '收提交/看面板']),
    'queues': ('队列服务：异步任务、消息排队与定时投递', ['注册建队列', '入队任务', '消费执行']),
    'uptime': ('可用性监控：定时探测站点并告警/状态页', ['注册加监控目标', '配告警渠道', '分享状态页']),
    'chat': ('聊天/实时通信服务：消息、频道与同步', ['注册建应用拿 key', '用 SDK 订阅发布', '接前端']),
    'design': ('设计工具/服务：界面、原型或设计素材', ['注册账号', '建文件或用模板', '协作设计导出']),
    'docs': ('文档/表格协作服务：写文档、表格或知识库', ['注册账号', '建文档/表格', '协作编辑与分享']),
    'ocr': ('OCR/文字识别：从图片/PDF 提取文字', ['注册拿 API key', '上传图片或 PDF', '取回识别文本']),
    'scheduling': ('调度服务：定时任务、排班或预约管理', ['注册建任务/日程', '配置时间规则', '到点自动执行/提醒']),
    'secrets': ('密钥管理：集中存API key/凭据并注入运行环境', ['注册建 secret', '在 CI/运行时注入', '避免明文存储']),
    'security': ('安全服务：扫描、防护或合规检查', ['注册接入资产', '跑扫描', '按报告修复']),
    'testing': ('测试服务：自动化测试、录制回放或实验', ['注册接入项目', '写/录测试', '看结果与报告']),
    'translation': ('翻译服务：文本/文档多语言翻译', ['注册拿 key', '输入文本或上传文档', '取回译文']),
    'monitoring': ('监控服务：指标、日志或可用性看系统健康', ['注册接入数据源', '配仪表盘与告警', '在面板排查']),
    'sms': ('短信服务：发验证码或通知短信', ['注册拿 key', '配发信号码', '用 API 发送']),
}
GENERAL_SPEC = {
    'generalist': ('通用 AI 服务：日常对话、写作与多种任务都能用', ['注册账号', '网页/App 登录直接用，或拿 API key 接入']),
    'specialist': ('面向特定场景的 AI 服务：解决某一类专门任务（详见链接文档）', ['注册账号', '按链接文档接入或网页使用']),
}

GROUP_INTRO = {
    'OpenRouter': '模型市场，一个 key 调多家模型，带 :free 的是免费档',
    'Free for Dev': '老牌开发者免费额度清单，基础设施 / 域名 / API 为主',
    'FreeQuota': 'AI 服务免费额度数据库，每天有人复核，带用途标签',
    'BYOK Models': '可自带 API key 塞进编码工具的免费模型渠道（BYOK = bring your own key）',
}

# 唯一映射表：category / use_cases → 中文用途。下拉选项与卡片 data-use 同源。
USE_CASE_ZH = {
    'chat': '对话', 'write': '写作', 'code': '写代码', 'research': '检索', 'study': '学习',
    'images': '图像', 'image': '图像', 'data': '数据', 'database': '数据库', 'vector': '向量',
    'embeddings': '向量', 'voice': '语音', 'video': '视频', 'music': '音乐',
    'automation': '自动化', 'productivity': '效率', 'agents': '智能体', 'agent': '智能体',
    'design': '设计', 'hosting': '托管', 'marketing': '营销', 'meetings': '会议',
    'analytics': '分析', 'monitoring': '监控', 'security': '安全', 'email': '邮件',
    'storage': '存储', 'auth': '认证', 'testing': '测试', 'presentations': '演示',
    'support': '客服', 'ci': 'CI/CD', 'career': '求职', 'cms': 'CMS', 'scheduling': '调度',
    'translate': '翻译', 'translation': '翻译', 'queues': '队列', 'realtime': '实时',
    'maps': '地图', 'ecommerce': '电商', 'real-estate': '房产', 'docs': '文档',
    'forms': '表单', 'health': '健康', 'finance': '金融', 'payments': '支付',
    'ocr': 'OCR', 'sms': '短信', 'scraping': '抓取', 'secrets': '密钥',
    'uptime': '可用性', 'error-tracking': '错误追踪', 'feature-flags': '功能开关',
    'workflow-automation': '自动化', 'observability': '可观测', 'search-api': '搜索',
    'other-dev': '开发者工具', 'ai-infra': 'AI 基础设施',
}

# 下拉里出现的用途选项（与 USE_CASE_ZH 的 value 同源，去重保序）。
# 必须覆盖 USE_CASE_ZH 全部 value，否则卡片标签会被下拉过滤掉（验收踩过这个坑）。
USE_OPTIONS = ['对话', '写代码', '写作', '检索', '学习', '图像', '语音', '视频', '音乐',
               '设计', '演示', '文档', '自动化', '效率', '智能体', '客服', '营销', '会议',
               '分析', '监控', '安全', '认证', '测试', '邮件', '存储', '数据库', '向量',
               '数据', '托管', 'CI/CD', 'CMS', 'OCR', 'API', 'SSO', 'DAM',
               '翻译', '队列', '实时', '调度', '表单', '地图', '电商', '求职', '金融',
               '健康', '房产', '支付', '抓取', '密钥', '可用性', '错误追踪', '功能开关',
               '可观测', '搜索', '开发者工具', 'AI 基础设施', '基础设施']


def zh_use_cases(raw):
    """把源 use_cases（英文列表/字符串）映射成中文用途列表。"""
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.split(',') if x.strip()]
    out = []
    for x in (raw or []):
        zh = USE_CASE_ZH.get(str(x).strip().lower())
        if zh and zh not in out:
            out.append(zh)
    return out


def esc(x):
    return html.escape(str(x), quote=True)


def norm_url(u):
    u = (u or '').strip().lower()
    u = re.sub(r'^https?://', '', u)
    u = re.sub(r'^www\.', '', u)
    u = u.split('?')[0].split('#')[0].rstrip('/')
    return u


def load_glossary():
    try:
        return json.load(open(GLOSSARY, encoding='utf-8'))
    except Exception:
        return {}


def gloss_key(src, ident):
    """构造词条键，并做规范化（尾斜杠、www、大小写），与页面侧一致。"""
    ident = (ident or '').strip()
    if src == 'ffd':
        ident = norm_url(ident)
        ident = 'https://' + ident
    return f'{src}:{ident}'


def lookup(glossary, key, category=None, specialty=None):
    """返回 (what, how, fits, caution, confidence, is_general)。键做尾斜杠/www/大小写归一。"""
    e = glossary.get(key)
    if e is None:
        # 归一化重试：去尾斜杠/加尾斜杠、去 www、小写
        cands = set()
        base = key
        if base.startswith('ffd:'):
            u = base[4:]
            cands.add('ffd:' + u.rstrip('/'))
            cands.add('ffd:' + u + '/')
            cands.add('ffd:' + re.sub(r'^https://(www\.)?', 'https://', u))
            cands.add('ffd:' + re.sub(r'^https://(www\.)?', 'https://', u).rstrip('/'))
        cands.add(base.lower())
        for c in cands:
            if c in glossary:
                e = glossary[c]
                break
    if e:
        return (e.get('what', ''), e.get('how', []), e.get('fits', ''),
                e.get('caution'), e.get('confidence', 'high'), False)
    gen = GENERAL.get(category) or GENERAL_SPEC.get(specialty)
    if gen:
        return (gen[0], gen[1], '', None, 'general', True)
    return ('', [], '', None, 'none', True)


# ---------------------------------------------------------------- freequota

def fq_expires_kind(e):
    if not e:
        return 'none'
    el = str(e).lower()
    if 'retired' in el or re.search(r'retired\s+20\d\d', el):
        return 'retired'
    if 'shutdown' in el or 'sunset' in el or 'winding down' in el or 'discontinued' in el:
        return 'shutdown'
    if el.strip() in ('never', 'n/a', 'none') or 'does not expire' in el \
       or 'never expire' in el or 'no expiration' in el or 'do not expire' in el:
        return 'permanent'
    if re.search(r'reset|replenish|monthly|daily|weekly|every month|per month|1st of each month|annual', el):
        return 'recurring'
    if re.search(r'one-time|one time|trial|limited time|days after|signup allocation|welcome credit|valid \d+ days?|\d+ days\b|months? \(|three months', el):
        return 'oneoff'
    return 'other'


def fq_deadline(e):
    if not e:
        return '未知'
    m = re.search(r'(20\d\d-\d\d-\d\d)', str(e))
    if m:
        return m.group(1)
    m = re.search(r'([A-Z][a-z]+ \d{1,2}, 20\d\d)', str(e))
    if m:
        return m.group(1)
    return '未知'


def build_freequota(rows, seen_urls, seen_keys, today, glossary):
    try:
        data = json.load(open(os.path.join(DATA, 'fq_services.json')))
    except Exception:
        rows.append({'src': 'FreeQuota', 'title': '源暂不可用', 'title_en': 'Source temporarily unavailable',
                     'url': 'https://github.com/Alain314159/freequota',
                     'cat': '待确认', 'reason': '抓取或解析失败', 'deadline': '未知', 'status': '待确认',
                     'gloss': None})
        return
    added = skipped_expired = skipped_dup = 0
    for s in data:
        if s.get('has_free_tier') is not True:
            continue
        kind = fq_expires_kind(s.get('expires'))
        if kind in ('retired', 'shutdown'):
            skipped_expired += 1
            continue
        dl = fq_deadline(s.get('expires'))
        if dl != '未知':
            m = re.match(r'(20\d\d)-(\d\d)-(\d\d)', dl)
            if m:
                try:
                    if datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) < today:
                        skipped_expired += 1
                        continue
                except ValueError:
                    pass
        card = s.get('card_required')
        if card is True and kind in ('oneoff', 'other', 'none'):
            cat = '待确认'
        elif kind == 'oneoff':
            cat = '限时试用'
        else:
            cat = '确定免费'

        url = s.get('url') or s.get('source_url') or ''
        key = norm_url(url)
        title = s.get('name') or ''
        if (key and key in seen_urls) or (title.lower() in seen_keys):
            skipped_dup += 1
            continue
        if key:
            seen_urls.add(key)
        seen_keys.add(title.lower())

        tier = (s.get('free_tier') or '').strip()
        reason = zh_reason(tier if tier else (s.get('tagline') or ''))
        if card is True:
            reason += '；需绑卡'
        verified = s.get('verified_at') or ''
        deadline = '未知'
        if kind in ('oneoff', 'other'):
            deadline = dl
        elif kind == 'recurring':
            deadline = '循环额度'

        gkey = f"freequota:{s.get('id','')}"
        g = lookup(glossary, gkey, s.get('category'), s.get('specialty'))
        _resolve_key = gkey if (g and not g[5]) else ''
        ucs_list = zh_use_cases(s.get('use_cases'))
        # 无 use_cases 时用 category 兜底，保证每条至少有 1 个中文用途
        if not ucs_list:
            ucs_list = zh_use_cases([s.get('category')])
        ucs = '、'.join(ucs_list)
        rows.append({'src': 'FreeQuota', 'title': title, 'url': url or 'https://github.com/Alain314159/freequota',
                     'cat': cat, 'reason': reason, 'deadline': deadline, 'status': '当前可领',
                     'card': card is True, 'expires': kind in ('oneoff', 'other'),
                     'verified': verified, 'use_cases': ucs, 'use_list': ucs_list, 'gloss': g,
                     'gloss_key': _resolve_key,
                     'quota': tier[:120], 'category': s.get('category')})
        added += 1
    print(f'FreeQuota: added={added}, expired-excluded={skipped_expired}, dup-skipped={skipped_dup}')


# ---------------------------------------------------------------- byok

def build_byok(rows, seen_urls, seen_keys, today, glossary):
    try:
        s = open(os.path.join(DATA, 'byok.md'), encoding='utf-8', errors='replace').read()
    except Exception:
        rows.append({'src': 'BYOK Models', 'title': '源暂不可用', 'title_en': 'Source temporarily unavailable',
                     'url': 'https://github.com/velo4705/awesome-free-byok-models',
                     'cat': '待确认', 'reason': '抓取或解析失败', 'deadline': '未知', 'status': '待确认', 'gloss': None})
        return
    secs = [(m.start(), m.group(1).strip()) for m in re.finditer(r'^## (.+)$', s, flags=re.M)]

    def section_of(pos):
        cur = ''
        for p, name in secs:
            if p < pos:
                cur = name
            else:
                break
        return cur

    added = skipped_dup = 0
    for m in re.finditer(r'^### ', s, flags=re.M):
        block = s[m.start():]
        nxt = block.find('\n### ', 1)
        if nxt > 0:
            block = block[:nxt]
        hm = re.match(r'### \[([^\]]+)\]\((https?://[^)\s]+)\)', block)
        if not hm:
            continue
        name, url = hm.group(1), hm.group(2)
        sec = section_of(m.start())
        quota_m = re.search(r'🎁 \*\*Free Tier Quota:\*\* ([^\n]+)', block)
        ver_m = re.search(r'✅ \*\*Verified:\*\* ([A-Z][a-z]+ \d{1,2}, 20\d\d)', block)
        body = block[hm.end():]
        desc_m = re.search(r'\n\n([^\n|#>][^\n]{20,300})', body)
        desc = re.sub(r'\s+', ' ', desc_m.group(1)).strip() if desc_m else ''

        key = norm_url(url)
        if key in seen_urls or name.lower() in seen_keys:
            skipped_dup += 1
            continue
        if key:
            seen_urls.add(key)
        seen_keys.add(name.lower())

        cat = '限时试用' if 'Non-Replenishable' in sec else '确定免费'
        deadline = '未知'
        if ver_m:
            try:
                dt = datetime.datetime.strptime(ver_m.group(1), '%B %d, %Y').date()
                if dt < today:
                    continue
            except ValueError:
                pass
        dm = re.search(r'((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, 20\d\d|\d{4}-\d\d-\d\d)', block)
        if dm and cat == '限时试用':
            deadline = dm.group(1)

        quota = re.sub(r'\s+', ' ', quota_m.group(1)).strip() if quota_m else ''
        reason = zh_reason(quota if quota else desc) if (quota or desc) else '有免费 API 额度（社区清单已复核）'
        if ver_m:
            reason += f'；复核于 {ver_m.group(1)}'

        _bk = f'byok:{name}'
        g = lookup(glossary, _bk, 'llm-api', 'generalist')
        _resolve_key = _bk if (g and not g[5]) else ''
        rows.append({'src': 'BYOK Models', 'title': name, 'url': url, 'cat': cat,
                     'reason': reason, 'deadline': deadline, 'status': '当前可领',
                     'card': False, 'expires': cat == '限时试用',
                     'verified': ver_m.group(1) if ver_m else '', 'use_cases': '对话、写代码',
                     'use_list': ['对话', '写代码'], 'gloss': g, 'gloss_key': _resolve_key,
                     'quota': quota[:120], 'category': 'llm-api'})
        added += 1
    if not added:
        # 上游晚一天复核时条目全被日期过滤掉，源组会缺失并触发 en 页四组断言
        rows.append({'src': 'BYOK Models', 'title': '源暂不可用', 'title_en': 'Source temporarily unavailable',
                     'url': 'https://github.com/velo4705/awesome-free-byok-models',
                     'cat': '待确认', 'reason': '今日无有效条目或源暂不可用', 'deadline': '未知', 'status': '待确认',
                     'gloss': None})
    print(f'BYOK: added={added}, dup-skipped={skipped_dup}')


# ---------------------------------------------------------------- 英文落地页 & 亮点选取

DISCLAIMER_ZH = '信息以各官方页面为准，领取前请自行核实。'
DISCLAIMER_EN = 'Info is subject to each official page. Verify before claiming.'

# 源级一句话说明：条目标题/额度本就是英文，仅在条目自带说明缺失时兜底
SRC_BLURB_ZH = {
    'OpenRouter': 'OpenRouter 免费档模型',
    'Free for Dev': 'free-for.dev 收录的免费额度',
    'FreeQuota': 'FreeQuota 追踪的免费额度',
    'BYOK Models': 'BYOK 免费模型渠道',
}
SRC_BLURB_EN = {
    'OpenRouter': 'free-tier LLM on OpenRouter ($0 prompt/completion pricing)',
    'Free for Dev': 'free tier listed on free-for.dev',
    'FreeQuota': 'free tier tracked by FreeQuota',
    'BYOK Models': 'free BYOK model channel',
}


def hl_score(r):
    """亮点评分：有英文额度说明、真实截止时间、近期复核的加分；不确定/源不可用的排除。"""
    s = 0
    if r.get('quota'):
        s += 2
    if r.get('deadline') not in ('', '未知', '循环额度'):
        s += 1
    if r.get('verified'):
        s += 1
    if r.get('cat') == '待确认' or str(r.get('title', '')).startswith('源暂不可用'):
        s -= 10
    return s


def pick_highlights(by_src, src_order, per_src):
    """每源按亮点评分取至多 per_src 条（stable sort，同数据输出确定）。"""
    pool = []
    for src in src_order:
        items = sorted(by_src.get(src, []), key=hl_score, reverse=True)
        pool.extend(items[:per_src])
    return pool


def en_note(r):
    """亮点的简短英文说明：优先条目自带的英文额度文本，缺失时用源级说明兜底。"""
    q = re.sub(r'^[-–—*\s]+', '', (r.get('quota') or '').strip())  # 去掉源数据 desc 自带的列表符号
    if not q:
        return SRC_BLURB_EN.get(r.get('src'), 'free tier')
    return q if len(q) <= 100 else q[:99].rstrip() + '…'


def en_title(r):
    """英文页显示的条目标题：兜底行自带 title_en（中文标题会触发 en 页 CJK 断言），
    正常条目源数据本就是英文，直接用 title。"""
    return r.get('title_en') or r['title']


CAT_EN = {'确定免费': 'free', '限时试用': 'trial', '待确认': 'pending'}


def en_full_list_html(by_src, src_order):
    """英文页完整列表：与中文页同一交互模式（data-* 属性 + applyFilters），
    但只用源数据自带的英文字段：名称、官方链接、来源标签、英文一行备注（en_note）。
    不自加中文备注，也不放中文用途标签。"""
    total = sum(len(v) for v in by_src.values())
    groups = []
    for src in src_order:
        items = by_src[src]
        rows_html = []
        for r in items:
            note = en_note(r)
            title = en_title(r)
            card = '1' if r.get('card') else '0'
            exp = '1' if r.get('expires') else '0'
            search = esc(f"{title} {note} {src}".lower())
            rows_html.append(
                f'<div class="item" data-search="{search}" data-cat="{CAT_EN.get(r["cat"], "pending")}"'
                f' data-card="{card}" data-exp="{exp}">'
                f'<a href="{esc(r["url"])}" rel="noopener">{esc(title)}</a> '
                f'<span class="src">{esc(src)}</span> <span class="note">{esc(note)}</span></div>')
        rows_joined = '\n'.join(rows_html)
        groups.append(
            f'<details class="group" open id="group-{esc(src)}" data-group="{esc(src)}">'
            f'<summary>{esc(src)} <span class="g-count">{len(items)} entries</span></summary>'
            f'<div class="g-items">{rows_joined}</div></details>')
    groups_joined = chr(10).join(groups)
    return f'''  <section id="full-list">
    <h2>Full list — all {total} entries</h2>
    <p>Every entry from today's four sources: English name, official link, source tag,
    and a one-line note taken from the source data. Search or filter to narrow the list.</p>
    <div class="toolbar">
      <input id="q" type="search" placeholder="Search name, note, or source…" oninput="applyFilters()">
      <select id="fCat" onchange="applyFilters()">
        <option value="">Status: all</option>
        <option value="free">Free</option>
        <option value="trial">Time-limited trial</option>
        <option value="pending">Pending verification</option>
      </select>
      <select id="fCard" onchange="applyFilters()">
        <option value="">Card: all</option>
        <option value="0">No credit card</option>
        <option value="1">Card required</option>
      </select>
      <select id="fExp" onchange="applyFilters()">
        <option value="">Expiry: all</option>
        <option value="0">No expiry / recurring</option>
        <option value="1">Has expiry</option>
      </select>
      <button type="button" onclick="toggleAll(true)">Expand all</button>
      <button type="button" onclick="toggleAll(false)">Collapse all</button>
    </div>
    <div id="groups">
{groups_joined}
    </div>
    <div id="empty" class="empty-note" style="display:none">No matching entries.</div>
  </section>'''


def build_en_doc(pool, by_src, src_order, n_free, date_iso):
    """英文页：英文介绍 + 当日亮点 + 完整列表（只用源数据英文字段，复用中文页的
    搜索/筛选交互模式）。不机翻中文备注。自包含、无外部依赖、仅浅色主题。"""
    total = sum(len(v) for v in by_src.values())
    counts = ' · '.join(f'{esc(s)}: {len(by_src[s])}' for s in src_order)
    list_html = en_full_list_html(by_src, src_order)
    items = []
    for r in pool:
        items.append(f'      <li><a href="{esc(r["url"])}" rel="noopener">{esc(en_title(r))}</a>'
                     f'<span class="src">{esc(r["src"])}</span><br>'
                     f'<span class="note">{esc(en_note(r))}</span></li>')
    items_html = '\n'.join(items) if items else '      <li>No highlights today.</li>'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Freebie Radar — Daily Free Developer Perks</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #f6f7f9; color: #1f2329; line-height: 1.6;
         font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue",
                      Arial, "PingFang SC", "Hiragino Sans GB", sans-serif; }}
  .wrap {{ max-width: 760px; margin: 0 auto; padding: 32px 20px 48px; }}
  header {{ background: #2b2f36; color: #f5f6f7; border-radius: 12px; padding: 24px 28px;
            margin-bottom: 16px; display: flex; justify-content: space-between;
            align-items: flex-start; gap: 12px; }}
  header h1 {{ margin: 0 0 4px; font-size: 1.4rem; font-weight: 600; }}
  header .meta {{ font-size: 0.8125rem; color: #c3c9d1; }}
  .lang-link {{ flex: none; padding: 6px 14px; border-radius: 8px; font-size: 0.8125rem;
                font-weight: 500; white-space: nowrap; text-decoration: none; color: #f5f6f7;
                border: 1px solid #f5f6f7; }}
  .lang-link:hover {{ opacity: .88; }}
  section {{ background: #fff; border: 1px solid #e5e8eb; border-radius: 12px;
             padding: 20px 24px; margin-bottom: 16px; }}
  section h2 {{ margin: 0 0 10px; font-size: 1.05rem; font-weight: 600; }}
  section p {{ margin: 0 0 10px; font-size: 0.9rem; }}
  section p:last-child {{ margin-bottom: 0; }}
  ul {{ margin: 0 0 10px; padding-left: 20px; }}
  li {{ margin-bottom: 10px; font-size: 0.9rem; }}
  li:last-child {{ margin-bottom: 0; }}
  .src {{ display: inline-block; margin-left: 6px; padding: 0 8px; border-radius: 999px;
          background: #eef1f4; color: #57606a; font-size: 0.72rem; }}
  .note {{ color: #57606a; font-size: 0.82rem; }}
  a {{ color: #0b62d0; }}
  /* 完整列表：与中文页同一交互模式（toolbar + data-* + applyFilters），仅英文文案 */
  .toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 12px 0 16px; }}
  .toolbar input[type=search] {{ flex: 1; min-width: 200px; padding: 8px 12px;
    border: 1px solid #d8dce2; border-radius: 8px; font-size: 0.875rem;
    background: #fff; color: #1f2329; }}
  .toolbar select, .toolbar button {{ padding: 8px 10px; border: 1px solid #d8dce2;
    background: #fff; color: #1f2329; border-radius: 8px; cursor: pointer;
    font-size: 0.8125rem; }}
  .group {{ border: 1px solid #e5e8eb; border-radius: 10px; margin-bottom: 12px;
    background: #fff; overflow: hidden; }}
  .group summary {{ display: flex; align-items: center; gap: 10px; padding: 12px 16px;
    cursor: pointer; list-style: none; user-select: none; font-weight: 600; font-size: 0.95rem; }}
  .group summary::-webkit-details-marker {{ display: none; }}
  .g-count {{ color: #6b7280; font-size: 0.75rem; font-weight: 400; }}
  .g-items {{ border-top: 1px solid #e8eaee; }}
  .item {{ padding: 8px 16px; border-bottom: 1px solid #e8eaee; font-size: 0.875rem;
    overflow-wrap: anywhere; }}
  .item:last-child {{ border-bottom: none; }}
  .hidden {{ display: none !important; }}
  .empty-note {{ font-size: 0.875rem; color: #57606a; }}
  .disclaimer {{ font-size: 0.78rem; color: #6b7280; margin: 0 0 8px; }}
  footer {{ font-size: 0.78rem; color: #6b7280; text-align: center; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Freebie Radar</h1>
      <div class="meta">{esc(date_iso)} · {total} entries today · {counts}</div>
    </div>
    <a class="lang-link" href="index.html" hreflang="zh-CN" lang="zh-CN">中文日报</a>
  </header>
  <section>
    <h2>What is this?</h2>
    <p>Freebie Radar is a daily, auto-generated digest of free developer perks: zero-cost LLM API
    models, cloud credits, hosting, databases, and AI tools. Every morning a GitHub Actions job
    refreshes four public sources — OpenRouter, Free for Dev, FreeQuota, and BYOK Models — and
    republishes the page.</p>
    <p>Today's issue lists <b>{total}</b> entries ({n_free} confirmed free; the rest are
    time-limited trials or pending verification). This page now includes the full list —
    every entry with its English name, official link, source tag, and a one-line note
    taken from the source data, with search and filters. The Chinese digest adds
    per-entry what-it-is / how-to-claim / why-it-matters notes.
    <a href="index.html">Open the Chinese digest</a>.</p>
  </section>
  <section>
    <h2>Today's highlights</h2>
    <ul>
{items_html}
    </ul>
    <p class="note">Names are quoted from the source data (English); the one-line notes are ours.
    Per-entry Chinese descriptions live on the main page.</p>
  </section>
{list_html}
  <p class="disclaimer">{DISCLAIMER_ZH} · {DISCLAIMER_EN}</p>
  <footer>Generated by <a href="https://github.com/evenchan86/freebie-radar">freebie-radar</a> ·
  refreshed daily · <a href="index.html">中文完整日报</a></footer>
</div>
<script>
/* 与中文页 applyFilters 同一模式：data-* 属性 + hidden 类，仅筛选维度换成英文字段 */
function applyFilters() {{
  var q = document.getElementById('q').value.trim().toLowerCase();
  var cat = document.getElementById('fCat').value;
  var card = document.getElementById('fCard').value;
  var exp = document.getElementById('fExp').value;
  var anyVisible = false;
  document.querySelectorAll('.group').forEach(function(g) {{
    var visible = 0;
    g.querySelectorAll('.item').forEach(function(it) {{
      var hit = (!q || it.getAttribute('data-search').indexOf(q) !== -1)
        && (!cat || it.getAttribute('data-cat') === cat)
        && (!card || it.getAttribute('data-card') === card)
        && (!exp || it.getAttribute('data-exp') === exp);
      it.classList.toggle('hidden', !hit);
      if (hit) visible++;
    }});
    g.classList.toggle('hidden', visible === 0);
    if (visible > 0) {{ anyVisible = true; if (q || cat || card || exp) g.open = true; }}
  }});
  document.getElementById('empty').style.display = anyVisible ? 'none' : 'block';
}}
function toggleAll(open) {{
  document.querySelectorAll('.group').forEach(function(g) {{
    if (!g.classList.contains('hidden')) g.open = open;
  }});
}}
</script>
</body>
</html>'''


# ---------------------------------------------------------------- main

def collect_rows(now):
    """构建条目列表与统计。build() 与 make_tweet_draft.py 共用，保证草稿总数与页面严格一致。"""
    today = now.date()
    glossary = load_glossary()

    rows = []
    seen_urls = set()
    seen_keys = set()

    # ---- OpenRouter ----
    try:
        d = json.load(open(os.path.join(DATA, 'openrouter_models.json')))
        models = [m for m in d.get('data', [])
                  if str(m.get('pricing', {}).get('prompt')) == '0'
                  and str(m.get('pricing', {}).get('completion')) == '0']
        if not models:
            rows.append({'src': 'OpenRouter', 'title': '源暂不可用（无免费模型数据）',
                         'title_en': 'Source temporarily unavailable (no free model data)',
                         'url': 'https://openrouter.ai/models',
                         'cat': '待确认', 'reason': '抓取成功但未解析出免费模型', 'deadline': '未知', 'status': '待确认', 'gloss': None})
        else:
            for m in models:
                mid = m['id']
                name = m.get('name') or mid
                ctx = m.get('context_length') or 0
                ctx_s = f'{ctx//1000}K' if ctx >= 1000 else str(ctx)
                _ok = f'openrouter:{mid}'
                g = lookup(glossary, _ok, 'llm-api', 'generalist')
                _resolve_key = _ok if (g and not g[5]) else ''
                rows.append({'src': 'OpenRouter', 'title': f'{name}（{mid}）', 'url': 'https://openrouter.ai/models',
                             'cat': '确定免费', 'reason': f'API 定价 prompt/completion 均为 0，上下文 {ctx_s}',
                             'deadline': '未知', 'status': '当前可领', 'card': False, 'expires': False,
                             'verified': '', 'use_cases': '对话、写代码', 'use_list': ['对话', '写代码'],
                             'gloss': g, 'gloss_key': _resolve_key, 'quota': '', 'category': 'llm-api'})
    except Exception:
        rows.append({'src': 'OpenRouter', 'title': '源暂不可用', 'title_en': 'Source temporarily unavailable',
                     'url': 'https://openrouter.ai/models',
                     'cat': '待确认', 'reason': '抓取或解析失败', 'deadline': '未知', 'status': '待确认', 'gloss': None})

    # ---- free-for.dev ----
    try:
        flat = json.load(open(os.path.join(DATA, 'ffd_flat.json')))
        if not flat:
            rows.append({'src': 'Free for Dev', 'title': '源暂不可用（无条目）',
                         'title_en': 'Source temporarily unavailable (no entries)',
                         'url': 'https://free-for.dev/',
                         'cat': '待确认', 'reason': '解析后无条目', 'deadline': '未知', 'status': '待确认', 'gloss': None})
        else:
            def score(e):
                t = e['title'].lower()
                s = 0
                if e.get('vendor'): s += 2
                if re.search(r'\d', e['desc']): s += 3
                if len(e['desc']) > 30: s += 1
                if any(k in t for k in ('google', 'aws', 'amazon', 'azure', 'cloudflare',
                                         'github', 'gitlab', 'vercel', 'netlify', 'heroku',
                                         'digitalocean', 'openai', 'anthropic', 'hugging')):
                    s += 4
                if any(k in t for k in ('tutorial', 'course', 'book', 'learn', 'blog',
                                         'podcast', 'newsletter', 'youtube', 'free seminar')):
                    s -= 5
                return s

            def classify(e):
                desc = e['desc']
                if re.search(r'\(\s*\d+\s*(m|mo|month|yr|y|year)s?\s*\)', desc, flags=re.I) or \
                   re.search(r'\bfor\s+\d+\s+(months?|years?|days?)\b', desc, flags=re.I) or \
                   re.search(r'\bfirst\s+\d+\s+(months?|years?)\b', desc, flags=re.I) or \
                   re.search(r'\b(trial|试用)\b', desc, flags=re.I):
                    return '限时试用', '未知'
                if re.search(r'per\s+(day|month|week|hour)|/\s*(day|month|week)|\bevery\s+(day|month)\b', desc, flags=re.I):
                    return '确定免费', '未知'
                return '确定免费', '未知'

            by_sec = {}
            for e in flat:
                by_sec.setdefault(e['section'], []).append(e)
            picked = []
            for sec, es in by_sec.items():
                es_sorted = sorted(es, key=score, reverse=True)
                take = 2 if sec in ('Major Cloud Providers', 'APIs, Data, and ML',
                                     'Tools for Teams and Collaboration') else 1
                for e in es_sorted[:take]:
                    if score(e) < 3:
                        continue
                    picked.append(e)
            picked.sort(key=score, reverse=True)
            picked = picked[:40]
            for e in picked:
                cat, deadline = classify(e)
                vendor = e.get('vendor')
                title = f"{vendor} — {e['title']}" if vendor else e['title']
                key = norm_url(e['url'])
                if (key and key in seen_urls) or title.lower() in seen_keys:
                    continue
                if key:
                    seen_urls.add(key)
                seen_keys.add(title.lower())
                _fk = f"ffd:{e['url']}"
                g = lookup(glossary, _fk, None, None)
                _resolve_key = _fk if (g and not g[5]) else ''
                # FFD 条目的中文用途：从词条 fits 取；无词条按 section 粗分
                ffd_use = []
                if g and not g[5] and g[2]:
                    ffd_use = zh_use_cases([x.strip() for x in re.split(r'[、,，/]', g[2]) if x.strip()])
                if not ffd_use:
                    sec = (e.get('section') or '').lower()
                    if 'cloud' in sec or 'iaas' in sec or 'paas' in sec or 'hosting' in sec:
                        ffd_use = ['托管']
                    elif 'api' in sec or 'data' in sec or 'ml' in sec:
                        ffd_use = ['数据']
                    elif 'code' in sec or 'ci' in sec or 'testing' in sec or 'quality' in sec:
                        ffd_use = ['写代码']
                    else:
                        ffd_use = ['效率']
                rows.append({'src': 'Free for Dev', 'title': title, 'url': e['url'], 'cat': cat,
                             'reason': zh_reason(e['desc']), 'deadline': deadline, 'status': '当前可领',
                             'card': False, 'expires': cat == '限时试用', 'verified': '',
                             'use_cases': '、'.join(ffd_use), 'use_list': ffd_use, 'gloss': g,
                             'gloss_key': _resolve_key,
                             'quota': e['desc'][:120], 'category': None})
    except Exception:
        rows.append({'src': 'Free for Dev', 'title': '源暂不可用', 'title_en': 'Source temporarily unavailable',
                     'url': 'https://free-for.dev/',
                     'cat': '待确认', 'reason': '抓取或解析失败', 'deadline': '未知', 'status': '待确认', 'gloss': None})

    build_freequota(rows, seen_urls, seen_keys, today, glossary)
    build_byok(rows, seen_urls, seen_keys, today, glossary)

    # ---- 统计 ----
    n_free = sum(1 for r in rows if r['cat'] == '确定免费')
    n_trial = sum(1 for r in rows if r['cat'] == '限时试用')
    n_pending = sum(1 for r in rows if r['cat'] == '待确认')
    n_covered = sum(1 for r in rows if r.get('gloss') and r['gloss'][4] not in ('general', 'none'))
    src_order = []
    by_src = {}
    for r in rows:
        if r['src'] not in by_src:
            by_src[r['src']] = []
            src_order.append(r['src'])
        by_src[r['src']].append(r)

    # 自校验：词条键命中统计（验收要求：差额>0 必须列出未命中清单）
    used_keys = set()
    for r in rows:
        g = r.get('gloss')
        if g and not g[5]:
            used_keys.add(r.get('gloss_key', ''))
    miss = sorted(k for k in glossary if k not in used_keys)
    if miss:
        print(f'WARNING: {len(miss)} glossary keys not matched on page: {miss}')
    # data-use 自检（验收要求：断言卡片每个标签都必须是下拉里的值，否则过滤会丢条目）
    empty_use = sum(1 for r in rows if not r.get('use_list'))
    opt_set = set(USE_OPTIONS)
    stray = sorted({t for r in rows for t in r.get('use_list', []) if t not in opt_set})
    if empty_use or stray:
        print(f'WARNING: data-use empty={empty_use}, tags-not-in-dropdown={stray}')
    else:
        print(f'data-use OK: 0 empty, 0 stray (all {len(opt_set)} dropdown options cover every tag)')

    return rows, by_src, src_order, n_free, n_trial, n_pending, n_covered


def build():
    now = datetime.datetime.now()
    date_str = now.strftime('%Y年%m月%d日')
    fetch_time = now.strftime('%Y-%m-%d %H:%M')
    rows, by_src, src_order, n_free, n_trial, n_pending, n_covered = collect_rows(now)

    # ---- HTML ----
    def flags_html(r):
        f = []
        if r.get('card'):
            f.append('<span class="flag flag-card">需信用卡</span>')
        if r.get('expires'):
            f.append('<span class="flag flag-exp">会过期</span>')
        return ''.join(f)

    def item_html(r):
        what, how, fits, caution, conf, is_gen = r.get('gloss') or ('', [], '', None, 'none', True)
        title = r['title']
        # 一行摘要：名称 · 是什么一句话（中文）· 额度徽章 · 用途 · 标记
        # 摘要一律中文：有词条用 what；无词条用通用说明；绝不放源英文原文
        summary_what = what
        if not summary_what:
            summary_what = '见详情（说明待核实）'
        use_list = r.get('use_list') or []
        use_tags = ''.join(f'<span class="tag">{esc(t)}</span>' for t in use_list)
        quota_badge = f'<span class="badge badge-quota">{esc(r["quota"][:40])}</span>' if r.get('quota') else ''
        cat_badge = {'确定免费': 'badge-free', '限时试用': 'badge-trial', '待确认': 'badge-pending'}[r['cat']]
        search = esc(f"{title} {what} {r['reason']} {r['src']} {fits}".lower())
        data_card = '1' if r.get('card') else '0'
        data_exp = '1' if r.get('expires') else '0'
        data_use = esc('、'.join(use_list))

        # 展开详情
        detail = []
        if what:
            detail.append(f'<div class="d-row"><span class="d-k">是什么</span><span class="d-v">{esc(what)}</span></div>')
        if how:
            steps = ''.join(f'<li>{esc(h)}</li>' for h in how)
            detail.append(f'<div class="d-row"><span class="d-k">怎么用</span><ol class="d-v">{steps}</ol></div>')
        if fits:
            detail.append(f'<div class="d-row"><span class="d-k">适合</span><span class="d-v">{esc(fits)}</span></div>')
        if caution:
            detail.append(f'<div class="d-row"><span class="d-k">注意</span><span class="d-v">{esc(caution)}</span></div>')
        detail.append(f'<div class="d-row"><span class="d-k">领取入口</span><span class="d-v"><a href="{esc(r["url"])}" target="_blank" rel="noopener">{esc(r["url"])}</a></span></div>')
        if r.get('deadline') and r['deadline'] != '未知':
            detail.append(f'<div class="d-row"><span class="d-k">截止时间</span><span class="d-v">{esc(r["deadline"])}</span></div>')
        else:
            detail.append('<div class="d-row"><span class="d-k">截止时间</span><span class="d-v">未标注截止时间</span></div>')
        if r.get('verified'):
            detail.append(f'<div class="d-row"><span class="d-k">数据核对时间</span><span class="d-v">{esc(r["verified"])}</span></div>')
        if is_gen and conf in ('general', 'none'):
            detail.append('<div class="d-row"><span class="d-k">说明</span><span class="d-v d-gen">通用说明（未单独核实）</span></div>')
        elif conf == 'low':
            detail.append('<div class="d-row"><span class="d-k">说明</span><span class="d-v d-low">说明待核实</span></div>')

        # 截止时间为「未知」时整段不渲染（噪音），只在展开详情里写「未标注截止时间」
        deadline_html = (f'<span class="item-dl">{esc(r["deadline"])}</span>'
                         if r.get('deadline') and r['deadline'] != '未知' else '')

        # 名称与 id 分主次：标题里形如 「名称（id）」 的，把括号内 id 拆出来用次级色等宽小一号
        name_html = esc(title)
        id_m = re.match(r'^(.*?)（([^（）]+)）$', title)
        if id_m:
            name_html = f'{esc(id_m.group(1))}<span class="item-id">{esc(id_m.group(2))}</span>'

        return (
            f'<div class="item" data-search="{search}" data-card="{data_card}" data-exp="{data_exp}" data-use="{data_use}">'
            f'<div class="item-head" onclick="this.parentElement.classList.toggle(\'open\')">'
            f'<span class="item-main">'
            f'<span class="item-name">{name_html}</span>'
            f'<span class="item-what">{esc(summary_what)}</span>'
            f'</span>'
            f'<span class="item-meta">'
            f'<span class="badge {cat_badge}">{esc(r["cat"])}</span>'
            f'{quota_badge}{use_tags}{flags_html(r)}'
            f'{deadline_html}'
            f'<span class="chev">▾</span>'
            f'</span>'
            f'</div>'
            f'<div class="item-detail">{"".join(detail)}</div>'
            f'</div>')

    groups_html = []
    for src in src_order:
        items = by_src[src]
        n = len(items)
        intro = GROUP_INTRO.get(src, '')
        rows_html = '\n'.join(item_html(r) for r in items)
        open_attr = ' open' if src == 'OpenRouter' else ''
        groups_html.append(
            f'<details class="group"{open_attr} id="group-{esc(src)}" data-group="{esc(src)}">'
            f'<summary><span class="g-name">{esc(src)}</span>'
            f'<span class="g-count">{n} 条</span></summary>'
            f'{f"<div class=g-intro>{esc(intro)}</div>" if intro else ""}'
            f'<div class="g-items">{rows_html}</div>'
            f'</details>')
    groups_joined = '\n'.join(groups_html)

    # 侧边栏条目：数字取自各组实际条数，不手写死
    rail_items = '\n'.join(
        f'  <a class="rail-item" href="#group-{esc(src)}" data-target="group-{esc(src)}">'
        f'{esc(src)} <span class="rail-count">{len(by_src[src])}</span></a>'
        for src in src_order)

    # 下拉选项与 USE_OPTIONS 同源
    use_options_html = '\n'.join(
        f'      <option value="{esc(o)}">{esc(o)}</option>' for o in USE_OPTIONS)

    coverage_pct = round(n_covered / len(rows) * 100) if rows else 0

    html_doc = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>福利雷达日报 {esc(date_str)}</title>
<style>
  /* ===== 设计 token：浅色为默认，深色只覆盖变量值（不按选择器打补丁） ===== */
  :root {{
    color-scheme: light dark;
    /* 表面 */
    --bg: #f4f5f7;            /* 页面背景（暖中性灰，非纯白） */
    --surface: #ffffff;       /* 卡片/控件背景 */
    --surface-2: #eef0f3;     /* 次级表面（hover、标签底） */
    --border: #d8dce2;        /* 边框 */
    --border-soft: #e8eaee;   /* 分隔线 */
    /* 文字 */
    --text: #1c2024;          /* 正文（对 --bg ≈ 13.6:1） */
    --text-2: #4a5159;        /* 次级文字（对 --surface ≈ 7.5:1） */
    --text-3: #646c75;        /* 三级文字/标签（对 --surface ≈ 5.4:1） */
    /* 链接与页头（中性，不再用高饱和蓝页头） */
    --link: #1a5fb4;          /* 链接（对 --surface ≈ 6.3:1） */
    --header-bg: #2b3138;     /* 页头：深中性灰，压得住 568 条密度 */
    --header-text: #f2f4f6;
    --header-meta: #c3c9d0;
    /* 语义色：只给四类状态（确定免费/限时试用/待确认/需信用卡） */
    --ok-bg: #e2f1e6;  --ok-fg: #1a6b32;    /* 确定免费（对各自底 ≈ 5.0:1） */
    --warn-bg: #fdeeda; --warn-fg: #8a4b08; /* 限时试用/会过期（≈ 5.6:1） */
    --muted-bg: #e7eaee; --muted-fg: #4a5159; /* 待确认（≈ 7.0:1） */
    --danger-bg: #fbe3e0; --danger-fg: #a02b1f; /* 需信用卡（≈ 5.5:1） */
    --note-bg: #fdf3d7; --note-border: #e3c766; --note-fg: #6b530a; /* 只读说明条 */
    /* 等宽（模型 id / URL / 额度数字） */
    --mono: ui-monospace, "SF Mono", "Cascadia Mono", "PingFang SC", monospace;
    /* 间距节奏（layout：紧 8 / 中 12 / 松 20） */
    --sp-1: 4px; --sp-2: 8px; --sp-3: 12px; --sp-4: 16px; --sp-5: 20px; --sp-6: 32px;
    --radius: 10px;
    --shadow: 0 1px 2px rgba(20,24,28,.06), 0 1px 6px rgba(20,24,28,.05);
  }}
  /* 深色 token：默认跟随系统；用户用按钮显式选择后由 html[data-theme] 覆盖。
     两个分支都只改 :root 变量值，不按选择器给元素打补丁（v10 结构性要求）。 */
  :root[data-theme="dark"] {{
    --bg: #101317;
    --surface: #181c21;
    --surface-2: #22272e;
    --border: #333a42;
    --border-soft: #262c33;
    --text: #e8ebee;
    --text-2: #b6bdc6;
    --text-3: #939ba5;
    --link: #6fabf0;
    --header-bg: #1d232a;
    --header-text: #eef1f4;
    --header-meta: #aab2bc;
    --ok-bg: #16321f;  --ok-fg: #7fd39a;
    --warn-bg: #3a2a10; --warn-fg: #eab676;
    --muted-bg: #262c33; --muted-fg: #b6bdc6;
    --danger-bg: #3d1a16; --danger-fg: #f0a49b;
    --note-bg: #33290e; --note-border: #6b5a1e; --note-fg: #e8c56a;
    --shadow: 0 1px 2px rgba(0,0,0,.4), 0 1px 6px rgba(0,0,0,.3);
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --bg: #101317;
      --surface: #181c21;
      --surface-2: #22272e;
      --border: #333a42;
      --border-soft: #262c33;
      --text: #e8ebee;
      --text-2: #b6bdc6;
      --text-3: #939ba5;
      --link: #6fabf0;
      --header-bg: #1d232a;
      --header-text: #eef1f4;
      --header-meta: #aab2bc;
      --ok-bg: #16321f;  --ok-fg: #7fd39a;
      --warn-bg: #3a2a10; --warn-fg: #eab676;
      --muted-bg: #262c33; --muted-fg: #b6bdc6;
      --danger-bg: #3d1a16; --danger-fg: #f0a49b;
      --note-bg: #33290e; --note-border: #6b5a1e; --note-fg: #e8c56a;
      --shadow: 0 1px 2px rgba(0,0,0,.4), 0 1px 6px rgba(0,0,0,.3);
    }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    margin: 0; background: var(--bg); color: var(--text);
    font-size: 0.875rem; line-height: 1.55;
    font-variant-numeric: tabular-nums;
  }}
  .wrap {{ max-width: 1080px; margin: 0 auto; padding: var(--sp-4) var(--sp-3) 48px; }}

  /* v13：桌面双列（主列 1080px 不变 + 右侧板块栏）；窄屏侧栏降级为横向 chip 条 */
  .page {{ display: block; }}
  .rail {{ display: flex; gap: 8px; overflow-x: auto; padding: 8px var(--sp-3);
           position: sticky; top: 0; z-index: 20;
           background: var(--surface); border-bottom: 1px solid var(--border-soft); }}
  .rail-item {{ flex: none; padding: 6px 12px; border-radius: 8px; font-size: 0.8125rem;
                color: var(--text-2); text-decoration: none; white-space: nowrap;
                border: 1px solid var(--border-soft); background: var(--surface); }}
  .rail-item:hover {{ color: var(--text); border-color: var(--border); }}
  .rail-item[aria-current="true"] {{ color: var(--link); border-color: var(--link);
                                     background: var(--surface-2); font-weight: 600; }}
  .rail-count {{ color: var(--text-3); font-size: 0.6875rem; }}
  .rail-item[aria-current="true"] .rail-count {{ color: var(--link); }}
  @media (min-width: 1200px) {{
    .page {{ display: grid; grid-template-columns: minmax(0, 1080px) 176px;
             gap: 24px; justify-content: center; }}
    .wrap {{ margin: 0; }}
    .rail {{ position: sticky; top: 16px; align-self: start; flex-direction: column;
             overflow: visible; border-bottom: none; border: 1px solid var(--border-soft);
             border-radius: var(--radius); background: var(--surface);
             box-shadow: var(--shadow); padding: 8px; }}
    .rail-item {{ border: none; padding: 8px 10px; }}
    .rail-item[aria-current="true"] {{ background: var(--surface-2); }}
  }}

  /* 返回顶部：bottom 72px 避开 magpie 版本浮标（右下角 ~36px 高、10px 底距） */
  .back-top {{ position: fixed; right: 24px; bottom: 72px; z-index: 30;
               min-width: 44px; min-height: 44px; padding: 10px 14px;
               border-radius: 10px; border: 1px solid var(--border);
               background: var(--surface); color: var(--text); font-size: 0.8125rem;
               cursor: pointer; box-shadow: var(--shadow);
               opacity: 0; visibility: hidden; transform: translateY(6px);
               transition: opacity .2s, visibility .2s, transform .2s; }}
  .back-top.visible {{ opacity: 1; visibility: visible; transform: translateY(0); }}
  .back-top:hover {{ border-color: var(--link); color: var(--link); }}
  .back-top:focus-visible {{ outline: 2px solid var(--link); outline-offset: 2px; }}

  /* 页头：中性深灰，三级标题里最大的一级 */
  header {{ background: var(--header-bg); color: var(--header-text);
            border-radius: var(--radius); padding: var(--sp-4) var(--sp-5); margin-bottom: var(--sp-3); }}
  .head-row {{ display: flex; align-items: flex-start; justify-content: space-between; gap: var(--sp-3); }}
  header h1 {{ margin: 0 0 var(--sp-1); font-size: 1.25rem; font-weight: 600; letter-spacing: .01em; }}
  header .meta {{ font-size: 0.75rem; color: var(--header-meta); }}
  /* 亮/暗切换按钮：放在深色页头上，用页头自己的反色保证两种模式都可读 */
  .theme-btn {{ flex: none; padding: 6px 14px; border-radius: 8px; cursor: pointer;
                font-size: 0.8125rem; font-weight: 500; white-space: nowrap;
                background: var(--header-text); color: var(--header-bg);
                border: 1px solid var(--header-text); }}
  .theme-btn:hover {{ opacity: .88; }}
  .theme-btn:focus-visible {{ outline: 2px solid var(--link); outline-offset: 2px; }}
  /* 语言切换链接：与 theme-btn 同排同样式，仿页头反色 */
  .head-actions {{ display: flex; align-items: center; gap: var(--sp-2); flex: none; }}
  .lang-link {{ flex: none; padding: 6px 14px; border-radius: 8px; cursor: pointer;
                font-size: 0.8125rem; font-weight: 500; white-space: nowrap; text-decoration: none;
                background: transparent; color: var(--header-text);
                border: 1px solid var(--header-text); }}
  .lang-link:hover {{ opacity: .88; }}
  .lang-link:focus-visible {{ outline: 2px solid var(--link); outline-offset: 2px; }}

  .notice {{ background: var(--note-bg); border: 1px solid var(--note-border); color: var(--note-fg);
             border-radius: 8px; padding: var(--sp-2) var(--sp-3); font-size: 0.75rem; margin-bottom: var(--sp-3); }}
  /* 双语免责声明：次级颜色小字号，不喧宾夺主（对 --note-bg 对比度约 4.8:1 / 5.1:1，过 WCAG AA） */
  .notice-sub {{ display: block; margin-top: 2px; color: var(--text-3); font-size: 0.6875rem; }}

  .stats {{ display: flex; gap: var(--sp-2); margin-bottom: var(--sp-3); flex-wrap: wrap; }}
  .stat {{ background: var(--surface); border: 1px solid var(--border-soft); border-radius: 8px;
           padding: var(--sp-2) var(--sp-3); font-size: 0.75rem; color: var(--text-3);
           flex: 1; min-width: 96px; text-align: center; box-shadow: var(--shadow); }}
  .stat b {{ font-size: 1.25rem; display: block; color: var(--text); font-weight: 600; }}

  .toolbar {{ display: flex; gap: var(--sp-2); margin-bottom: var(--sp-4); flex-wrap: wrap; align-items: center; }}
  .toolbar input[type=search] {{ flex: 1; min-width: 180px; padding: var(--sp-2) var(--sp-3);
        border: 1px solid var(--border); border-radius: 8px; font-size: 0.875rem;
        background: var(--surface); color: var(--text); }}
  .toolbar input[type=search]::placeholder {{ color: var(--text-3); }}
  .toolbar select, .toolbar button {{ padding: var(--sp-2) 10px; border: 1px solid var(--border);
        background: var(--surface); color: var(--text); border-radius: 8px; cursor: pointer;
        font-size: 0.8125rem; }}
  .toolbar select option {{ background: var(--surface); color: var(--text); }}
  .coverage {{ font-size: 0.75rem; color: var(--text-3); margin-left: auto; }}

  .group {{ background: var(--surface); border: 1px solid var(--border-soft); border-radius: var(--radius);
            margin-bottom: var(--sp-3); box-shadow: var(--shadow); overflow: hidden; }}
  .group summary {{ display: flex; align-items: center; gap: 10px; padding: var(--sp-3) var(--sp-4);
                    cursor: pointer; list-style: none; user-select: none; }}
  .group summary::-webkit-details-marker {{ display: none; }}
  .group summary::before {{ content: "▸"; color: var(--text-3); transition: transform .15s; }}
  .group[open] summary::before {{ transform: rotate(90deg); }}
  .g-name {{ font-weight: 600; font-size: 1rem; }}
  .g-count {{ color: var(--text-3); font-size: 0.75rem; }}
  .g-intro {{ padding: 0 var(--sp-4) 10px; font-size: 0.75rem; color: var(--text-3); }}
  .g-items {{ border-top: 1px solid var(--border-soft); }}

  .item {{ border-bottom: 1px solid var(--border-soft); }}
  .item:last-child {{ border-bottom: none; }}
  /* 单行两列布局：左列名称+说明（两行封顶），右列徽章/时间/箭头。压行高，消除右侧空白 */
  .item-head {{ display: grid; grid-template-columns: minmax(0, 1fr) auto;
                align-items: center; gap: 10px; padding: 8px var(--sp-4); cursor: pointer; }}
  .item-head:hover {{ background: var(--surface-2); }}
  .item-main {{ min-width: 0; }}
  .item-name {{ font-weight: 600; color: var(--text); overflow-wrap: anywhere; line-height: 1.35; }}
  /* 模型 id 用次级色 + 等宽小一号，与名称分主次 */
  .item-id {{ color: var(--text-2); font-family: var(--mono); font-size: 0.75rem;
              font-weight: 400; margin-left: 6px; }}
  .item-what {{ display: block; color: var(--text-2); font-size: 0.8125rem;
                overflow-wrap: anywhere; line-height: 1.4; margin-top: 1px; }}
  .item-meta {{ display: flex; align-items: center; gap: 8px; flex-wrap: nowrap;
                justify-self: end; }}
  .item-dl {{ color: var(--text-3); font-size: 0.6875rem; white-space: nowrap;
              font-family: var(--mono); }}
  .chev {{ color: var(--text-3); font-size: 0.6875rem; transition: transform .15s;
           justify-self: end; margin-left: 4px; }}
  .item.open .chev {{ transform: rotate(180deg); }}
  .item-detail {{ display: none; padding: var(--sp-1) var(--sp-4) var(--sp-3); }}
  .item.open .item-detail {{ display: block; }}
  .d-row {{ display: flex; gap: 10px; padding: 6px 0; border-top: 1px dashed var(--border-soft);
            font-size: 0.8125rem; }}
  .d-k {{ color: var(--text-3); white-space: nowrap; min-width: 76px; }}
  .d-v {{ flex: 1; line-height: 1.6; overflow-wrap: anywhere; }}
  .d-v ol {{ margin: 0; padding-left: 18px; }}
  .d-v a, .item-detail a {{ color: var(--link); font-family: var(--mono); font-size: 0.75rem; }}
  .d-gen, .d-low {{ color: var(--warn-fg); }}

  /* 徽章：语义色只给四类状态；其余中性 */
  .badge {{ display: inline-block; padding: 1px 8px; border-radius: 9px; font-size: 0.6875rem;
            white-space: nowrap; font-weight: 500; }}
  .badge-free {{ background: var(--ok-bg); color: var(--ok-fg); }}
  .badge-trial {{ background: var(--warn-bg); color: var(--warn-fg); }}
  .badge-pending {{ background: var(--muted-bg); color: var(--muted-fg); }}
  .badge-quota {{ background: var(--surface-2); color: var(--text-3); font-family: var(--mono); }}
  .tag {{ display: inline-block; padding: 1px 7px; border-radius: 8px; font-size: 0.6875rem;
          background: var(--surface-2); color: var(--text-3); }}
  .flag {{ display: inline-block; padding: 1px 7px; border-radius: 8px; font-size: 0.6875rem; font-weight: 500; }}
  .flag-card {{ background: var(--danger-bg); color: var(--danger-fg); }}
  .flag-exp {{ background: var(--warn-bg); color: var(--warn-fg); }}
  .hidden {{ display: none !important; }}
  footer {{ margin-top: var(--sp-5); font-size: 0.6875rem; color: var(--text-3); text-align: center; }}

  @media (max-width: 640px) {{
    .wrap {{ padding: 10px 8px 32px; }}
    .group summary {{ padding: 10px var(--sp-3); }}
    /* 窄屏：元信息换到第二行，仍靠左，箭头靠右 */
    .item-head {{ grid-template-columns: minmax(0, 1fr) auto; padding: 8px var(--sp-3); }}
    .item-meta {{ grid-column: 1 / 3; justify-self: start; flex-wrap: wrap; margin-top: 2px; }}
    .item-detail {{ padding: var(--sp-1) var(--sp-3) 10px; }}
    .coverage {{ margin-left: 0; width: 100%; }}
    .back-top {{ right: 16px; bottom: 64px; }}
  }}
</style>
</head>
<body>
<div class="page">
<div class="wrap">
  <header>
    <div class="head-row">
      <div>
        <h1>福利雷达日报 · {esc(date_str)}</h1>
        <div class="meta">抓取时间：{esc(fetch_time)}（Asia/Shanghai） · 数据源：OpenRouter、Free for Dev、FreeQuota、BYOK Models</div>
      </div>
      <div class="head-actions">
        <a class="lang-link" href="en.html" hreflang="en" lang="en">English</a>
        <button id="themeBtn" class="theme-btn" type="button" onclick="toggleTheme()" aria-label="切换深色或浅色模式">切换深色</button>
      </div>
    </div>
  </header>
  <div class="notice">本页只读汇总，不代领、不下单、不登录任何账号。不确定项已排除或标「待确认」。
    <span class="notice-sub">{DISCLAIMER_ZH} · {DISCLAIMER_EN}</span></div>
  <div class="stats">
    <div class="stat"><b>{len(rows)}</b>条目总数</div>
    <div class="stat"><b>{n_free}</b>确定免费</div>
    <div class="stat"><b>{n_trial}</b>限时试用</div>
    <div class="stat"><b>{n_pending}</b>待确认</div>
  </div>
  <div class="toolbar">
    <input id="q" type="search" placeholder="搜索名称、中文说明、用途…" oninput="applyFilters()">
    <select id="fUse" onchange="applyFilters()">
      <option value="">全部用途</option>
{use_options_html}
    </select>
    <select id="fCard" onchange="applyFilters()">
      <option value="">是否需卡：全部</option>
      <option value="0">无需信用卡</option>
      <option value="1">需信用卡</option>
    </select>
    <select id="fExp" onchange="applyFilters()">
      <option value="">是否会过期：全部</option>
      <option value="0">不过期/循环</option>
      <option value="1">会过期</option>
    </select>
    <button onclick="toggleAll(true)">全部展开</button>
    <button onclick="toggleAll(false)">全部折叠</button>
    <span class="coverage">说明已覆盖 {n_covered}/{len(rows)}（{coverage_pct}%）</span>
  </div>
  <div id="groups">
{groups_joined}
  </div>
  <div id="empty" class="notice" style="display:none">没有匹配的条目</div>
  <footer>由福利雷达自动生成 · 每日 08:00（Asia/Shanghai）更新 · 抓取失败的数据源会标「源暂不可用」，不编造内容。</footer>
</div>
<nav class="rail" id="rail" aria-label="板块导航">
  <a class="rail-item" href="#top" data-target="top" aria-current="true">顶部</a>
{rail_items}
</nav>
</div>
<button id="backTop" class="back-top" type="button" aria-label="返回顶部" onclick="window.scrollTo({{top:0, behavior:'smooth'}})">↑ 顶部</button>
<script>
function applyFilters() {{
  var q = document.getElementById('q').value.trim().toLowerCase();
  var use = document.getElementById('fUse').value;
  var card = document.getElementById('fCard').value;
  var exp = document.getElementById('fExp').value;
  var anyVisible = false;
  document.querySelectorAll('.group').forEach(function(g) {{
    var visible = 0;
    g.querySelectorAll('.item').forEach(function(it) {{
      var hit = (!q || it.getAttribute('data-search').indexOf(q) !== -1)
        && (!use || (it.getAttribute('data-use') || '').indexOf(use.toLowerCase()) !== -1)
        && (!card || it.getAttribute('data-card') === card)
        && (!exp || it.getAttribute('data-exp') === exp);
      it.classList.toggle('hidden', !hit);
      if (hit) visible++;
    }});
    g.classList.toggle('hidden', visible === 0);
    if (visible > 0) {{ anyVisible = true; if (q || use || card || exp) g.open = true; }}
  }});
  document.getElementById('empty').style.display = anyVisible ? 'none' : 'block';
}}
function toggleAll(open) {{
  document.querySelectorAll('.group').forEach(function(g) {{
    if (!g.classList.contains('hidden')) g.open = open;
  }});
}}
/* 亮/暗切换：只写 html[data-theme]，不改元素样式。
   v14：持久化优先用 URL hash（#theme=dark / #theme=light）——artifact 页面响应头带
   CSP sandbox 且无 allow-same-origin，opaque origin 下 localStorage 抛 SecurityError；
   location.hash 赋值是同文档导航，沙箱里允许。hash 没有才退回 localStorage（try/catch，
   留给将来非沙箱环境）；都没有 → 亮色。不用 history.replaceState（opaque origin 下会抛）。 */
function themeFromHash() {{
  var m = (location.hash || '').match(/theme=(dark|light)/);
  return m ? m[1] : null;
}}
function themeFromStorage() {{
  try {{
    var s = localStorage.getItem('wl_theme');
    return (s === 'light' || s === 'dark') ? s : null;
  }} catch (e) {{ return null; }}
}}
function effectiveTheme() {{
  return document.documentElement.getAttribute('data-theme') || 'light';
}}
function renderThemeBtn() {{
  var b = document.getElementById('themeBtn');
  if (b) b.textContent = effectiveTheme() === 'dark' ? '切换浅色' : '切换深色';
}}
function applyStoredTheme() {{
  var t = themeFromHash() || themeFromStorage() || 'light';
  document.documentElement.setAttribute('data-theme', t);
  renderThemeBtn();
}}
function toggleTheme() {{
  var next = effectiveTheme() === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  location.hash = 'theme=' + next;
  try {{ localStorage.setItem('wl_theme', next); }} catch (e) {{}}
  renderThemeBtn();
}}
applyStoredTheme();

/* v13：板块侧边栏——点击展开并平滑滚动；滚动时用窗口判定高亮当前板块 */
function railGo(target) {{
  if (target === 'top') {{ window.scrollTo({{top: 0, behavior: 'smooth'}}); return; }}
  var el = document.getElementById(target);
  if (!el) return;
  if (el.tagName === 'DETAILS' && !el.open) el.open = true;
  el.scrollIntoView({{behavior: 'smooth', block: 'start'}});
}}
document.querySelectorAll('.rail-item').forEach(function(a) {{
  a.addEventListener('click', function(e) {{
    e.preventDefault();
    railGo(a.getAttribute('data-target'));
  }});
}});
function railHighlight() {{
  var links = Array.prototype.slice.call(document.querySelectorAll('.rail-item'));
  var current = 'top';
  var probe = window.innerHeight * 0.3;
  links.forEach(function(a) {{
    var t = a.getAttribute('data-target');
    if (t === 'top') return;
    var el = document.getElementById(t);
    if (!el || el.classList.contains('hidden')) return;
    if (el.getBoundingClientRect().top <= probe) current = t;
  }});
  links.forEach(function(a) {{
    if (a.getAttribute('data-target') === current) a.setAttribute('aria-current', 'true');
    else a.removeAttribute('aria-current');
  }});
}}
window.addEventListener('scroll', railHighlight, {{passive: true}});
railHighlight();

/* v13：返回顶部按钮——滚动超过 400px 才出现（opacity 过渡，不用 display 硬切） */
var backTopBtn = document.getElementById('backTop');
function backTopTick() {{
  if (!backTopBtn) return;
  backTopBtn.classList.toggle('visible', window.scrollY > 400);
}}
window.addEventListener('scroll', backTopTick, {{passive: true}});
backTopTick();
</script>
</body>
</html>'''
    assert len(rows) >= 500, f'rows too few: {len(rows)}'
    assert not re.search(r'<script\s+src=|<link\s+href=', html_doc), 'external dependency found'
    open(OUT, 'w', encoding='utf-8').write(html_doc)
    if FALLBACK:
        os.makedirs(os.path.dirname(FALLBACK), exist_ok=True)
        open(FALLBACK, 'w', encoding='utf-8').write(html_doc)
        print(f'also wrote {FALLBACK}')
    pool = pick_highlights(by_src, src_order, 2)
    en_path = os.path.join(os.path.dirname(OUT) or '.', 'en.html')
    en_doc = build_en_doc(pool, by_src, src_order, n_free, now.strftime('%Y-%m-%d'))
    assert not re.search(r'<script\s+src=|<link\s+href=', en_doc), 'external dependency in en.html'
    # en 完整列表断言：条目数与中文页一致且 ≥500，四组齐全，搜索与筛选控件在
    n_en_items = en_doc.count('class="item"')
    assert n_en_items == len(rows), f'en.html items {n_en_items} != index items {len(rows)}'
    assert n_en_items >= 500, f'en.html items too few: {n_en_items}'
    for src in ('OpenRouter', 'Free for Dev', 'FreeQuota', 'BYOK Models'):
        assert f'id="group-{src}"' in en_doc, f'en.html missing group {src}'
    assert 'id="q" type="search"' in en_doc and 'id="fCat"' in en_doc, 'en.html missing search/filter controls'
    # en 可见文案为英文：剥标签后剔除双语免责声明与中文链接文案，不得余 CJK
    en_text = re.sub(r'<script.*?</script>', '', en_doc, flags=re.S)
    en_text = re.sub(r'<style.*?</style>', '', en_text, flags=re.S)
    en_text = re.sub(r'<[^>]+>', '', en_text)
    for frag in (DISCLAIMER_ZH, '中文日报', '中文完整日报'):
        en_text = en_text.replace(frag, '')
    cjk = re.findall(r'[一-鿿]', en_text)
    assert not cjk, f'en.html visible text has CJK: {cjk[:10]}'
    open(en_path, 'w', encoding='utf-8').write(en_doc)
    print(f'wrote {OUT}: {len(rows)} rows (free={n_free}, trial={n_trial}, pending={n_pending}, '
          f'covered={n_covered}/{len(rows)}={coverage_pct}%) by_src={ {k: len(v) for k, v in by_src.items()} }')
    print(f'wrote {en_path}: English page, {n_en_items} full-list items + {len(pool)} highlights')


if __name__ == '__main__':
    build()