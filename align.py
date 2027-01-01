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

def warp(cols, pos, x0, x1, k, left, avail, prof, q, tol):
    """Trả về các lát (nguồn a, nguồn b, x ra, rộng ra) và hàm đổi tọa độ."""
    total = pos[1]; pos = [left+(p-left)*avail/total for p in pos[0]]   # canh đều cả dòng
    n = max(1, int(.25*tol*q))                                # chừa lề quanh nốt, hợp âm
    for pct in (15, 30, 45, 60):                              # nới ngưỡng nếu dòng kẻ dày, chồng nét
        clear = np.min([np.roll(prof <= np.percentile(prof, pct)+q/2, d) for d in range(-n, n+1)], axis=0)
        if clear.mean() > .2: break
    free = np.where(clear)[0]/q
    def quiet(lo, hi):
        cand = free[(free > lo) & (free < hi)]
        return cand[len(cand)//2] if len(cand) else None
    xs = [c[0] for c in cols]; cuts = []; prev_x, prev_p, carry = x0, left, 0
    for x, p in zip(xs+[x1], pos+[left+avail]):
        e = max(0, (p-prev_p)-(x-prev_x)*k)+carry
        c = quiet(max(prev_x, x-4*tol), x-1)
        if c is None: carry = e                              # không có chỗ trống: dồn sang khoảng sau
        else: cuts.append((c, e)); carry = 0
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
