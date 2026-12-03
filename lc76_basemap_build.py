#!/usr/bin/env python3
"""Build LC76_Basemap.json — the offline atlas map drawn under the pins on R44.

Source: Natural Earth 1:10m vector data (public domain — naturalearthdata.com,
terms of use read 3 Dec 2026), from github.com/nvkelso/natural-earth-vector,
folder geojson/. Download these six files into one folder and pass it:

  ne_10m_admin_0_countries  ne_10m_coastline  ne_10m_lakes
  ne_10m_rivers_lake_centerlines  ne_10m_roads  ne_10m_populated_places_simple

  python3 lc76_basemap_build.py /path/to/folder

The map is cut to Southern and East Africa (BBOX below), simplified, and
rounded to 3 decimals (about 100 m) — an overview and planning map, never
for navigation. Needs: shapely.
"""
import json, sys, os
from shapely.geometry import shape, mapping, box

BBOX = (8.0, -36.0, 44.0, 6.0)        # lon min, lat min, lon max, lat max
TOL = {'countries': 0.01, 'coast': 0.01, 'lakes': 0.01, 'rivers': 0.01, 'roads': 0.01}
CLIP = box(*BBOX)

def rnd(o):
    if isinstance(o, float): return round(o, 3)
    if isinstance(o, (list, tuple)): return [rnd(x) for x in o]
    return o

def load(folder, name):
    with open(os.path.join(folder, name + '.geojson'), encoding='utf-8') as f:
        return json.load(f)['features']

def cut(features, tol, keep, props):
    out = []
    for f in features:
        if not keep(f['properties']): continue
        g = shape(f['geometry'])
        if not g.intersects(CLIP): continue
        g = g.intersection(CLIP).simplify(tol, preserve_topology=True)
        if g.is_empty: continue
        m = mapping(g)
        out.append({'type': 'Feature', 'properties': props(f['properties']),
                    'geometry': {'type': m['type'], 'coordinates': rnd(m['coordinates'])}})
    return out

def main(folder):
    layers = {}
    layers['countries'] = cut(load(folder, 'ne_10m_admin_0_countries'), TOL['countries'],
        lambda p: True, lambda p: {'name': p.get('NAME') or p.get('ADMIN')})
    layers['coast'] = cut(load(folder, 'ne_10m_coastline'), TOL['coast'], lambda p: True, lambda p: {})
    layers['lakes'] = cut(load(folder, 'ne_10m_lakes'), TOL['lakes'],
        lambda p: (p.get('scalerank') or 9) <= 6, lambda p: {'name': p.get('name')})
    layers['rivers'] = cut(load(folder, 'ne_10m_rivers_lake_centerlines'), TOL['rivers'],
        lambda p: (p.get('scalerank') or 9) <= 7 and p.get('featurecla') != 'Lake Centerline',
        lambda p: {'name': p.get('name')})
    layers['roads'] = cut(load(folder, 'ne_10m_roads'), TOL['roads'],
        lambda p: p.get('continent') == 'Africa' and p.get('type') in ('Major Highway', 'Road'),
        lambda p: {'major': p.get('type') == 'Major Highway'})
    towns = []
    for f in load(folder, 'ne_10m_populated_places_simple'):
        p = f['properties']; lon, lat = f['geometry']['coordinates'][:2]
        if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]): continue
        cap = p.get('adm0cap') == 1
        if not cap and (p.get('scalerank') or 9) > 6: continue
        towns.append({'type': 'Feature', 'properties': {'name': p.get('name'), 'capital': cap},
                      'geometry': {'type': 'Point', 'coordinates': [round(lon, 3), round(lat, 3)]}})
    layers['towns'] = towns
    out = {'about': 'Offline atlas map for the LC76 Places page (R44). Natural Earth 1:10m, public domain '
                    '(naturalearthdata.com). Cut to lon %s..%s, lat %s..%s; simplified; overview and '
                    'planning only, not for navigation. Built by lc76_basemap_build.py.' % (BBOX[0], BBOX[2], BBOX[1], BBOX[3]),
           'bbox': list(BBOX), 'layers': layers}
    data = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    with open('LC76_Basemap.json', 'wb') as f:
        f.write(data.encode('utf-8'))
    print('LC76_Basemap.json', len(data) // 1024, 'KB;',
          ', '.join('%s %d' % (k, len(v)) for k, v in layers.items()))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
