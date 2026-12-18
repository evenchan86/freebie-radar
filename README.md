# 福利雷达 · 全云端日报

每天北京时间 08:00（UTC 00:00）由 GitHub Actions 抓取公开福利源，生成自包含单文件 HTML，发布到 GitHub Pages。

公网地址：`https://evenchan86.github.io/freebie-radar/`

## 数据来源

- OpenRouter `/api/v1/models`，筛零价模型
- free-for.dev `README.md`
- FreeQuota `data/services.json`（GitHub contents API raw）
- awesome-free-byok-models README（GitHub contents API raw）

## 结构

- `scripts/fetch_sources.py`：抓取四源并解析 free-for.dev
- `scripts/build_digest.py`：分类、去重、套中文词条、渲染 HTML
- `scripts/reasons_zh.py`：中文额度理由模板
- `data/glossary.json`：中文词条表
- `.github/workflows/daily.yml`：定时构建与发布

## 发布

workflow 把 `index.html` 强推到 `gh-pages` 分支的单提交，Pages 从该分支提供服务。仅用 workflow 自带的 `GITHUB_TOKEN`，无需长期凭据。失败时页面保留上一版。

## 本地复跑

```bash
mkdir -p /tmp/wl-cloud/data
WL_DATA=/tmp/wl-cloud/data python3 scripts/fetch_sources.py
WL_DATA=/tmp/wl-cloud/data WL_OUT=/tmp/wl-cloud/index.html WL_FALLBACK= python3 scripts/build_digest.py
```

`WL_DATA` 默认指向 `scripts/`；`WL_FALLBACK` 留空可关闭本地兜底写入，避免污染 runner 或本机 home。
