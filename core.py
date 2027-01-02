import io, re, numpy as np, pdfplumber, pikepdf, pypdfium2 as pdfium
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from vni import uni
import align, chords, encoding

def _font(n):
    here = Path(__file__).parent
    style = 'Bold' if n == 'B' else 'BoldOblique'
    for p in (here/'fonts'/f'{n}.ttf', here/f'{n}.ttf',
              Path(f'/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-{style}.ttf')):
        if p.is_file(): return str(p)
    raise RuntimeError(f'Thiếu font: hãy tải file fonts/{n}.ttf lên repo GitHub.')

for n in 'BI': pdfmetrics.registerFont(TTFont(n, _font(n)))
sw = pdfmetrics.stringWidth
W, H, M = 1152, 648, 18
MUSIC = re.compile('Anastasia|Maestro|Petrucci|Opus|Bravura|Leland|MScore|Sonata|Jazz', re.I)
CHORD = re.compile(r'^([A-G][#b♯♭]?(m|maj|min|sus|dim|aug|add)?\d*(/[A-G][#b♯♭]?)?|\d)$')

ENC = {}
VNIF = set()   # font dùng mã VNI, nhận theo nội dung khi tên font không ghi VNI

def sniff(pages):
    """Trả về (font nhạc, font VNI) dựa trên tên và nội dung."""
    text = {}
    for p in pages:
        for c in p.chars: text.setdefault(c['fontname'], []).append(c['text'])
    music, vni_ = set(), set()
    for f, t in text.items():
        t = ''.join(t)
        if MUSIC.search(f) or sum(ch in 'ˆ«»œ˙£=&_' for ch in t)/len(t) > .4: music.add(f)
        elif 'VNI' in f or (not any(ord(ch) >= 0x1EA0 or ch in 'ưĂăƯ' for ch in t)
                            and len(re.findall('[aeouyAEOUY][øùûõïâêëåäáàé]|[ñÑöÖ]', t)) > .04*len(t)):
            vni_.add(f)
    return music, vni_

def bands(img, scale, gap=5, minh=18):
    ink = np.array(img.convert('L')) < 160
    out = []
    for y in np.where(ink.any(1))[0]:
        if out and y-out[-1][1] <= gap*scale: out[-1][1] = y
        else: out.append([y, y])
    res = []
    for a, b in out:
        if b-a >= minh*scale:
            x = np.where(ink[a:b+1].any(0))[0]
            res.append((a/scale, (b+1)/scale, x.min()/scale, (x.max()+1)/scale))
    return res

def render(data, scale=2):
    return [p.render(scale=scale).to_pil() for p in pdfium.PdfDocument(data)]

def words_of(page, keep):
    lines = []
    for c in sorted((c for c in page.chars if keep(c)), key=lambda c: (c['bottom'], c['x0'])):
        if lines and c['bottom']-lines[-1][0]['bottom'] < 3: lines[-1].append(c)
        else: lines.append([c])
    for l in lines:
        ws, cur = [], []
        for c in sorted(l, key=lambda c: c['x0']):
            if cur and (c['text'].isspace() or c['x0']-cur[-1]['x1'] > 1.8): ws.append(cur); cur = []
            if not c['text'].isspace(): cur.append(c)
        if cur: ws.append(cur)
        out = []
        for w in ws:
            t = ''.join(c['text'] for c in w); f = w[0]['fontname']
            out.append((encoding.decode(t, ENC.get(f, 'uni'), f), w[0]['x0'], w[-1]['x1'], 'Italic' in f))
        if out: yield l[0]['top'], l[0]['bottom'], out

def analyze(data, enc=None):
    """Return (systems, header lines). Vector systems carry a source page; scans carry an image."""
    systems, header = [], []
    src = pikepdf.open(io.BytesIO(data))
    with pdfplumber.open(io.BytesIO(data)) as pl:
        music, vni_ = sniff(pl.pages)
        ENC.clear()
        for f in {c['fontname'] for p in pl.pages for c in p.chars}-music:
            ENC[f] = enc or encoding.detect(f, ''.join(c['text'] for p in pl.pages for c in p.chars if c['fontname'] == f))
        vector = bool(music)
        if not vector: return [], []
        for n, page in enumerate(pl.pages):
            fonts = {c['fontname'] for c in page.chars if c['fontname'] not in music}
            chordf = set()
            for f in fonts:
                toks = [w[0] for _, _, ws in words_of(page, lambda c: c['fontname'] == f) for w in ws]
                if toks and sum(bool(CHORD.match(x)) for x in toks)/len(toks) > .6: chordf.add(f)
            pg = src.pages[n]; names = {k: str(v.BaseFont)[1:] for k, v in pg.Resources.Font.items()}
            font, keep, stack = '', [], []
            for ins in pikepdf.parse_content_stream(pg):
                op = str(ins.operator)
                if op == 'q': stack.append(font)
                if op == 'Q' and stack: font = stack.pop()     # Q khôi phục cả font đang dùng
                if op == 'Tf': font = names.get(str(ins.operands[0]), '')
                if op in ('Tj', 'TJ', "'", '"') and not (font in music or font in chordf): continue
                if op == 'w' and float(ins.operands[0]) < 3:
                    ins = pikepdf.ContentStreamInstruction([float(ins.operands[0])*1.7], ins.operator)
                if op in ('rg', 'g', 'k', 'sc', 'scn', 'RG', 'G', 'K', 'SC', 'SCN'):      # đổi mọi màu sang đen, giữ nền trắng
                    v = [float(x) for x in ins.operands if not isinstance(x, pikepdf.Name)]
                    white = v and (max(v) < .02 if op in 'kK' else min(v) > .98)
                    if not white:
                        ins = pikepdf.ContentStreamInstruction([0], pikepdf.Operator('G' if op.isupper() else 'g'))
                keep.append(ins)
            pg.Contents = src.make_stream(pikepdf.unparse_content_stream(keep))
            buf = io.BytesIO(); one = pikepdf.new(); one.pages.append(pg); one.save(buf)
            found = bands(render(buf.getvalue())[0], 2)
            lines = list(words_of(page, lambda c: c['fontname'] not in music and c['fontname'] not in chordf))
            if found and n == 0: header += [' '.join(w[0] for w in ws) for t, b, ws in lines if b < found[0][0]]
            ch = []                                        # hợp âm: gom ký tự theo vị trí ngang
            for c in sorted((c for c in page.chars if c['fontname'] in chordf), key=lambda c: c['x0']):
                g = next((g for g in ch if -2 < c['x0']-g[1] < 2 and abs(c['top']-g[2]) < 8), None)
                if g: g[1] = c['x1']; g[2] = min(g[2], c['top']); g[3] = max(g[3], c['bottom']); g[4] += c['text']
                else: ch.append([c['x0'], c['x1'], c['top'], c['bottom'], c['text']])
            for g in ch:                                   # dấu giáng/thăng vẽ bằng font nhạc
                for c in page.chars:
                    if c['fontname'] in music and c['text'] in 'b#679' and -1 < c['x0']-g[1] < 3 and abs(c['bottom']-g[3]) < 12:
                        g[1] = c['x1']; g[4] = g[4][0]+c['text']+g[4][1:] if c['text'] in 'b#' else g[4]+c['text']
            for g in [g for g in ch if g[4].isdigit()]:   # số mũ đứng riêng: gộp vào hợp âm bên trái
                p_ = next((p for p in ch if p is not g and not p[4].isdigit() and -3 < g[0]-p[1] < 7 and abs(g[2]-p[2]) < 14), None)
                if p_: p_[1] = max(p_[1], g[1]); p_[4] += g[4]; ch.remove(g)
            for i, (t, b, x0, x1) in enumerate(found):
                nxt = found[i+1][0] if i+1 < len(found) else float(page.height)
                rows, volta, inner = [], [], []
                for top, bot, ws in lines:
                    nums = all(re.match(r'^\d\.$', w[0]) for w in ws)
                    if nums and t-3 < bot < b: volta += [(w[0], w[1], bot) for w in ws]
                    elif t+8 < (top+bot)/2 < b-8 and sum(any(ch.isalpha() for ch in w[0]) for w in ws) >= 1: rows.append(ws); inner.append((top, bot))  # khóa đôi: lời giữa hai khuông
                    elif b-3 < (top+bot)/2 < nxt and not nums: rows.append(ws)
                systems.append({'notes': [(c['x0'], float(page.height)-c['matrix'][5], c['text']) for c in page.chars if c['fontname'] in music and t-15 < float(page.height)-c['matrix'][5] < b+15], 'chords': [g for g in ch if t-4 < (g[2]+g[3])/2 < b], 'pdf': buf.getvalue(), 't': t-2, 'b': b+1, 'x0': x0, 'x1': x1,
                                'ph': float(page.height), 'rows': rows, 'volta': volta,
                                'cut': (min(a for a, _ in inner)+.5, max(z for _, z in inner)+2.5) if inner else None})
    if sum(bool(s['rows']) for s in systems) < len(systems)/2: return [], []   # không lấy được lời: xử lý như bản quét, tránh mất chữ
    for s in systems: s['rows'] = align.compact(s['rows'])
    return systems, header

def sections(systems, per):
    """per=0 keeps all verses stacked; otherwise one section per verse, then the refrain."""
    most = max((len(s['rows']) for s in systems), default=0)
    if not per or most <= per: return [[(s, s['rows']) for s in systems]]
    verses = -(-most//per)
    last = max(i for i, s in enumerate(systems) if len(s['rows']) == most)
    out = []
    for v in range(verses):
        out.append([(s, s['rows'][v*per:(v+1)*per] or s['rows'][:per]) for s in systems[:last+1]])
        tail = []
        for s in systems[last+1:]:
            r = s['rows']
            if len(r) == verses and verses > 1:
                cut = max((w[2] for row in r[1:] for w in row), default=0)
                r = [r[v] + ([w for w in r[0] if w[1] > cut] if v else [])]
            tail.append((s, r))
        if tail: out.append(tail)
    return out

def build(systems, title, sub, author, per=0, maxsize=36, blue=True, music=1.0, chord='Giữ nguyên', show_chords=True):
    """maxsize: cỡ chữ lời (pt). music: cỡ nốt, 1.0 = lớn nhất; khoảng cách nốt tự giãn theo lời."""
    vec = [s for s in systems if 'pdf' in s]
    X0 = min(s['x0'] for s in vec) if vec else 0
    X1 = max(s['x1'] for s in vec) if vec else max(s['img'].width for s in systems)
    avail = W-2*M
    k = avail/(X1-X0)*music
    tol = .016*(X1-X0)
    font = lambda w: 'I' if w[3] else 'B'
    width = lambda w, size: sw(w[0], font(w), size)
    cols = [align.columns(s['rows'], tol) for s in systems]
    size = float(maxsize)
    ends = lambda s: (s['x0'], s['x1']) if 'pdf' in s else (X0, X1)
    lead = lambda s: (s['clef'][1]-s['clef'][0])*k if s.get('clef') else 0     # chỗ cho khóa nhạc lặp lại
    while True:
        sol = [align.solve(c, *ends(s), k, M+lead(s), size, width) if c else None for c, s in zip(cols, systems)]
        worst = max([x[1]+lead(s) for x, s in zip(sol, systems) if x] or [0])
        tall = any(((s['img'].height if 'img' in s else s['b']-s['t']-((s['cut'][1]-s['cut'][0]) if s['cut'] else 0))*k
                    + len(s['rows'])*size*1.05) > H-66 for s in systems)
        if (worst <= avail and not tall) or size <= 12: break
        size -= .5
    lh = size*1.05
    profs, staffs = {}, {}
    key = chords.key_of([g[4] for s in systems for g in s.get('chords', [])])
    def layout(i):
        s = systems[i]
        if 'img' in s:
            q = 1.0; mask = np.array(s['img']) < 170
        else:
            q = 4.0
            if id(s['pdf']) not in profs: profs[id(s['pdf'])] = np.array(render(s['pdf'], q)[0].convert('L')) < 200
            mask = profs[id(s['pdf'])][int(s['t']*q):int(s['b']*q)].copy()
        x0_, x1_ = ends(s)
        yy_ = np.where(mask[:, int(x0_*q):int(x1_*q)].mean(1) > .45)[0]        # dòng kẻ khuông
        lines = [g for g in np.split(yy_, np.where(np.diff(yy_) > 1)[0]+1) if len(g)] if len(yy_) else []
        staffs[i] = [((g.mean()+.5)/q+(0 if 'img' in s else s['t']), min(len(g)/q, .8 if 'img' not in s else 3)) for g in lines]
        for g in lines: mask[max(0, g[0]-1):g[-1]+2] = False
        prof = align.profile(mask, 1.5*tol if 'img' in s else 14*q)
        if not cols[i]:
            return [(X0, X1, M+(avail-(X1-X0)*k)/2, (X1-X0)*k)], lambda x: M+(x-X0)*k, []
        parts, f, pos = align.warp(cols[i], sol[i], *ends(s), k, M+lead(s), avail-lead(s), prof, q, tol)
        if s.get('clef'): parts = [(*s['clef'], M, lead(s))]+parts
        return parts, f, pos
    index = {id(s): i for i, s in enumerate(systems)}
    def height(s, rows):
        if 'img' in s: return s['img'].height*k+len(rows)*lh+2
        c0, c1 = s['cut'] or (0, 0)
        return (s['b']-s['t']-(c1-c0))*k+len(rows)*lh+(6 if s['cut'] else 2)
    pages = []
    for sec in sections(systems, per):
        cur, used = [], (60 if not pages else 0)
        for s, rows in sec:
            h = height(s, rows)
            if cur and used+h > H-6: pages.append(cur); cur, used = [], 0
            cur.append((s, rows, h)); used += h
        if cur: pages.append(cur)
    all_it = all(w[3] for s in systems for r in s['rows'] for w in r)
    text = io.BytesIO(); c = canvas.Canvas(text, pagesize=(W, H)); placed = []
    for n, items in enumerate(pages):
        head = 60 if n == 0 else 0
        total = head+sum(i[2] for i in items)
        gap = max(0, min(40, (H-6-total)/max(1, len(items))))
        y = H-6; put = []                       # căn từ trên xuống
        if head:
            c.setFont('B', 34); c.drawCentredString(W/2, y-30, title)
            c.setFont('I', 17); c.drawCentredString(W/2, y-50, sub)
            c.setFont('B', 17); c.drawRightString(W-M, y-30, author); y -= head
        for s, rows, h in items:
            i = index[id(s)]; parts, f, pos = layout(i)
            at = {id(w): p for (_, m), p in zip(cols[i], pos) for w in m.values()}
            if 'img' in s:
                im = s['img']; ih = im.height*k
                for a, b, x, w in parts:
                    a, b = int(a), max(int(round(b)), int(a)+1)
                    if w > 0: c.drawImage(ImageReader(im.crop((a, 0, min(b, im.width), im.height))), x, y-ih, w+.15, ih)
                for ys, th in staffs[i]:
                    c.setLineWidth(th*k); c.line(parts[0][2], y-ys*k, parts[-1][2]+parts[-1][3], y-ys*k)
                if not s.get('auto') and (not show_chords or chord != 'Giữ nguyên'):
                    for a0, a1, tp, bt, nm in s.get('chords', []):
                        new = chords.restyle(nm, key, chord)
                        fs = max(14, float(np.median([g[3]-g[2] for x in systems for g in x.get('chords', [])]))*k*1.25); cx = f(a0)   # một cỡ chung
                        c.setFillGray(1); c.rect(cx-3, y-bt*k-2, max((a1-a0)*k, sw(new, 'B', fs) if show_chords else 0)+6, (bt-tp)*k+5, stroke=0, fill=1)
                        if show_chords: c.setFillGray(0); c.setFont('B', fs); c.drawString(cx, y-bt*k, new)
                if s.get('auto') and show_chords:
                    fs = max(16, 1.7*s['sp']*k); c.setFillGray(0); c.setFont('B', fs)
                    for a0, _, _, _, nm in s['chords']:
                        c.drawString(f(a0), y-fs*.9, chords.restyle(nm, key, chord))
                yy = y-ih-size*.9
            else:
                c0, c1 = s['cut'] or (s['b'], s['b'])
                low = y-(c0-s['t'])*k-len(rows)*lh-4
                put.append((s, y, s['t'], c0, parts))
                if s['cut']: put.append((s, low, c1, s['b'], parts))
                c.setStrokeGray(0)                      # vẽ lại dòng kẻ liền mạch qua chỗ giãn
                for top, a, z in [(y, s['t'], c0)]+([(low, c1, s['b'])] if s['cut'] else []):
                    for ys, th in staffs[i]:
                        if a <= ys <= z:
                            c.setLineWidth(th*k); c.line(parts[0][2], top-(ys-a)*k, parts[-1][2]+parts[-1][3], top-(ys-a)*k)
                if not show_chords or chord != 'Giữ nguyên' or s.get('auto'):
                    for a0, a1, tp, bt, nm in s['chords']:
                        cx, base = f(a0), y-(bt-s['t'])*k
                        c.setFillGray(1)
                        if not s.get('auto'): c.rect(cx-1.5, base-1, max((a1-a0)*k, sw(chords.restyle(nm, key, chord), 'B', max(12, (bt-tp)*k*.95)) if show_chords else 0)+3, (bt-tp)*k+2+3*k, stroke=0, fill=1)
                        if show_chords:
                            c.setFillGray(0); c.setFont('B', max(12, (bt-tp)*k*.95))
                            c.drawString(cx, base+(bt-tp)*k*.18, chords.restyle(nm, key, chord).replace('♭', 'b'))
                c.setFillGray(0); c.setFont('B', 20*music)
                for t, x, bot in s['volta']:
                    c.drawString(f(x), (low-(bot-3-c1)*k) if s['cut'] and bot > c1 else y-(bot-3-s['t'])*k, t)
                yy = y-(c0-s['t'])*k-size*.85
            for j, row in enumerate(rows):
                for wd in row:
                    c.setFillColorRGB(0, 0, .62 if blue and (j % 2 or (wd[3] and not all_it)) else 0)
                    c.setFont(font(wd), size)
                    p = at.get(id(wd), f((wd[1]+wd[2])/2))
                    c.drawCentredString(p, yy, wd[0])
                yy -= lh
            y -= h+gap
        placed.append(put); c.showPage()
    c.save()
    out = pikepdf.open(io.BytesIO(text.getvalue())); forms = {}; keepalive = []
    for page, put in zip(out.pages, placed):
        cmd = []
        for s, y, a, z, parts in put:
            key = id(s['pdf'])
            if key not in forms:
                m = pikepdf.open(io.BytesIO(s['pdf'])); keepalive.append(m)
                forms[key] = out.copy_foreign(m.pages[0].as_form_xobject())
            name = page.add_resource(forms[key], pikepdf.Name.XObject)
            for sa, sb, x, w in parts:
                if sb-sa < .01 or w <= 0: continue
                sx = w/(sb-sa)
                cmd.append(f"q {x:.2f} {y-(z-a)*k:.2f} {w+.12:.2f} {(z-a)*k:.2f} re W n {sx:.5f} 0 0 {k:.5f} "
                           f"{x-sa*sx:.2f} {y-(s['ph']-a)*k:.2f} cm {name} Do Q\n")
        if cmd: page.contents_add(''.join(cmd).encode(), prepend=True)
    res = io.BytesIO(); out.save(res)
    return res.getvalue(), size
