"""Pobiera z liturgia.wiara.pl dzień liturgiczny, wspomnienie, sigla czytań i cytat dnia -> data/liturgia.json"""
import re, html, json, urllib.request, datetime, os, sys
from zoneinfo import ZoneInfo
URL = 'https://liturgia.wiara.pl/'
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
    path = os.path.join(os.path.dirname(__file__), '..', 'data', 'liturgia.json')
    json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(data, ensure_ascii=False, indent=1))
