#!/usr/bin/env python3
"""README の日本地図（assets/japan.svg）を、いまの Instagram の投稿数で塗り直す。

  python3 scripts/japan_map.py <portfolio-astro のフォルダ>

毎日 .github/workflows/map.yml が流す。投稿と行った県は torifo/portfolio-astro の data/journey を読む。
色は数そのものでなく順位で決める：投稿のあるマスを少ない順に並べ、4 つに分ける。
"""
import collections, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
P = pathlib.Path(sys.argv[1]).expanduser()
sys.path[:0] = [str(P / 'scripts/journey'), str(P / 'scripts/ontology')]
import build_municipality_maps as B

W, H, SIZE, Y0 = 760, 400, 5.6, 14
COLORS = ['#113d24', '#1f7a35', '#2fa84a', '#56d364', '#a5f3ab']   # 投稿なし（行った県の地の色）、少ない順に 4 段


def load(name):
    return json.loads((P / 'data' / name).read_text(encoding='utf-8'))


def place(post, prefs, munis, pref_names):
    """表に無い新しい投稿の市区町村を、本文の地名から決める（決め方は portfolio-astro と同じ）"""
    if not prefs:
        return None
    text = B.body_of(post) + B.short_tags_of(post)
    return next((c for word, c in B.KNOWN_PLACES.items() if word in text), None) or next(
        filter(None, (B.match_by_name(munis, t, prefs, pref_names) for t in (B.date_line_place_of(post), B.body_of(post), B.short_tags_of(post)))), None)


def count_cells(muni):
    prefs = [p for r in load('journey/prefectures.json')['regions'] for p in r['prefectures']]
    pref_names = {re.sub('[都府県]$', '', p['name']) for p in prefs}
    # 政令指定都市は市でまとめる（表と同じ）。東京 23 区だけ区のまま
    munis = {m['code'][:5]: {'name': m['name'], 'pref': m['prefCode']} for m in load('ontology/municipalities.json')
             if not m['code'].startswith(m['prefCode'] + '000') and (m['prefCode'] == '13' or not m['name'].endswith('区'))}
    table, resolved = load('journey/post_municipalities.json')['posts'], load('journey/resolved.json')['posts']
    count, unplaced, off = collections.Counter(), 0, collections.Counter()
    for post in load('journey/posts.json')['posts']:
        found = resolved.get(post['id'], {})
        if found.get('hidden'):
            continue
        code = table.get(post['id']) or place(post, set(found.get('prefCodes', [])), munis, pref_names)
        if not code:
            unplaced += 1
        elif code not in muni:
            off[munis.get(code, {}).get('name', code)] += 1
        else:
            count[muni[code]] += 1
    print(f'地図に入れた投稿 {count.total()} 件・市区町村が決まらない {unplaced} 件・地図に無い島 {dict(off)}')
    return count, prefs


def levels(count):
    """マス → 段（1〜4）。いちばん上の段はいつも全体の約 4 分の 1 で、数マスだけを目立たせない"""
    v = sorted(count.values())
    cuts = [v[len(v) * q // 4 - 1] for q in (1, 2, 3)]
    lv = {i: 1 + sum(n > c for c in cuts) for i, n in count.items()}
    sizes = collections.Counter(lv.values())
    assert set(sizes) == {1, 2, 3, 4} and sizes[4] >= 20, f'段の分かれ方がおかしい: {sizes}'
    print('段ごとのマス', dict(sorted(sizes.items())))
    return lv


def f(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def draw(cells, lv, prefs):
    todo = [p for p in prefs if not p['visited']]
    groups = collections.defaultdict(list)
    for i, (x, y, pref) in enumerate(cells):
        groups[pref, lv.get(i, 0)].append((x, y))
    box = lambda cs: ''.join(f'M{f(x)} {f(y)}h{SIZE}v{SIZE}h-{SIZE}z' for x, y in cs)
    top = {p['code']: min(y for _, y, c in cells if c == p['code']) for p in prefs}
    paths = '\n'.join(f'<path fill="{COLORS[n]}" style="animation-delay:{(top[c] - Y0) / 373 * 1.4 + .2:.2f}s" d="{box(cs)}"/>'
                      for (c, n), cs in sorted(groups.items(), key=lambda g: (top[g[0][0]], g[0])) if c not in {p['code'] for p in todo})
    rest = ''
    for p in todo:
        cs = [(x, y) for x, y, c in cells if c == p['code']]
        tx, ty = sum(x for x, _ in cs) / len(cs) + SIZE / 2, top[p['code']]
        x0, y0, x1, y1 = min(cs)[0] - .6, ty - .6, max(cs)[0] + SIZE + .6, max(y for _, y in cs) + SIZE + .6
        # 黒く抜いて、県をひとまとめに細い線で囲む（マスごとに太い線で囲むと、小さい表示で中が隣の県の緑に見えた）
        rest += (f'<path fill="#000" stroke="#e3b341" stroke-width=".7" d="M{f(x0)} {f(y0)}H{f(x1)}V{f(y1)}H{f(x0)}z"/>\n'
                 f'<path fill="none" stroke="#e3b341" stroke-width=".8" d="M{f(tx)} {f(ty - 4)}V{f(ty - 20)}"/>\n'
                 f'<text x="{f(tx + 22)}" y="{f(ty - 28)}" text-anchor="end" font-size="24" font-weight="600" fill="#e3b341">{p["shortName"]}だけまだ</text>\n')
    done = 47 - len(todo)
    alt = (f'草のマスで描いた日本地図。47都道府県のうち{done}に行った。' + ''.join(f'{p["shortName"]}だけ黒く抜けていて、まだ行っていない。' for p in todo)
           + '緑が明るいマスほど Instagram の投稿が多い。旅と映画で見つけたアイディアをアプリにする')
    legend = ''.join(f'<rect x="{64 + i * 22}" y="289" width="18" height="18" rx="2" fill="{c}"/>' for i, c in enumerate(COLORS))
    return alt, f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">{alt}</title>
<!-- scripts/japan_map.py が作る。地図の形：国土数値情報（行政区域データ N03、2026年版、国土交通省）を加工して作成 -->
<style>
text{{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",sans-serif}}
.v path{{animation:on .5s ease-out backwards}}
@keyframes on{{from{{fill:#161b22}}}}
@media (prefers-reduced-motion:reduce){{.v path{{animation:none}}}}
</style>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0d1117" stroke="#30363d"/>
<g fill="#f0f6fc" font-size="36" font-weight="700"><text x="32" y="72">旅と映画で見つけた</text><text x="32" y="122">アイディアを</text><text x="32" y="172">アプリにする</text></g>
<g class="v">
{paths}
</g>
<path fill="none" stroke="#30363d" stroke-width="1.4" d="M618 376V330L650 308H736"/>
{rest}<g font-size="24" fill="#9da7b3"><text x="32" y="272">Instagramの投稿</text><text x="32" y="307">少</text>{legend}<text x="180" y="307">多</text></g>
<text x="32" y="368" font-size="25" fill="#9da7b3"><tspan font-size="46" font-weight="700" fill="#39d353">{done}</tspan> / 47都道府県</text>
</svg>
'''


def main():
    data = json.loads(pathlib.Path(__file__).with_name('japan_cells.json').read_text())
    count, prefs = count_cells(data['muni'])
    alt, svg = draw(data['cells'], levels(count), prefs)
    (ROOT / 'assets/japan.svg').write_text(svg, encoding='utf-8')
    readme = ROOT / 'README.md'
    text, n = re.subn(r'(<img src="assets/japan\.svg"[^>]*? alt=")[^"]*', lambda m: m[1] + alt, readme.read_text(encoding='utf-8'))
    assert n == 1, 'README の地図の alt が見つからない'
    readme.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
