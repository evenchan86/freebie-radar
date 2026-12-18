#!/usr/bin/env python3
"""抓取四个公开免登录福利源，落到 WL_DATA 供 build_digest.py 使用。

只读公开 API/网页，不登录、不存凭据。GitHub 内容一律走
api.github.com contents/readme API（匿名公开）。

输出（WL_DATA 默认脚本所在目录）：
  openrouter_models.json   OpenRouter 模型 API 原始 JSON
  ffd_README.md            free-for.dev README.md（docsify SPA 的数据入口）
  fq_services.json         freequota data/services.json
  byok.md                  awesome-free-byok-models README
  ffd_flat.json            解析后的 free-for.dev 条目
用法：WL_DATA=<dir> python3 -I fetch_sources.py
退出码：全部成功 0；任一源失败仍写文件并返回 1（build_digest 会把失败源标"源暂不可用"）。
"""
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('WL_DATA', HERE)
import sys

import sys

CURL = ['curl', '-fsSL', '--retry', '3', '--retry-delay', '2', '--connect-timeout', '20',
        '--max-time', '60', '-H', 'Accept: application/vnd.github+json',
        '-H', f'User-Agent: freebie-radar/{sys.version_info.major}.{sys.version_info.minor}']

SOURCES = [
    # (输出路径, URL, 额外 curl 参数)
    (os.path.join(DATA, 'openrouter_models.json'), 'https://openrouter.ai/api/v1/models', []),
    (os.path.join(DATA, 'ffd_README.md'), 'https://free-for.dev/README.md', []),
    (os.path.join(DATA, 'fq_services.json'),
     'https://api.github.com/repos/Alain314159/freequota/contents/data/services.json',
     ['-H', 'Accept: application/vnd.github.raw']),
    (os.path.join(DATA, 'byok.md'),
     'https://api.github.com/repos/velo4705/awesome-free-byok-models/readme',
     ['-H', 'Accept: application/vnd.github.raw']),
]


def fetch(out, url, extra):
    os.makedirs(DATA, exist_ok=True)
    r = subprocess.run(CURL + extra + [url, '-o', out, '-w', '%{http_code}'],
                       capture_output=True, text=True)
    code = r.stdout.strip()
    ok = r.returncode == 0 and code == '200'
    print(f'{"OK " if ok else "FAIL"} {code} {url} -> {out}')
    return ok


def main():
    fails = 0
    for out, url, extra in SOURCES:
        if not fetch(out, url, extra):
            fails += 1
    # free-for.dev README -> 解析成 flat 条目（与 build_digest 的输入约定一致）
    try:
        s = open(os.path.join(DATA, 'ffd_README.md'), encoding='utf-8', errors='replace').read()
        import re
        sec_re = re.compile(r'^##\s+(.+?)\s*$')
        flat_re = re.compile(r'^  \* \[([^\]]+)\]\((https?://[^)\s]+)\)\s*(.*)$')
        sub_re = re.compile(r'^    \* \[([^\]]+)\]\((https?://[^)\s]+)\)\s*(.*)$')
        cur_sec = None
        cur_vendor = None
        flat = []
        for ln in s.split('\n'):
            m = sec_re.match(ln)
            if m:
                cur_sec = m.group(1).strip(); cur_vendor = None; continue
            m = flat_re.match(ln)
            if m:
                t, u, d = m.groups()
                d = re.sub(r'\s+', ' ', d).strip()
                if d:
                    flat.append({'section': cur_sec, 'title': t, 'url': u, 'desc': d})
                    cur_vendor = None
                else:
                    cur_vendor = t
                continue
            m = sub_re.match(ln)
            if m and cur_vendor:
                t, u, d = m.groups()
                flat.append({'section': cur_sec, 'vendor': cur_vendor, 'title': t,
                             'url': u, 'desc': re.sub(r'\s+', ' ', d).strip()})
        json.dump(flat, open(os.path.join(DATA, 'ffd_flat.json'), 'w'), ensure_ascii=False)
        print(f'OK  parsed free-for.dev: {len(flat)} entries -> ffd_flat.json')
    except Exception as e:
        print(f'FAIL free-for.dev parse: {e}')
        fails += 1
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())