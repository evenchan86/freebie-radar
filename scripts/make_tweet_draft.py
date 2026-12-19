#!/usr/bin/env python3
"""生成每日中英双语推文草稿——纯文本，仅供人工复制粘贴到 X。

本脚本不发布任何内容：不接 X API、不存任何凭据、不做任何网络写操作。
唯一的网络访问是 best-effort GET 上一版已发布的草稿（用于计算条目总数的
日间变化），任何失败都静默忽略、按「新基线」文案处理。

输入：与 build_digest.py 相同——WL_DATA（源数据目录）、WL_OUT（构建产物
路径；本脚本仅用它校验草稿总数与页面一致，并决定草稿输出位置）。
输出：WL_OUT 同目录下的 tweet-draft.md（裸跑默认 /tmp/tweet-draft.md）。
每日 workflow 会把它与 index.html / en.html 一起发布到 gh-pages，
owner 可直接从站点 URL 取用。
"""
from __future__ import annotations

import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_digest  # noqa: E402  共用 collect_rows/pick_highlights，保证总数与页面严格一致

SITE = 'https://evenchan86.github.io/freebie-radar'
PREV_DRAFT_URL = SITE + '/tweet-draft.md'
TAGS_ZH = '#免费额度 #开发者工具'
TAGS_EN = '#FreeAPI #DevTools'


def fetch_prev():
    """best-effort 抓上一版已发布草稿，返回 (上次总数, 上次日期)；失败返回 (None, None)。"""
    try:
        import urllib.request
        req = urllib.request.Request(PREV_DRAFT_URL, headers={'User-Agent': 'freebie-radar-tweet-draft/1.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            prev = r.read().decode('utf-8', errors='replace')
        m_total = (re.search(r'Total:\s*(\d+)\s+free developer perks', prev)
                   or re.search(r'今日收录\s*(\d+)', prev))
        m_date = re.search(r'# 推文草稿 · (\d{4}-\d{2}-\d{2})', prev)
        return (int(m_total.group(1)) if m_total else None,
                m_date.group(1) if m_date else None)
    except Exception:
        return None, None


def main():
    now = datetime.datetime.now()
    date_iso = now.strftime('%Y-%m-%d')
    date_cn = now.strftime('%Y年%m月%d日')
    rows, by_src, src_order, n_free, n_trial, n_pending, n_covered = build_digest.collect_rows(now)
    total = len(rows)

    # 与已构建页面的一致性校验：不一致只 WARNING，不中断（草稿仍照发，owner 可见）
    try:
        page = open(build_digest.OUT, encoding='utf-8', errors='replace').read()
        m = re.search(r'<b>(\d+)</b>条目总数', page)
        if m and int(m.group(1)) != total:
            print(f'WARNING: tweet draft total={total} != page total={m.group(1)}')
    except OSError:
        pass

    prev_total, prev_date = fetch_prev()
    if prev_total is None:
        delta_zh, delta_en = '（首次建立基线）', '(new baseline)'
    else:
        delta = total - prev_total
        if prev_date == (now - datetime.timedelta(days=1)).strftime('%Y-%m-%d'):
            when_zh, when_en = '较昨日', 'vs yesterday'
        elif prev_date:
            when_zh, when_en = f'较上期（{prev_date}）', f'vs previous issue ({prev_date})'
        else:
            when_zh, when_en = '较上期', 'vs previous issue'
        if delta == 0:
            delta_zh, delta_en = f'（与{when_zh}持平）', f'(unchanged {when_en})'
        else:
            delta_zh, delta_en = f'（{when_zh} {delta:+d}）', f'({delta:+d} {when_en})'

    counts = ' · '.join(f'{s} {len(by_src[s])}' for s in src_order)

    # 推文亮点：每源取 1 条，再按评分取前 3（不足 3 条有几条用几条）
    pool = build_digest.pick_highlights(by_src, src_order, 1)
    pool.sort(key=build_digest.hl_score, reverse=True)
    picks = pool[:3]

    hl_zh = '\n'.join(
        f'{i}. {r["title"]} — {build_digest.SRC_BLURB_ZH.get(r["src"], "免费福利")}'
        for i, r in enumerate(picks, 1))
    hl_en = '\n'.join(f'{i}. {r["title"]} — {build_digest.en_note(r)}'
                      for i, r in enumerate(picks, 1))

    doc = f'''# 推文草稿 · {date_iso}

> 由 scripts/make_tweet_draft.py 自动生成，仅供人工复制粘贴到 X；本仓库不自动发推、不接 X API、不存凭据。
> 中文版可能超过 280 字符，可按需删减或拆成 thread。
> Auto-generated draft for manual posting. Nothing is posted automatically; no X API, no credentials.

## 中文版（复制以下内容）

🎁 福利雷达日报 · {date_cn}
今日收录 {total} 条开发者免费福利：{counts} {delta_zh}。
亮点：
{hl_zh}
完整日报（中文）：{SITE}/
{TAGS_ZH}

## English version (copy below)

🎁 Freebie Radar · {date_iso}
Total: {total} free developer perks today ({counts}) {delta_en}.
Highlights:
{hl_en}
Full digest (Chinese): {SITE}/
{TAGS_EN}
'''

    out = os.path.join(os.path.dirname(build_digest.OUT) or '.', 'tweet-draft.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(doc)
    print(f'wrote {out}: total={total}, highlights={len(picks)}, '
          f'baseline={"prev found" if prev_total is not None else "new"}')


if __name__ == '__main__':
    main()