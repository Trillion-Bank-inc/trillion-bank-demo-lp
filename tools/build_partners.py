"""協業・実証の企業（content/partners.json）から、トップの「Partners」の立体タイルをつくる。

  python3 tools/build_partners.py

- partners.json の items に企業を足すと、タイルが増える（空のときはセクションごと隠す）
- logo に画像のパスがあれば、それを使う（assets/partners/ に置く。正式なロゴを推奨）
- logo がなく domain だけのときは、その企業のサイトからロゴを簡易的に取ってくる
  （サイト内の構造化データの logo → SVG のアイコン → apple-touch-icon の順）。
  取れなかったときは、社名の文字だけのタイルにする
- ロゴは、先方に掲載の了解をいただいた企業だけを載せること
"""
import html as H
import json
import os
import re
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)  # noqa: E731
E = H.escape
UA = {'User-Agent': 'Mozilla/5.0 (site build; logo fetch)'}


def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=12) as r:
        return r.read(limit), r.headers.get('Content-Type', ''), r.geturl()


def find_logo_url(domain):
    """企業サイトのトップから、ロゴらしい画像のURLを探す"""
    body, _, base = get(f'https://{domain}/')
    page = body.decode('utf-8', 'ignore')
    cands = []
    for blob in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        for m in re.finditer(r'"logo"\s*:\s*(?:\{[^}]*?"url"\s*:\s*)?"([^"]+)"', blob):
            cands.append(m.group(1))
    for tag in re.findall(r'<link[^>]+>', page, re.I):
        rel = re.search(r'rel="([^"]+)"', tag, re.I)
        href = re.search(r'href="([^"]+)"', tag, re.I)
        if not rel or not href:
            continue
        r = rel.group(1).lower()
        if 'icon' in r and ('svg' in tag.lower()):
            cands.append(href.group(1))
        elif 'apple-touch-icon' in r:
            cands.append(href.group(1))
    cands.append('/apple-touch-icon.png')
    return [urllib.parse.urljoin(base, c) for c in cands]


def fetch_logo(item, slug):
    for url in find_logo_url(item['domain']):
        try:
            data, ctype, _ = get(url)
        except Exception:  # noqa: BLE001
            continue
        ext = 'svg' if 'svg' in ctype or url.lower().endswith('.svg') else 'webp' if 'webp' in ctype else 'jpg' if 'jpeg' in ctype else 'png' if 'png' in ctype else None
        if not ext or len(data) < 200:
            continue
        os.makedirs(P('assets', 'partners'), exist_ok=True)
        path = f'assets/partners/{slug}.{ext}'
        open(P(path), 'wb').write(data)
        return path
    return None


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-') or 'partner'


def tile(i, it):
    logo = it.get('logo') if it.get('logo') and os.path.exists(P(it['logo'])) else None
    if not logo and it.get('domain'):
        try:
            logo = fetch_logo(it, it.get('slug') or slugify(it['domain']))
        except Exception as e:  # noqa: BLE001
            print(f"  ロゴを取れませんでした：{it['name']}（{e.__class__.__name__}）→ 社名の文字で表示")
    face = (f'<img src="{E(logo)}" alt="{E(it["name"])}" loading="lazy" decoding="async">' if logo
            else f'<span class="ptn__word">{E(it["name"])}</span>')
    inner = f'<span class="ptn__face">{face}</span><span class="ptn__kind">{E(it.get("kind", ""))}</span>'
    if it.get('url'):
        inner = f'<a href="{E(it["url"])}" target="_blank" rel="noopener noreferrer" data-cursor="Visit">{inner}<span class="sr">（{E(it["name"])}のサイトを新しいタブで開きます）</span></a>'
    else:
        inner = f'<div>{inner}</div>'
    z = (0, 36, 14, 52, 24, 8)[i % 6]
    return f'        <li class="ptn__tile" style="--i:{i};--z:{z}">{inner}</li>'


def main():
    data = json.load(open(P('content', 'partners.json'), encoding='utf-8'))
    items = data.get('items', [])
    tiles = '\n'.join(tile(i, it) for i, it in enumerate(items))
    section = f'''<section class="ptn" id="partners" aria-labelledby="partners-title"{'' if items else ' hidden'}>
  <div class="ptn__inner">
    <h2 class="sec-h" id="partners-title"><span class="sec-h__en" aria-hidden="true">Partners</span><span class="sec-h__ja">{E(data.get('title', '協業・実証の企業'))}</span></h2>
    <div class="ptn__stage">
      <ul class="ptn__grid">
{tiles}
      </ul>
    </div>
  </div>
</section>'''
    idx = open(P('index.html'), encoding='utf-8').read()
    a, b = '<!-- PARTNERS -->', '<!-- /PARTNERS -->'
    idx = idx[:idx.index(a) + len(a)] + '\n' + section + '\n' + idx[idx.index(b):]
    open(P('index.html'), 'w', encoding='utf-8').write(idx)
    print(f'Partners：{len(items)}社' + ('' if items else '（空なのでセクションは隠しています）'))


if __name__ == '__main__':
    main()
