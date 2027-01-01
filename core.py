import io, re, numpy as np, pdfplumber, pikepdf, pypdfium2 as pdfium
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from vni import uni
import align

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
            out.append((uni(t) if 'VNI' in f else t, w[0]['x0'], w[-1]['x1'], 'Italic' in f))
        if out: yield l[0]['top'], l[0]['bottom'], out

def analyze(data):
    """Return (systems, header lines). Vector systems carry a source page; scans carry an image."""
    systems, header = [], []
    src = pikepdf.open(io.BytesIO(data))
    with pdfplumber.open(io.BytesIO(data)) as pl:
        vector = any(MUSIC.search(c['fontname']) for p in pl.pages for c in p.chars)
        if not vector: return [], []
        for n, page in enumerate(pl.pages):
            fonts = {c['fontname'] for c in page.chars if not MUSIC.search(c['fontname'])}
            chordf = set()
            for f in fonts:
                toks = [w[0] for _, _, ws in words_of(page, lambda c: c['fontname'] == f) for w in ws]
                if toks and sum(bool(CHORD.match(x)) for x in toks)/len(toks) > .6: chordf.add(f)
            pg = src.pages[n]; names = {k: str(v.BaseFont)[1:] for k, v in pg.Resources.Font.items()}
            font, keep = '', []
            for ins in pikepdf.parse_content_stream(pg):
                op = str(ins.operator)
                if op == 'Tf': font = names.get(str(ins.operands[0]), '')
                if op in ('Tj', 'TJ', "'", '"') and not (MUSIC.search(font) or font in chordf): continue
                if op == 'w' and float(ins.operands[0]) < 3:
                    ins = pikepdf.ContentStreamInstruction([float(ins.operands[0])*1.7], ins.operator)
                keep.append(ins)
            pg.Contents = src.make_stream(pikepdf.unparse_content_stream(keep))
            buf = io.BytesIO(); one = pikepdf.new(); one.pages.append(pg); one.save(buf)
            found = bands(render(buf.getvalue())[0], 2)
            lines = list(words_of(page, lambda c: not MUSIC.search(c['fontname']) and c['fontname'] not in chordf))
            if found and n == 0: header += [' '.join(w[0] for w in ws) for t, b, ws in lines if b < found[0][0]]
            for i, (t, b, x0, x1) in enumerate(found):
                nxt = found[i+1][0] if i+1 < len(found) else float(page.height)
                rows, volta, inner = [], [], []
                for top, bot, ws in lines:
                    nums = all(re.match(r'^\d\.$', w[0]) for w in ws)
                    if nums and t-3 < bot < b: volta += [(w[0], w[1], bot) for w in ws]
                    elif t+8 < (top+bot)/2 < b-8 and sum(any(ch.isalpha() for ch in w[0]) for w in ws) >= 1: rows.append(ws); inner.append((top, bot))  # khóa đôi: lời giữa hai khuông
                    elif b-3 < (top+bot)/2 < nxt and not nums: rows.append(ws)
                systems.append({'pdf': buf.getvalue(), 't': t-2, 'b': b+1, 'x0': x0, 'x1': x1,
                                'ph': float(page.height), 'rows': rows, 'volta': volta,
                                'cut': (min(a for a, _ in inner)+.5, max(z for _, z in inner)+2.5) if inner else None})
    if sum(bool(s['rows']) for s in systems) < len(systems)/2: return [], []   # không lấy được lời: xử lý như bản quét, tránh mất chữ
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
                cut = max(w[2] for row in r[1:] for w in row)
                r = [r[v] + ([w for w in r[0] if w[1] > cut] if v else [])]
            tail.append((s, r))
        if tail: out.append(tail)
    return out

def build(systems, title, sub, author, per=0, maxsize=36, blue=True, music=1.0):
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
    while True:
        sol = [align.solve(c, X0, X1, k, M, size, width) if c else None for c in cols]
        worst = max([x[1] for x in sol if x] or [0])
        tall = any(((s['img'].height if 'img' in s else s['b']-s['t']-((s['cut'][1]-s['cut'][0]) if s['cut'] else 0))*k
                    + len(s['rows'])*size*1.05) > H-66 for s in systems)
        if (worst <= avail and not tall) or size <= 12: break
        size -= .5
    lh = size*1.05
    profs = {}
    def layout(i):
        s = systems[i]
        if 'img' in s:
            q = 1.0; prof = (np.array(s['img']) < 170).sum(0)
        else:
            q = 4.0
            if id(s['pdf']) not in profs: profs[id(s['pdf'])] = np.array(render(s['pdf'], q)[0].convert('L')) < 170
            prof = profs[id(s['pdf'])][int(s['t']*q):int(s['b']*q)].sum(0)
        if not cols[i]:
            return [(X0, X1, M+(avail-(X1-X0)*k)/2, (X1-X0)*k)], lambda x: M+(x-X0)*k, []
        return align.warp(cols[i], sol[i], X0, X1, k, M, avail, prof, q, tol)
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
        y = H-max(3, (H-total-gap*(len(items)-1))/2); put = []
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
                yy = y-ih-size*.9
            else:
                c0, c1 = s['cut'] or (s['b'], s['b'])
                low = y-(c0-s['t'])*k-len(rows)*lh-4
                put.append((s, y, s['t'], c0, parts))
                if s['cut']: put.append((s, low, c1, s['b'], parts))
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
