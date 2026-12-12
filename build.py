#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下書きmd → 記事HTML、posts.json → 一覧(index.html)・sitemap.xml。
記事は Netlify の https://madoka-fukushi-taxi.netlify.app/blog/<slug>.html から転送表示される。
そのためリンク・画像・CSSは「/」始まり（Netlify側の実体）に直す。"""
import re, html, json, pathlib
R = pathlib.Path(__file__).parent
SITE = 'https://madoka-fukushi-taxi.netlify.app'
E = html.escape

def absolutize(h):
    return re.sub(r'(href|src)="(?!https?:|/|#|tel:|mailto:|data:)([^"]*)"', r'\1="/\2"', h)

def inline(s):
    s = E(s, quote=False)
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)

def table(rows):
    cells = [[c.strip() for c in r.strip().strip('|').split('|')] for r in rows if not re.match(r'^\|[-| :]+\|$', r.strip())]
    h = '<div class="scroll"><table>\n<thead><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells[0]) + '</tr></thead>\n<tbody>\n'
    for r in cells[1:]:
        h += '<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>\n'
    return h + '</tbody></table></div>'

def body(lines):
    out = []; i = 0; para = []
    def fl():
        nonlocal para
        if para: out.append('<p>' + inline(''.join(para)) + '</p>'); para = []
    while i < len(lines):
        l = lines[i].rstrip()
        if not l: fl(); i += 1; continue
        if l.startswith('|'):
            fl(); j = i
            while j < len(lines) and lines[j].startswith('|'): j += 1
            out.append(table(lines[i:j])); i = j; continue
        m = re.match(r'^(\d+)\. ', l)
        if l.startswith('- ') or m:
            fl(); tag = 'ol' if m else 'ul'; j = i; items = []
            while j < len(lines) and (lines[j].startswith('- ') if tag == 'ul' else re.match(r'^\d+\. ', lines[j])):
                items.append(re.sub(r'^(- |\d+\. )', '', lines[j].rstrip())); j += 1
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>'); i = j; continue
        para.append(l); i += 1
    fl(); return '\n    '.join(out)

def parse_draft(path):
    t = pathlib.Path(path).read_text(encoding='utf8')
    head, main = t.split('\n---\n', 1)
    title = re.search(r'^題名：(.+)$', head, re.M).group(1).strip()
    summ = re.search(r'^要約（80字）：(.+)$', head, re.M).group(1).strip()
    srcs = re.findall(r'^- (.+?)\s*(https?://\S+)\s*$', head, re.M)
    main = main.split('\n## 要確認')[0].strip().rstrip('-').strip()   # 「要確認」節は載せない
    main = re.sub(r'^# .+\n', '', main, count=1).strip()
    parts = re.split(r'^## (.+)$', main, flags=re.M)
    secs = [('はじめに', parts[0].strip().split('\n'))] + [(parts[k], parts[k + 1].strip().split('\n')) for k in range(1, len(parts), 2)]
    return title, summ, srcs, secs

def article_html(slug, date, title, summ, srcs, secs):
    h = (R / '_tpl/article.html').read_text(encoding='utf8')
    url = f'{SITE}/blog/{slug}.html'
    h = re.sub(r'<title>.*?</title>', f'<title>まどか福祉タクシー｜{E(title)}</title>', h)
    h = h.replace('まどか福祉タクシー｜「家に帰りたい」と言われたら、家族ができること｜一時帰宅という選択肢', f'まどか福祉タクシー｜{E(title)}')
    old = re.search(r'<meta name="description" content="(.*?)">', h).group(1)
    h = h.replace(old, E(summ))
    h = h.replace(f'{SITE}/blog-ittaku-kaeritai.html', url)
    h = h.replace('"headline": "「家に帰りたい」と言われたら、家族ができること：一時帰宅という選択肢"', f'"headline": "{title}"')
    h = h.replace('2026-11-25', date)
    y, mo, d = date.split('-'); dj = f'{int(y)}年{int(mo)}月{int(d)}日'
    panels = ''.join(f'\n  <section class="panel">\n    <h2>{E(hh)}</h2>\n    {body(b)}\n  </section>\n' for hh, b in secs)
    srcp = ('\n  <section class="panel">\n    <h2>出典・参考</h2>\n    <ul>' +
            ''.join(f'<li>{E(n)}：<a href="{u}" rel="noopener" target="_blank">{E(u)}</a></li>' for n, u in srcs) +
            '</ul>\n    <p class="note">※ 制度の内容は変わることがあります。手続きの前に、必ず最新の情報を各窓口でご確認ください。</p>\n  </section>\n')
    hero = (f'<div class="hero">\n    <div class="en">Blog</div>\n    <h1>{E(title)}</h1>\n    <p>{E(summ)}</p>\n'
            f'    <p class="meta">{dj}｜文責：<a href="company.html#ceo">榎並 貴斗</a>（まどか福祉タクシー代表・社会福祉士・精神保健福祉士・介護支援専門員）</p>\n  </div>\n')
    a = h.index('<div class="hero">'); b = h.index('<div class="cta-row"')
    h = h[:a] + hero + panels + srcp + '\n  ' + h[b:]
    h = h.replace('<a class="back" href="blog.html">', '<a class="back" href="/blog.html">')
    return absolutize(h)

def fmt_date(d):
    y, m, dd = d.split('-'); return f'{int(y)}年{int(m)}月{int(dd)}日'

def build_all():
    posts = json.loads((R / 'posts.json').read_text(encoding='utf8'))
    posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)
    # 一覧
    h = (R / '_tpl/index.html').read_text(encoding='utf8')
    li = ''.join(f'      <li><a href="{p["href"]}"><span class="d">{fmt_date(p["date"])}</span><span class="t">{E(p["title"])}</span><span class="s">{E(p["summary"])}</span></a></li>\n' for p in posts)
    h = re.sub(r'(<ul class="posts">\n).*?(    </ul>)', lambda m: m.group(1) + li + m.group(2), h, flags=re.S)
    h = h.replace('<a class="back" href="madoka.html">', '<a class="back" href="/madoka.html">')
    (R / 'index.html').write_text(absolutize(h), encoding='utf8')
    # サイトマップ（/blog.html と各記事のみ。サイト本体の sitemap.xml とは別ファイル）
    urls = [(f'{SITE}/blog.html', posts[0]['date'] if posts else '2026-12-12')] + [(f'{SITE}{p["href"]}', p['date']) for p in posts if p['href'].startswith('/blog/')]
    x = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    x += ''.join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.6</priority>\n  </url>\n' for u, d in urls)
    (R / 'sitemap.xml').write_text(x + '</urlset>\n', encoding='utf8')

def add_post(draft_path, date):
    title, summ, srcs, secs = parse_draft(draft_path)
    slug = 'p' + date.replace('-', '') + '-' + re.sub(r'^\d{4}-\d{2}-\d{2}_', '', pathlib.Path(draft_path).stem).replace('_', '-')
    (R / f'{slug}.html').write_text(article_html(slug, date, title, summ, srcs, secs), encoding='utf8')
    posts = json.loads((R / 'posts.json').read_text(encoding='utf8'))
    posts = [p for p in posts if p['slug'] != slug]
    posts.append({'slug': slug, 'href': f'/blog/{slug}.html', 'date': date, 'title': title, 'summary': summ, 'draft': pathlib.Path(draft_path).name})
    (R / 'posts.json').write_text(json.dumps(posts, ensure_ascii=False, indent=1), encoding='utf8')
    return slug, title

if __name__ == '__main__':
    build_all()
