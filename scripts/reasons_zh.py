#!/usr/bin/env python3
"""把英文的「为什么值得领」描述转成简短中文一句话（产品名/专有名词/数字保留原文）。

确定性转换，不依赖网络或手动补写，每天自动运行时同样成立：
从英文描述里识别「额度类型 + 数量 + 周期」，套进中文模板；
识别不到的部分作为关键词保留在句尾（产品名等专有名词不强求翻译）。
页面上理由一律以中文骨架呈现，不再出现整段英文。

用法：from reasons_zh import zh_reason
"""
import re

_NUM = r'[\d,$.]+'


def _pick_quota(desc):
    """从描述里提取一个额度片段：数量+单位（+周期）。"""
    pats = [
        rf'({_NUM}\s*(?:requests?|reqs?|calls?|messages?|emails?|tokens?|minutes?|hours?|SMS|users?|records?|pages?|invocations?|builds?|tasks?|zaps?|projects?|repositories?|repos?|clusters?|nodes?|instance hours?|GB|TB|MB|KB|characters?|words?)(?:\s*(?:/|\bper\b|\bevery\b)\s*(?:day|month|week|hour|minute|organization|project|user|workspace|account))?)',
        r'(\$\d+(?:\.\d+)?\s*(?:credit|new-user credit|signup credit|free credit)?)',
        rf'({_NUM}\s*(?:million|billion|k|M|B)?\s*(?:free )?(?:tokens?|requests?|calls?|messages?|emails?|minutes?|hours?|users?|records?|pages?|invocations?|SMS))',
        r'((?:unlimited|无限)\s*(?:transcription|requests?|calls?|messages?|emails?|users?|projects?|storage|bandwidth)?)',
    ]
    for p in pats:
        m = re.search(p, desc, flags=re.IGNORECASE)
        if m:
            q = re.sub(r'\s+', ' ', m.group(1)).strip()
            if q:
                return q
    return ''


def _pick_period(desc):
    m = re.search(r'\b(per|/|every)\s+(day|month|week|hour|minute)\b|\b(daily|monthly|weekly|hourly)\b|\b(resets?|replenishes?)\b|\b(1st of each month)\b', desc, flags=re.IGNORECASE)
    if not m:
        return ''
    g = [x for x in m.groups() if x]
    return g[0].lower() if g else ''


_PERIOD_ZH = {
    'day': '每天', 'daily': '每天', 'month': '每月', 'monthly': '每月',
    'week': '每周', 'weekly': '每周', 'hour': '每小时', 'hourly': '每小时',
    'minute': '每分钟', 'organization': '每组织', 'project': '每项目',
    'user': '每用户', 'workspace': '每工作区', 'account': '每账户',
    'resets': '重置', 'replenishes': '补充', '1st of each month': '每月 1 日重置',
}


def _keywords(desc, quota):
    """提取值得保留的英文关键词（产品名、能力词），去掉额度部分和虚词。"""
    rest = desc
    if quota:
        rest = rest.replace(quota, ' ')
    # 去掉句读与常见虚词
    words = re.findall(r'[A-Za-z][A-Za-z0-9.\-/+]{2,}|\$[\d.]+', rest)
    stop = {
        'the', 'and', 'for', 'with', 'from', 'that', 'this', 'are', 'can', 'has',
        'have', 'was', 'were', 'been', 'its', "it's", 'all', 'any', 'each', 'per',
        'offers', 'offer', 'provides', 'provide', 'includes', 'include', 'including',
        'tier', 'plan', 'free', 'credit', 'credits', 'trial', 'users', 'user',
        'models', 'model', 'api', 'apis', 'also', 'only', 'more', 'most', 'than',
        'then', 'them', 'they', 'their', 'there', 'which', 'when', 'where', 'while',
        'your', 'you', 'our', 'we', 'us', 'an', 'a', 'of', 'to', 'in', 'on', 'at',
        'by', 'or', 'as', 'is', 'it', 'be', 'no', 'not', 'new', 'one', 'two',
        'shared', 'across', 'within', 'up', 'down', 'out', 'over', 'under',
        # 通用形容词/动词/无信息词，不进关键词
        'basic', 'templates', 'template', 'downloads', 'writer', 'first', 'helps',
        'open', 'source', 'account', 'bring', 'single', 'node', 'ram', 'cpu',
        'vcpu', 'gb', 'tb', 'mb', 'kb', 'unlimited', 'limited', 'near', 'zero',
        'latency', 'locations', 'worldwide', 'edge', 'service', 'services',
        'supports', 'support', 'allows', 'allow', 'enables', 'enable', 'gives',
        'give', 'gets', 'get', 'use', 'used', 'using', 'usage', 'based', 'like',
        'well', 'many', 'much', 'some', 'such', 'other', 'others', 'both', 'same',
        'different', 'specific', 'particular', 'various', 'multiple', 'standard',
        'default', 'simple', 'easy', 'fast', 'quick', 'powerful', 'flexible',
        'reliable', 'secure', 'safe', 'private', 'public', 'global', 'local',
        'real', 'time', 'today', 'now', 'currently', 'recently', 'announced',
        'around', 'after', 'before', 'during', 'since', 'until', 'into', 'onto',
        'upon', 'via', 'vs', 'etc', 'eg', 'ie', 'e.g.', 'amount', 'published',
        'unpublished', 'eligible', 'region', 'regions', 'only', 'plus', 'minus',
        'expires', 'expire', 'expired', 'creation', 'created', 'activate',
        'activated', 'granted', 'grant', 'allocation', 'allocated', 'signup',
        'sign', 'bonus', 'welcome', 'package', 'method', 'linked', 'payment',
        'methods', 'card', 'cards', 'required', 'require', 'requires', 'needed',
        'need', 'needs', 'want', 'wants', 'min', 'mins', 'max', 'maximum',
        'minimum', 'avg', 'average', 'total', 'sum', 'rate', 'rates', 'limit',
        'limits', 'quota', 'quotas', 'allowance', 'allowances', 'cap', 'caps',
        'workspace', 'workspaces', 'organization', 'organizations', 'project',
        'projects', 'repository', 'repositories', 'repo', 'repos', 'cluster',
        'clusters', 'instance', 'instances', 'invocation', 'invocations',
        'call', 'calls', 'request', 'requests', 'message', 'messages', 'email',
        'emails', 'token', 'tokens', 'minute', 'minutes', 'hour', 'hours',
        'day', 'days', 'month', 'months', 'week', 'weeks', 'year', 'years',
        'sms', 'voice', 'video', 'audio', 'transcription', 'summaries',
        'summary', 'storage', 'bandwidth', 'builds', 'build', 'pipeline',
        'pipelines', 'minutes', 'seconds', 'page', 'pages', 'record', 'records',
        'character', 'characters', 'word', 'words', 'user', 'users', 'account',
        'accounts', 'management', 'manager', 'admin', 'dashboard', 'console',
        'portal', 'platform', 'platforms', 'gateway', 'routers', 'router',
        'endpoint', 'endpoints', 'compatibility', 'compatible', 'openai',
    }
    seen = []
    for w in words:
        wl = w.lower().strip('.,;:')
        if wl in stop or len(wl) < 3:
            continue
        if wl not in seen:
            seen.append(w)
        if len(seen) >= 4:
            break
    return seen


def zh_reason(desc, source=''):
    """返回一句中文理由：中文模板 + 原文关键词。desc 为英文描述字段。"""
    desc = (desc or '').strip()
    if not desc:
        return '有免费额度，可直接使用'
    if re.search(r'[\u4e00-\u9fff]', desc):
        return desc[:140]  # 已是中文

    quota = _pick_quota(desc)
    period = _pick_period(desc)
    period_zh = _PERIOD_ZH.get(period, '')
    kws = _keywords(desc, quota)
    kw_s = '、'.join(kws)

    # 判定句子骨架
    low = desc.lower()
    retired = 'retired' in low or 'shutdown' in low or 'sunset' in low or 'winding down' in low
    if retired:
        return '服务已退役或停止运营，不再可领'[:150]
    if 'one-time' in low or 'one time' in low or 'welcome' in low or 'sign-up' in low or 'signup' in low or 'trial' in low:
        base = '一次性/试用额度'
    elif 'never' in low or 'forever' in low or 'does not expire' in low or 'no expiration' in low:
        base = '永久免费额度'
    elif period_zh or quota:
        base = '循环免费额度'
    else:
        base = '提供免费使用额度'

    if quota:
        q_zh = quota
        if period_zh and period_zh not in q_zh:
            q_zh = f'{q_zh}（{period_zh}）'
        head = f'{base}：{q_zh}'
    else:
        head = base

    if kw_s:
        return f'{head}，面向 {kw_s}'[:150]
    return head[:150]


if __name__ == '__main__':
    tests = [
        'Main chat models (gpt-oss-120b, gpt-oss-20b, qwen3.8-27b): 10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day per organization; Whisper: 10 req/min, 100 req/day, 1,800 req/day',
        'The free tier offers 10,000 requests/day shared across all models with near-zero latency from edge locations worldwide.',
        'Free Postgres expires 30 days after creation, with a 14-day trial of paid features.',
        'Trial: 100 SMS messages, 100 WhatsApp messages, 75 voice minutes, 3,000 emails, 10,000 Video participant minutes',
        'Free forever plan: unlimited transcription for shared bot meetings, limited AI summaries, 400 minutes storage.',
        '$5 new-user credit is one-time',
        '1 million free tokens per eligible model, Singapore region only',
        'AuthKit user management free for first 1M monthly active users (then $25/month)',
        'Some new accounts receive a one-time sign-up credit (amount unpublished)',
        'Free tier (no payment method linked): 20 requests/min, 20 requests/day and 200,000 tokens/day',
        'Free input/output tokens on limited models (e.g. Gemini 4 Hydrogen, Gemini 3.8 Flash, Flash-Lite models); per-project RPM/TPM limits apply',
        'Ampere A1 Arm: 1,500 OCPU-hours + 9,000 GB-hours/month (equivalent to 2 VMs with 4 OCPUs and 24 GB RAM)',
        'Service shutdown announced for around April 2027',
        'GitHub Models is being retired',
    ]
    for t in tests:
        print('IN :', t[:95])
        print('OUT:', zh_reason(t))
        print()