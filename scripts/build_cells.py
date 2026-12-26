#!/usr/bin/env python3
"""地図のマスの表（japan_cells.json）を作る。地図の形を変えるときだけ、手元で流す。

  python3 scripts/build_cells.py <portfolio-astro のフォルダ> <N03 の市区町村 GeoJSON>

出力: cells = [x, y, 県コード]（SVG の座標）、muni = 市区町村コード → cells の番号
地図の形：国土数値情報（行政区域データ N03、2026年版、国土交通省）を加工して作成
"""
import collections, json, math, pathlib, sys

P = pathlib.Path(sys.argv[1]).expanduser()
sys.path[:0] = [str(P / 'scripts/journey'), str(P / 'scripts/ontology')]
import build_municipality_maps as B

KM, LAT0, N = 29.0, 36.5, 5                      # 1 マスの大きさ（km）、基準の緯度、マスの中の点の数
PITCH, X0, Y0 = 6.9, 336, 14
OX, OY = 636, 332                                # 沖縄の枠の原点
# 沖縄の枠：マス → 入れる市区町村。'47' は残り全部
INSET = {(0, 4): ['47207', '47381', '47382'], (3, 3): ['47214', '47375'], (6, 1): ['47'],
         (7, 0): ['47209', '47301', '47302', '47303', '47306', '47308', '47311', '47313', '47314', '47315'], (8, -1): ['46535']}

def proj(lon, lat):
    return (lon - 136) * 111.32 * math.cos(math.radians(LAT0)), -(lat - LAT0) * 110.95

share = collections.defaultdict(collections.Counter)
for f in json.loads((P / 'data/ontology/prefectures.geojson').read_text())['features']:
    g, code = f['geometry'], f['properties']['code']
    for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
        r = [proj(*pt[:2]) for pt in poly[0]]
        x0, y0, x1, y1 = B.bbox_of([r])
        for cx in range(math.floor(x0 / KM), math.floor(x1 / KM) + 1):
            for cy in range(math.floor(y0 / KM), math.floor(y1 / KM) + 1):
                n = sum(B.in_ring((cx + (a + .5) / N) * KM, (cy + (b + .5) / N) * KM, r) for a in range(N) for b in range(N))
                if n:
                    share[cx, cy][code] += n
grid = {k: s.most_common(1)[0][0] for k, s in share.items() if s.total() >= N * N * .42}
for code in {c for s in share.values() for c in s} - set(grid.values()):   # 小さい県も最低 1 マス
    grid[max((k for k in share if code in share[k]), key=lambda k: share[k][code])] = code
# 本土から離れた島（伊豆・小笠原・奄美）は描かない。沖縄は枠に描く
grid = {k: c for k, c in grid.items() if c != '47' and not (c == '13' and k[1] > 6) and not (c == '46' and k[1] > 22)}

mx, my = min(x for x, _ in grid), min(y for _, y in grid)
keys = sorted(grid)
cells = [[round(X0 + (x - mx) * PITCH, 1), round(Y0 + (y - my) * PITCH, 1), grid[x, y]] for x, y in keys]
index = {k: i for i, k in enumerate(keys)}
listed, okinawa = {}, None
for (x, y), codes in INSET.items():
    cells.append([round(OX + x * PITCH, 1), round(OY + y * PITCH, 1), codes[0][:2]])
    listed.update({c: len(cells) - 1 for c in codes})

muni, off = {}, []
for code, e in sorted(B.read_municipalities(pathlib.Path(sys.argv[2]).expanduser()).items()):
    if code in listed or code[:2] == '47':
        muni[code] = listed.get(code, listed['47'])
        continue
    x, y = B.ring_centroid([proj(*pt) for pt in max((p[0] for p in e['polygons']), key=B.ring_area)])
    here = (math.floor(x / KM), math.floor(y / KM))
    near = min((k for k in keys if grid[k] == code[:2]), key=lambda k: math.dist(k, here))   # 同じ県のいちばん近いマス
    if math.dist(near, here) > 3:
        off.append(e['name'])
    else:
        muni[code] = index[near]
assert len({c[2] for c in cells}) == 47 and len(muni) > 1700
out = pathlib.Path(__file__).with_name('japan_cells.json')
out.write_text(json.dumps({'cells': cells, 'muni': muni}, separators=(',', ':')) + '\n')
print('マス', len(cells), '／市区町村', len(muni), '／地図に無い島', off, '／', out.stat().st_size, 'bytes')
