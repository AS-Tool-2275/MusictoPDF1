"""Ảnh / bản quét: tách dòng nhạc, OCR lời, giữ phần nhạc + hợp âm dạng ảnh."""
import numpy as np, pytesseract
from PIL import Image, ImageSequence
import core

def lang():
    try: return 'vie' if 'vie' in pytesseract.get_languages() else 'eng'
    except Exception: return None

def analyze(pages):
    systems, lg = [], lang()
    for page in pages:
        g = page.convert('L')
        if g.width != 1800: g = g.resize((1800, round(g.height*1800/g.width)), Image.LANCZOS)
        ink = np.array(g) < 170
        lines_y = np.where(ink.sum(1) > .5*1800)[0]
        staffs = []
        for y in lines_y:
            if staffs and y-staffs[-1][-1] < 40: staffs[-1].append(y)
            else: staffs.append([y])
        staffs = [(q[0], q[-1]) for q in staffs if q[-1]-q[0] > 20]
        if not staffs: continue
        xs = np.where(ink[[y for y in lines_y]].any(0))[0]
        xa, xb = max(0, xs.min()-30), min(1800, xs.max()+30)
        seg = []                                   # các đoạn hàng có mực
        for y in np.where(ink[:, xa:xb].any(1))[0]:
            if seg and y-seg[-1][1] <= 2: seg[-1][1] = y
            else: seg.append([y, y])
        starts = [min([a for a, z in seg if z >= t-2.6*(u-t)/4 and a <= t] or [t]) for t, u in staffs]
        for j, (st, su) in enumerate(staffs):
            top0 = starts[j]; end = su
            if j+1 < len(staffs): end = starts[j+1]-2
            else:
                for a, z in seg:
                    if a <= end+3*(su-st)/4: end = max(end, z)
            crop = g.crop((int(xa), int(max(0, top0-4)), int(xb), int(end+4))); W = crop.width
            cut, rows = crop.height, []
            below = [a for a, z in seg if su < a <= end]
            if lg:
                top = (below[0]-top0+2) if below else su-top0+2*(su-st)//4+4
                if crop.height-top > 20:
                    part = crop.crop((0, int(top), W, crop.height))
                    part = part.resize((part.width*2, part.height*2), Image.LANCZOS)   # phóng 2 lần để giữ dấu
                    d = pytesseract.image_to_data(part, lang=lg,
                                                  config='--psm 6', output_type=pytesseract.Output.DICT)
                    for key_ in ('left', 'top', 'width'): d[key_] = [int(v)//2 for v in d[key_]]
                    lines = {}
                    for i, w in enumerate(d['text']):
                        if w.strip() and float(d['conf'][i]) > 20:
                            key = (d['block_num'][i], d['par_num'][i], d['line_num'][i])
                            lines.setdefault(key, []).append((w.strip(), d['left'][i], d['left'][i]+d['width'][i], d['top'][i]))
                    for ws in lines.values():
                        if sum(any(c.isalpha() for c in w[0]) for w in ws) >= 2:
                            cut = min(cut, top+min(w[3] for w in ws)-4)
                            rows.append([(w, a, z, False) for w, a, z, _ in ws])
            systems.append({'img': crop.crop((0, 0, W, int(cut))), 'rows': core.align.compact(rows)})
    return systems

def retext(row, text):
    """Áp lời đã sửa vào vị trí cũ; khác số từ thì chia đều theo độ dài."""
    words = text.split()
    if not words or not row: return []
    if len(words) == len(row): return [(w, *r[1:]) for w, r in zip(words, row)]
    a, z = row[0][1], row[-1][2]; unit = (z-a)/(sum(map(len, words))+len(words)-1)
    out = []
    for w in words:
        out.append((w, a, a+len(w)*unit, row[0][3])); a += (len(w)+1)*unit
    return out
