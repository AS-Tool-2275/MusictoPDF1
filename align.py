"""Cột âm tiết dùng chung cho mọi dòng lời; giãn khoảng trống giữa các nốt cho vừa chữ."""
import numpy as np

def columns(rows, tol):
    cols = []
    for cx, r, w in sorted(((w[1]+w[2])/2, r, w) for r, row in enumerate(rows) for w in row):
        if cols and cx-cols[-1][0] < tol and r not in cols[-1][1]: cols[-1][1][r] = w
        else: cols.append((cx, {r: w}))
    return cols

def solve(cols, x0, x1, k, left, size, width):
    pos, last = [], {}
    for i, (cx, words) in enumerate(cols):
        p = pos[-1]+(cx-cols[i-1][0])*k if i else left+(cx-x0)*k
        for r, w in words.items():
            half = width(w, size)/2
            p = max(p, pos[last[r][0]]+last[r][1]+half+.22*size if r in last else left+half)
        pos.append(p)
        for r, w in words.items(): last[r] = (i, width(w, size)/2)
    total = max([pos[-1]+(x1-cols[-1][0])*k]+[pos[i]+h for i, h in last.values()])-left
    return pos, total

def profile(mask, run):
    """Mực theo cột, bỏ các nét ngang dài (dòng kẻ, ngoặc ô kết)."""
    L = max(2, int(run))
    if mask.shape[1] <= L: return mask.sum(0)
    z = np.zeros((len(mask), 1), int)
    cs = np.hstack([z, mask.cumsum(1)])
    start = (cs[:, L:]-cs[:, :-L]) == L                      # nơi bắt đầu một đoạn đặc dài L
    c2 = np.hstack([z, start.cumsum(1)])
    n = mask.shape[1]; i = np.arange(n)
    long = (c2[:, np.minimum(i+1, start.shape[1])]-c2[:, np.clip(i-L+1, 0, start.shape[1])]) > 0
    return (mask & ~long).sum(0)

def warp(cols, pos, x0, x1, k, left, avail, prof, q, tol):
    """Trả về các lát (nguồn a, nguồn b, x ra, rộng ra) và hàm đổi tọa độ."""
    total = pos[1]; pos = [left+(p-left)*avail/total for p in pos[0]]   # canh đều cả dòng
    n = max(1, int(.25*tol*q))                                # chừa lề quanh nốt, hợp âm
    for pct in (15, 30, 45, 60):                              # nới ngưỡng nếu dòng kẻ dày, chồng nét
        clear = np.min([np.roll(prof <= np.percentile(prof, pct)+q/2, d) for d in range(-n, n+1)], axis=0)
        if clear.mean() > .2: break
    free = np.where(clear)[0]/q
    beam = (prof >= q) & (prof <= 7*q)                        # cột chỉ có thanh nối nghiêng
    edge = np.flatnonzero(np.diff(np.r_[0, beam.view(np.int8), 0]))
    slope = [x for a, b in zip(edge[::2], edge[1::2]) if b-a > 9*q for x in range(int(a+2*q), int(b-2*q), max(1, int(q//2)))]
    slope = np.array(slope)/q
    def quiet(lo, hi):
        tilted = slope[(slope > lo) & (slope < hi)] if len(slope) else []
        if len(tilted) > 3: return list(tilted)               # chia nhỏ phần giãn để thanh nối vẫn thẳng
        cand = free[(free > lo) & (free < hi)]
        return [cand[len(cand)//2]] if len(cand) else None
    xs = [c[0] for c in cols]; cuts = []; prev_x, prev_p, carry = x0, left, 0
    for x, p in zip(xs+[x1], pos+[left+avail]):
        e = max(0, (p-prev_p)-(x-prev_x)*k)+carry
        c = quiet(max(prev_x, x-4*tol), x-1)
        if c is None: carry = e                              # không có chỗ trống: dồn sang khoảng sau
        else: cuts += [(v, e/len(c)) for v in c]; carry = 0
        prev_x, prev_p = x, p
    parts, out, a = [], left, x0
    for c, e in cuts:
        c = max(c, a)
        parts.append((a, c, out, (c-a)*k)); out += (c-a)*k
        if e > .01: parts.append((c, c+1/q, out, e)); out += e
        a = c
    parts.append((a, x1, out, (x1-a)*k))
    f = lambda x: left+(x-x0)*k+sum(e for c, e in cuts if c < x)
    return parts, f, pos

def compact(rows):
    """Bỏ dòng chỉ có dấu câu; ghép phần cuối phiên khúc và điệp khúc (không đè nhau theo ngang) ngang hàng từ trên xuống."""
    rows = [r for r in rows if any(ch.isalnum() for w in r for ch in w[0])]
    for cut in sorted({r[0][1] for r in rows}):
        left = [r for r in rows if max(w[2] for w in r) <= cut]
        right = [r for r in rows if r[0][1] >= cut-1]
        if left and right and len(left)+len(right) == len(rows):
            return [(left[i] if i < len(left) else [])+(right[i] if i < len(right) else []) for i in range(max(len(left), len(right)))]
    return rows

def slot_text(rows, tol):
    """Mỗi nốt là một ô; '_' là nốt không có chữ ở dòng đó."""
    cols = columns(rows, tol)
    return [' '.join(c[1][j][0] if j in c[1] else '_' for c in cols) for j in range(len(rows))], cols

def from_slots(j, text, cols):
    t = text.split()
    if len(t) != len(cols): return None
    return [(w, x-.1, x+.1, c[j][3] if j in c else False) for w, (x, c) in zip(t, cols) if w != '_']

def apply_table(systems, info, table):
    """Dựng lại dòng lời theo bảng đã sửa: cho phép xóa, thêm, để trống, đổi thứ tự."""
    orig = {f'{i}.{j}': systems[i]['rows'][j] for i in range(len(systems)) for j in range(len(info[i][0]))}
    new, warns = [[] for _ in systems], []
    for n, row in enumerate(table):
        sn, ln = row.get('Dòng nhạc'), row.get('Dòng lời')
        text = (row.get('Lời (sửa tại đây)') or '').strip()
        if sn is None or not 1 <= int(sn) <= len(systems):
            if text or sn is not None: warns.append(f'Dòng mới "{text[:20]}": hãy nhập số Dòng nhạc từ 1 đến {len(systems)}.')
            continue
        i = int(sn)-1; s = systems[i]; old_id = row.get('_id'); cols = info[i][1]
        if old_id in orig:
            a, j = map(int, old_id.split('.'))
            if a == i and text == info[a][0][j]:                 # không đổi: giữ nguyên vị trí gốc
                new[i].append((ln if ln is not None else 1e9, n, orig[old_id])); continue
        t = text.split()
        italic = any(w[3] for r in s['rows'] for w in r)
        if cols and len(t) <= len(cols):
            words = [(w, x-.1, x+.1, c[min(c)][3]) for w, (x, c) in zip(t, cols) if w != '_']
        else:                                                    # nhiều chữ hơn số nốt: chia đều
            t = [w for w in t if w != '_']
            a, z = (0, s['img'].width) if 'img' in s else (s['x0'], s['x1'])
            step = (z-a)/max(1, len(t))
            words = [(w, a+m*step, a+(m+1)*step, italic) for m, w in enumerate(t)]
            warns.append(f'Dòng nhạc {i+1}: số chữ nhiều hơn số nốt, app chia đều vị trí.')
        new[i].append((ln if ln is not None else 1e9, n, words))
    return [dict(s, rows=[r for *_, r in sorted(new[i], key=lambda x: x[:2])]) for i, s in enumerate(systems)], warns
