"""Tự điền hợp âm: đọc cao độ nốt trên khuông khóa Sol, mỗi ô nhịp chọn một hợp âm trong giọng."""
import numpy as np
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

def fill(systems):
    info = [read(s) if 'pdf' in s else None for s in systems]
    sig = next((i[3] for i in info if i and i[3]), [])
    flats = sig.count('b'); sharps = sig.count('#')
    alter = {d: -1 for d in [6, 2, 5, 1, 4, 0, 3][:flats]} | {d: 1 for d in [3, 0, 4, 1, 5, 2, 6][:sharps]}
    major = (7*sharps-7*flats) % 12
    pitch = lambda d: (STEP[d]+alter.get(d, 0)) % 12
    allnotes = [n for i in info if i for n in i[0]]
    if not allnotes: return systems, None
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
        edges = [s['x0']]+bars+[s['x1']]
        cuts = []
        for a, b in zip(edges, edges[1:]):                      # ô nhịp nhiều nốt: xét từng nửa
            m = [x[0] for x in notes if a < x[0] <= b]
            cuts += [(a, m[len(m)//2]-1), (m[len(m)//2]-1, b)] if len(m) >= 5 else [(a, b)]
        for a, b in cuts:
            m = [x for x in notes if a < x[0] <= b]
            if b-a < 20 or not m: continue
            def score(c):
                root = (major+c[0]) % 12
                tri = {root, (root+(3 if c[1] else 4 if not (minor and c[0] == 4) else 4)) % 12, (root+7) % 12}
                w = [(2 if j == 0 else 1)*x[2] for j, x in enumerate(m)]
                return sum(v for v, x in zip(w, m) if pitch(x[1]) in tri)/sum(w)+c[2]*.5+(.03 if c == prev else 0)
            prev = max(cand, key=score)
            if n == last and b >= notes[-1][0]: prev = cand[0]
            name = names[(major+prev[0]) % 12]+prev[1]
            if not found or found[-1][4] != name:
                found.append([m[0][0]-2, m[0][0]+14, top-14, top-4, name])
        out.append(dict(s, t=min(s['t'], top-15), chords=found, auto=True))
    return out, names[tonic]+('m' if minor else '')
