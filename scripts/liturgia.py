"""Pobiera z liturgia.wiara.pl dzień liturgiczny, wspomnienie, sigla czytań i cytat dnia -> data/liturgia.json"""
import re, html, json, urllib.request, urllib.parse, datetime, os, sys
from zoneinfo import ZoneInfo
URL = 'https://liturgia.wiara.pl/'

HERE = os.path.dirname(os.path.abspath(__file__))
def heb2vul(n):
    if n <= 8 or n >= 148: return [n]
    if n in (9, 10): return [9]
    if n <= 113: return [n - 1]
    if n in (114, 115): return [113]
    if n == 116: return [114, 115]
    if n <= 146: return [n - 1]
    return [146, 147]
def verses(bible, ref, vulgate=True):
    m = re.match(r'^((?:[1-3]\s)?[A-ZŁŚŻ][a-ząćęłńóśźż]*)\s+(.+)$', ref.strip())
    if not m: return None
    bk, rest = m.group(1), m.group(2)
    B = bible.get(bk)
    if not B: return None
    out = []
    def chap(c):
        if bk == 'Ps' and vulgate:
            r = []
            for x in heb2vul(int(c)): r += [B.get(str(x), {})]
            d = {}
            for x in r: d.update({k: v for k, v in x.items() if k not in d})
            return d if r else {}
        return B.get(str(c), {})
    def add(c, a, b):
        C = chap(c)
        for v in sorted((int(k) for k in C), key=int):
            if a <= v <= b: out.append((c, v, C[str(v)]))
    for part in [p.strip() for p in rest.split(';') if p.strip()]:
        part = re.sub(r'[a-z]', '', part.replace(' ', ''))
        if ',' not in part:
            for c in re.findall(r'\d+', part)[:1]:
                C = chap(c); out += [(c, int(v), C[v]) for v in sorted(C, key=int)]
            continue
        c, vs = part.split(',', 1)
        for seg in vs.split('.'):
            if not seg: continue
            if '-' in seg:
                a, b = seg.split('-', 1)
                if ',' in b:
                    c2, b2 = b.split(',', 1)
                    add(c, int(a), 999); c = c2
                    add(c, 1, int(b2))
                else: add(c, int(a), int(b))
            else: add(c, int(seg), int(seg))
    if vulgate and bk == 'Ps' and out and out[0][1] == 1 and re.search(r'[Pp]salm|[Nn]a koniec|Dawid', out[0][2]) and len(out[0][2]) < 140: out = out[1:]
    return [{'c': c, 'v': v, 't': t} for c, v, t in out] or None
day_txt = ''
def saint_info(name):
    base = re.sub(r'\(.*?\)', '', name)
    base = re.sub(r'^(Świętego|Świętej|Świętych|Świętej Rodziny|Błogosławionego|Błogosławionej|Błogosławionych|Najświętszej)\s+', '', base).strip()
    if not base: return None
    def get(u):
        return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SwiatloPrayerApp/1.0 (family use)'}), timeout=20).read())
    stem = base.split()[0][:5].lower(); hit = None
    for qq in (base + ' święty', base + ' święta', base):
        res = get('https://pl.wikipedia.org/w/api.php?action=query&list=search&srlimit=5&format=json&srsearch=' + urllib.parse.quote(qq))['query']['search']
        hit = next((r for r in res if stem in r['title'].lower()), None)
        if hit: break
    if not hit: return None
    def extract(title):
        t = urllib.parse.quote(title)
        pg = get(f'https://pl.wikipedia.org/w/api.php?action=query&prop=extracts|pageprops&ppprop=disambiguation&exintro=1&explaintext=1&exsentences=5&redirects=1&titles={t}&format=json')['query']['pages']
        p = next(iter(pg.values()))
        return p.get('title', title), p.get('extract', '').strip(), 'disambiguation' in p.get('pageprops', {})
    title, text, dis = extract(hit['title'])
    lines_ = [l for l in text.split('\n') if ' – ' in l]
    if dis or len(lines_) >= 2:
        role = re.search(r'\((.*?)\)', name); role = role.group(1) if role else ''
        words = [w for w, a in (('biskup', 'bp'), ('męczenn', 'm'), ('dziewic', 'dz'), ('prezbiter', 'prezb'), ('zakonn', 'zak'), ('papież', 'pap'), ('doktor', 'dK')) if re.search(r'(^|\s)' + a + r'(\s|$)', role)]
        cands = [l for l in lines_ if day_txt in l] or lines_
        cands.sort(key=lambda l: -sum(w in l for w in words))
        if not cands: return None
        title, text, dis = extract(re.sub(r'\s*\(.*?\)', '', cands[0].split(' – ')[0]).strip())
        if dis or not text: return None
    text = re.sub(r'\s*\(ur\.[^)]*\)', '', text)
    return {'title': hit['title'], 'text': text, 'source': 'Wikipedia, licencja CC BY-SA 4.0'} if text else None
MON = ['stycznia','lutego','marca','kwietnia','maja','czerwca','lipca','sierpnia','września','października','listopada','grudnia']
def lines(src):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', src, flags=re.S)
    t = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    return [l.strip() for l in t.split('\n') if l.strip()]
def parse(src, today):
    L = lines(src)
    out = {'date': today.isoformat(), 'source': URL}
    # blok daty: "Niedziela", "29", "Listopada"
    i = next((k for k in range(len(L) - 2) if L[k + 1] == str(today.day) and L[k + 2].lower() == MON[today.month - 1]), None)
    if i is None:
        raise SystemExit('Nie znaleziono bloku dnia')
    j = i + 3; info = []
    while j < len(L) and L[j].lower() not in ('wiecej »', 'więcej »', 'czytania'):
        info.append(L[j]); j += 1
    out['day'] = info[0] if info else ''
    out['psalter'] = next((x for x in info if 'psałterza' in x), '')
    out['lectionary'] = next((x for x in info if x.lower().startswith('lekcjonarz')), '')
    out['saints'] = [x for x in info[1:] if x not in (out['psalter'], out['lectionary'])]
    k = L.index('Czytania', j) if 'Czytania' in L[j:j + 6] else j
    reads = []; k += 1
    labels = ('Pierwsze czytanie', 'Psalm', 'Drugie czytanie', 'Ewangelia', 'Aklamacja', 'Czytanie')
    while k < len(L) - 1 and L[k] != 'Cytat dnia':
        if L[k].startswith(labels): reads.append({'label': L[k], 'ref': L[k + 1]}); k += 2
        else: k += 1
    out['readings'] = reads
    if k < len(L) - 1 and L[k] == 'Cytat dnia': out['quote'] = L[k + 1]
    return out
if __name__ == '__main__':
    today = datetime.datetime.now(ZoneInfo('Europe/Warsaw')).date()
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 (Swiatlo family prayer app)'})
    src = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')
    data = parse(src, today)
    wujek = json.load(open(os.path.join(HERE, 'wujek.json'), encoding='utf-8'))
    ubg = json.load(open(os.path.join(HERE, 'ubg.json'), encoding='utf-8'))
    for r in data['readings']:
        r['verses'] = None; r['tr'] = None
        try: r['verses'] = verses(ubg, r['ref'], vulgate=False); r['tr'] = 'UBG' if r['verses'] else None
        except Exception: pass
        if not r['verses']:
            try: r['verses'] = verses(wujek, r['ref']); r['tr'] = 'Wujek' if r['verses'] else None
            except Exception: pass
    day_txt = f'{today.day} {MON[today.month - 1]}'
    data['saint_info'] = []
    for sname in data.get('saints', [])[:2]:
        try:
            si = saint_info(sname)
            if si: data['saint_info'].append(si)
        except Exception as e: pass
    path = os.path.join(os.path.dirname(__file__), '..', 'data', 'liturgia.json')
    json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(data, ensure_ascii=False, indent=1))
