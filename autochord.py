"""Tự điền hợp âm: đọc cao độ nốt trên khuông khóa Sol, mỗi ô nhịp chọn một hợp âm trong giọng."""
import numpy as np
from PIL import Image
import core, chords
STEP = [0, 2, 4, 5, 7, 9, 11]
NAME_S = 'C C# D D# E F F# G G# A A# B'.split(); NAME_F = 'C Db D Eb E F Gb G Ab A Bb B'.split()
HEADS = 'œˆ˙w'

def read(s):
    """Nốt [(x, bậc chữ 0..6, độ dài tương đối)], vạch nhịp và mép trên khuông."""
    q = 4
    a = np.array(core.render(s['pdf'], q)[0].convert('L'))[int(s['t']*q):int(s['b']*q), int(s['x0']*q):int(s['x1']*q)] < 200
    rows = np.where(a.mean(1) > .45)[0]
    lines = [g.mean()/q+s['t'] for g in np.split(rows, np.where(np.diff(rows) > 1)[0]+1) if len(g)]
    if len(lines) < 5: return None
    top, bot = lines[0], lines[4]; half = (bot-top)/8
    col = a[int((top-s['t'])*q)+1:int((bot-s['t'])*q)].mean(0)
    bars = [x/q+s['x0'] for x in np.where(col > .95)[0]]
    plain = lambda ch: bytes([ord(ch) & 255]).decode('mac_roman') if 0xF000 <= ord(ch) <= 0xF0FF else ch
    s = dict(s, notes=[(x, y, plain(c)) for x, y, c in s['notes']])
    notes = [(x, (2+int(round((bot-y)/half))) % 7, 2 if ch in '˙w' else 1)
             for x, y, ch in s['notes'] if ch in HEADS and top-5*half < y < bot+5*half]
    sig = [ch for x, y, ch in s['notes'] if ch in 'b#' and x < s['x0']+40 and top-3*half < y < bot+3*half]
    return sorted(notes), bars, top, sig

KEYS = ['C', 'G', 'D', 'A', 'E', 'B', 'F', 'Bb', 'Eb', 'Ab', 'Db', 'Am', 'Em', 'Bm', 'F#m', 'C#m', 'Dm', 'Gm', 'Cm', 'Fm', 'Bbm']

def _boxes(mask, h, w):
    """Tỷ lệ mực trong cửa sổ h×w đặt tại mỗi điểm."""
    c = np.pad(mask.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return (c[h:, w:]-c[:-h, w:]-c[h:, :-w]+c[:-h, :-w])/(h*w)

def read_image(s):
    """Đọc đầu nốt đặc trên ảnh quét: nốt trắng, nốt tròn chưa đọc được."""
    a = np.array(s['img'].convert('L')) < 170
    rows = np.where(a.mean(1) > .45)[0]
    lines = [g.mean() for g in np.split(rows, np.where(np.diff(rows) > 1)[0]+1) if len(g)]
    if len(lines) < 5: return None
    top, bot = lines[0], lines[4]; sp = (bot-top)/4
    h, w = max(3, int(.68*sp)), max(3, int(.72*sp))
    ys, xs = np.where(_boxes(a, h, w) > .9)
    blobs = []
    for x, y in sorted(zip(xs+w/2, ys+h/2)):
        g = next((g for g in blobs if x-g[1] <= 3 and abs(y-g[2]) < sp*.45), None)
        if g: g[1] = x; g[2] = (g[2]*g[3]+y)/(g[3]+1); g[3] += 1
        else: blobs.append([x, x, y, 1])
    notes = [((g[0]+g[1])/2, (2+int(round((bot-g[2])/(sp/2)))) % 7, 1) for g in blobs
             if g[1]-g[0] < sp*1.3 and g[0] > .08*a.shape[1] and top-2.5*sp < g[2] < bot+2.5*sp]
    col = a[int(top)+1:int(bot)].mean(0)
    bars = [x for x in np.where(col > .97)[0] if x > .06*a.shape[1]]
    return sorted(notes), bars, top, sp

def fill(systems, key=None, gospel=False):
    """key: hợp âm chủ người dùng chọn ('G', 'Em'); None = tự đoán (chỉ với PDF vector)."""
    if key:
        minor = key.endswith('m'); tonic = (NAME_S if '#' in key else NAME_F).index(key.rstrip('m'))
        major = (tonic+3) % 12 if minor else tonic
        n = major*7 % 12; sharps, flats = (n, 0) if n <= 6 else (0, 12-n)
        info = [read(s) if 'pdf' in s else read_image(s) for s in systems]
    else:
        if any('img' in s for s in systems): return systems, None
        info = [read(s) for s in systems]
        sig = next((i[3] for i in info if i and i[3]), [])
        flats = sig.count('b'); sharps = sig.count('#')
        major = (7*sharps-7*flats) % 12
    alter = {d: -1 for d in [6, 2, 5, 1, 4, 0, 3][:flats]} | {d: 1 for d in [3, 0, 4, 1, 5, 2, 6][:sharps]}
    pitch = lambda d: (STEP[d]+alter.get(d, 0)) % 12
    allnotes = [n for i in info if i for n in i[0]]
    if not allnotes: return systems, None
    if not key:
        minor = pitch(allnotes[-1][1]) == (major+9) % 12
        tonic = (major+9) % 12 if minor else major
    names = NAME_F if flats else NAME_S
    segs = []                                   # (dòng nhạc, [(x, cao độ, trọng số)])
    for n, (s, i) in enumerate(zip(systems, info)):
        if not i or not i[0]: continue
        notes, bars = i[0], i[1]; img = 'img' in s
        x0, x1 = (0, s['img'].width) if img else (s['x0'], s['x1'])
        # trường độ ước lượng theo khoảng cách tới nốt kế tiếp
        xs = [m[0] for m in notes]+[x1]
        gap = np.diff(xs); unit = max(1e-6, np.median(gap))
        timed = [(m[0], pitch(m[1]), float(np.clip(g/unit, .4, 2.5))*m[2]) for m, g in zip(notes, gap)]
        edges = [x0]+list(bars)+[x1]
        for a, b in zip(edges, edges[1:]):
            m = [t for t in timed if a < t[0] <= b]
            if b-a < (60 if img else 20) or not m: continue
            h = len(m)//2
            segs += [(n, m[:h]), (n, m[h:])] if len(m) >= 4 else [(n, m)]
    # bậc: (nửa cung tính từ chủ âm trưởng, thứ?, ưu tiên)
    D = {'I': (0, '', .16), 'ii': (2, 'm', 0), 'iii': (4, 'm', -.12), 'IV': (5, '', .09), 'V': (7, '', .09), 'vi': (9, 'm', .02)}
    if minor: D.update({'III7': (4, '', .08), 'vi': (9, 'm', .18)})
    T = {('V', 'I'): .24, ('IV', 'I'): .16, ('I', 'IV'): .17, ('I', 'V'): .13, ('ii', 'V'): .2, ('vi', 'ii'): .14,
         ('vi', 'IV'): .12, ('IV', 'V'): .16, ('I', 'vi'): .1, ('iii', 'vi'): .12, ('V', 'IV'): -.08, ('III7', 'vi'): .25}
    def emit(c, m):
        root = (major+D[c][0]) % 12
        tri = [root, (root+(3 if D[c][1] else 4)) % 12, (root+7) % 12]
        total = score = 0
        for j, (_, p, w) in enumerate(m):
            w *= 2 if j == 0 else 1
            total += w
            score += w*(1 if p in tri else -.45 if (p-1) % 12 in tri else .15)
        return score/total+D[c][2]
    home = 'vi' if minor else 'I'
    best = {c: (emit(c, segs[0][1])+(.25 if c == home else 0), [c]) for c in D}
    for _, m in segs[1:]:
        best = {c: max(((v+(.06 if p == c else .25*T.get((p, c), 0))+emit(c, m), path+[c])
                        for p, (v, path) in best.items()), key=lambda t: t[0]) for c in D}
    path = max(best.items(), key=lambda kv: kv[1][0]+(.6 if kv[0] == home else 0))[1][1]
    nm = lambda semi, q='': names[(major+semi) % 12]+q
    events = [[] for _ in systems]               # (x, tên)
    for j, ((n, m), c) in enumerate(zip(segs, path)):
        name = nm(*D[c][:2]); nxt = path[j+1] if j+1 < len(path) else None
        if gospel and c == 'V' and nxt == 'I': name = nm(5)+'/'+nm(7)            # át treo kiểu Gospel
        events[n].append((m[0][0], name))
        if gospel and nxt and nxt != c and len(m) >= 3:                          # hợp âm lướt
            lead = {'IV': ('I', 0, '7', 10), 'vi': (None, 4, '7', 8), 'ii': (None, 9, '7', 1), 'V': (None, 2, '7', 6)}.get(nxt)
            if lead and lead[0] in (None, c):
                x, p, _ = m[-1]; root = (major+lead[1]) % 12
                if p in (root, (root+4) % 12, (root+7) % 12, (root+10) % 12):
                    events[n].append((x, nm(lead[1], lead[2])))
        if gospel and j == len(path)-1 and c == 'I' and len(m) > 1 and not minor: # kết kiểu nhà thờ: IV - iv - I
            events[n][-1:] = [(m[0][0], nm(5)), (m[len(m)//2][0], nm(5, 'm')), (m[-1][0], name)]
    out = []
    for s, i, ev in zip(systems, info, events):
        if not ev: out.append(s); continue
        found = []
        for x, name in ev:
            if found and found[-1][4] == name: continue
            if 'img' in s: found.append([x-i[3]/2, x+i[3], 0, 1.6*i[3], name])
            else: found.append([x-2, x+14, i[2]-14, i[2]-4, name])
        if 'img' in s:
            pad = int(2*i[3]); im = Image.new('L', (s['img'].width, s['img'].height+pad), 255); im.paste(s['img'], (0, pad))
            out.append(dict(s, img=im, chords=found, auto=True, sp=i[3]))
        else: out.append(dict(s, t=min(s['t'], i[2]-15), chords=found, auto=True))
    return out, names[tonic]+('m' if minor else '')
