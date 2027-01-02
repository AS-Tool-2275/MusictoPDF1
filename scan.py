"""Ảnh / bản quét: tách dòng nhạc, OCR lời, giữ phần nhạc + hợp âm dạng ảnh."""
import re
import numpy as np, pytesseract
from PIL import Image, ImageFilter, ImageOps, ImageSequence
import core, spelling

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
                    lines = best_lines(crop.crop((0, int(top), W, crop.height)), lg)
                    for ws in lines.values():
                        if sum(any(c.isalpha() for c in w[0]) for w in ws) >= 2:
                            cut = min(cut, top+min(w[3] for w in ws)-4)
                            rows.append([(w, a, z, False) for w, a, z, _ in ws])
            sp = (su-st)/4
            found = read_chords(crop, st-top0+min(4, top0), sp) if lg else []
            systems.append({'chords': found, 'img': crop.crop((0, 0, W, int(cut))), 'rows': core.align.compact(rows)})
    return systems

CHORD = re.compile(r'^[A-G][b#]?(m|maj|sus|dim|aug|add)?[0-9]{0,2}(/[A-G][b#]?)?$')

def read_chords(crop, staff_top, sp):
    """OCR từng cụm chữ nằm hẳn phía trên khuông."""
    top = int(staff_top-.25*sp)
    if top < sp: return []
    ink = np.array(crop)[:top] < 170
    groups = []
    for x in np.where(ink.any(0))[0]:
        if groups and x-groups[-1][1] <= .9*sp: groups[-1][1] = x
        else: groups.append([x, x])
    out = []
    for a, z in groups:
        ys = np.where(ink[:, a:z+1].any(1))[0]
        a, z, t, b = int(a), int(z)+1, int(ys.min()), int(ys.max())+1
        if not .7*sp <= b-t <= 2.8*sp or z-a > 8*sp or a < .07*crop.width: continue   # bỏ vùng khóa nhạc
        cut = crop.crop((a, t, z, b))
        def tries():
            for high in (60, 40, 90):                # đọc ở vài cỡ: chữ nhỏ dễ hụt
                im = cut.resize((max(1, int(cut.width*high/cut.height)), high), Image.LANCZOS)
                im = ImageOps.expand(im, 24, 255)
                for psm in (7, 8, 10):
                    txt = pytesseract.image_to_string(im, lang='eng', config=f'--psm {psm} -c tessedit_char_whitelist=ABCDEFGabdijmsu#0123456789/')
                    yield txt.strip().replace(' ', '')
        name = next((n for n in tries() if CHORD.match(n)), None)
        if name and name[0] == 'E':                 # OCR hay đọc F thành E: E có nét đáy dài, F thì không
            m = np.array(cut) < 150; cols = np.where(m.any(0))[0]
            first = cols[cols < cols[0]+.7*m.shape[0]] if len(cols) else cols
            if len(first) and m[int(m.shape[0]*.82):, first].any(0).mean() < .8: name = 'F'+name[1:]
        if name: out.append([a, z, t, b, name])
    return out

def score(ws, conf):
    """Điểm một dòng đọc được: độ tin cậy, trừ tiếng không có trong tiếng Việt."""
    text = ' '.join(w[0] for w in ws)
    odd = len(spelling.suspects(text)) + sum(bool(re.search(r'[^\w.,;:!?"’\'…-]', w[0])) for w in ws)
    marks = sum(ord(c) > 127 for c in text)
    return sum(conf)/len(conf) - 16*odd + 60*marks/max(1, len(text))

def best_lines(part, lg):
    """Đọc ở vài cỡ ảnh, mỗi dòng lời lấy lần đọc điểm cao nhất."""
    found = []                                           # [tâm dọc, điểm, từ]
    for z in (1, 1.4, 2):
        im = part.resize((int(part.width*z), int(part.height*z)), Image.LANCZOS) if z != 1 else part
        d = pytesseract.image_to_data(im, lang=lg, config='--psm 6', output_type=pytesseract.Output.DICT)
        lines = {}
        for i, w in enumerate(d['text']):
            if w.strip() and float(d['conf'][i]) > (5 if len(w.strip()) > 2 else 20):
                key = (d['block_num'][i], d['par_num'][i], d['line_num'][i])
                lines.setdefault(key, []).append((w.strip(), int(d['left'][i]/z), int((d['left'][i]+d['width'][i])/z),
                                                  int(d['top'][i]/z), float(d['conf'][i]), d['height'][i]/z))
        for ws in lines.values():
            y = float(np.median([w[3]+w[5]/2 for w in ws])); sc = score(ws, [w[4] for w in ws])
            sc += 10*len(ws)                              # ưu tiên lần đọc không sót chữ
            words = [w[:4] for w in ws]
            old = next((f for f in found if abs(f[0]-y) < 14), None)
            if not old: found.append([y, sc, words])
            elif sc > old[1]: old[1:] = [sc, words]
    return {n: f[2] for n, f in enumerate(sorted(found))}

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
