"""Chia mỗi dòng nhạc làm hai tại vạch nhịp để chữ lớn vẫn vừa trang."""
import numpy as np
import core

def halve(systems):
    out = []
    for s in systems:
        if 'pdf' not in s or s['cut']: out.append(s); continue
        q = 4
        a = np.array(core.render(s['pdf'], q)[0].convert('L'))[int(s['t']*q):int(s['b']*q)] < 200
        staff = np.where(a.sum(1) > .5*(s['x1']-s['x0'])*q)[0]
        xs = np.where(a[staff.min():staff.max()+1].mean(0) > .9)[0]/q if len(staff) else []
        words = [w for r in s['rows'] for w in r]
        mid = np.median([(w[1]+w[2])/2 for w in words])
        bars = [x for x in xs if s['x0']+60 < x < s['x1']-60]
        if not bars: out.append(s); continue
        c = min(bars, key=lambda x: abs(x-mid)) + .8
        for right in (False, True):
            h = dict(s, rows=[[w for w in r if ((w[1]+w[2])/2 > c) == right] for r in s['rows']],
                     volta=[v for v in s['volta'] if (v[1] > c) == right])
            if right: h.update(x0=c, clef=(s['x0'], s['x0']+19))
            else: h.update(x1=c)
            out.append(h)
    return out
