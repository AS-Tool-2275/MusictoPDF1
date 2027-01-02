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

def fill(systems, key=None):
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
    # (bậc tính từ chủ âm trưởng, loại, độ ưu tiên)
    cand = [(0, '', .3), (7, '', .2), (5, '', .15), (9, 'm', .1), (2, 'm', 0), (4, 'm', -.1)]
    if minor: cand = [(9, 'm', .3), (2, 'm', .2), (4, '', .2), (0, '', .05), (5, '', .05), (7, '', 0)]
    out, prev, last = [], None, max(i for i, x in enumerate(info) if x and x[0])
    for n, (s, i) in enumerate(zip(systems, info)):
        if not i or not i[0]: out.append(s); continue
        notes, bars, top, _ = i; found = []
        img = 'img' in s
        x0, x1 = (0, s['img'].width) if img else (s['x0'], s['x1'])
        edges = [x0]+bars+[x1]
        cuts = []
        for a, b in zip(edges, edges[1:]):                      # ô nhịp nhiều nốt: xét từng nửa
            m = [x[0] for x in notes if a < x[0] <= b]
            cuts += [(a, m[len(m)//2]-1), (m[len(m)//2]-1, b)] if len(m) >= 5 else [(a, b)]
        for a, b in cuts:
            m = [x for x in notes if a < x[0] <= b]
            if b-a < (60 if img else 20) or not m: continue
            def score(c):
                root = (major+c[0]) % 12
                tri = {root, (root+(3 if c[1] else 4 if not (minor and c[0] == 4) else 4)) % 12, (root+7) % 12}
                w = [(2 if j == 0 else 1)*x[2] for j, x in enumerate(m)]
                return sum(v for v, x in zip(w, m) if pitch(x[1]) in tri)/sum(w)+c[2]*.5+(.03 if c == prev else 0)
            prev = max(cand, key=score)
            if n == last and b >= notes[-1][0]: prev = cand[0]
            name = names[(major+prev[0]) % 12]+prev[1]
            if not found or found[-1][4] != name:
                sp = i[3] if img else 0
                found.append([m[0][0]-sp/2, m[0][0]+sp, 0, 1.6*sp, name] if img else [m[0][0]-2, m[0][0]+14, top-14, top-4, name])
        if img:
            pad = int(2*i[3]); im = Image.new('L', (x1, s['img'].height+pad), 255); im.paste(s['img'], (0, pad))
            out.append(dict(s, img=im, chords=found, auto=True, sp=i[3]))
        else: out.append(dict(s, t=min(s['t'], top-15), chords=found, auto=True))
    return out, names[tonic]+('m' if minor else '')
