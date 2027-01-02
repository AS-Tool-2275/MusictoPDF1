import io
import streamlit as st
from PIL import Image, ImageOps, ImageSequence
import core, scan, halve, chords, encoding, autochord, spelling

st.set_page_config(page_title='ScoreFlow 2027', layout='wide')
st.title('ScoreFlow 2027')
up = st.file_uploader('Sheet nhạc: PDF hoặc ảnh', type=['pdf', 'png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp', 'webp'])
if not up: st.stop()

@st.cache_data(show_spinner='Đang đọc sheet nhạc...')
def load(data, is_pdf, force_scan, enc):
    if is_pdf and not force_scan:
        systems, header = core.analyze(data, enc)
        if systems: return systems, header + ['Bảng mã: ' + ', '.join(sorted({encoding.NAMES[e] for e in core.ENC.values()}))], False
    if is_pdf: pages = core.render(data, 3)
    else: pages = [ImageOps.exif_transpose(f.copy()).convert('RGB') for f in ImageSequence.Iterator(Image.open(io.BytesIO(data)))]
    return scan.analyze(pages), [], True

with st.sidebar:
    name = up.name.rsplit('.', 1)[0]
    title = st.text_input('Tên bài', name)
    sub = st.text_input('Phụ đề')
    author = st.text_input('Tác giả')
    split = st.checkbox('Tách mỗi phiên khúc ra trang riêng')
    per = st.number_input('Số dòng lời mỗi phiên khúc', 1, 4, 2) if split else 0
    blue = st.checkbox('Tô xanh lượt hát thứ hai', True)
    halved = st.checkbox('Chia đôi mỗi dòng nhạc (cho chữ rất to)')
    force = st.checkbox('Đọc như ảnh quét (dùng khi PDF ra sai)')

c3, c4, c5 = st.columns(3)
show = c3.checkbox('Hiện hợp âm', True)
style = c4.selectbox('Gợi ý hợp âm theo phong cách', chords.STYLES, disabled=not show)
enc_name = c5.selectbox('Bảng mã lời', ['Tự động', 'Unicode', 'VNI', 'TCVN3 (.Vn)'])
auto = st.checkbox('Tự điền hợp âm cho bài chưa có hợp âm', False)
home = st.selectbox('Hợp âm chủ (giọng bài hát)', ['Tự đoán']+autochord.KEYS, disabled=not auto)
enc = {v: k for k, v in encoding.NAMES.items()}.get(enc_name)
c1, c2 = st.columns(2)
music = c1.slider('Cỡ dòng nhạc + nốt (%)', 50, 100, 100, 5)
textsize = c2.slider('Cỡ chữ lời (pt)', 18, 54, 34)

try:
    systems, header, scanned = load(up.getvalue(), up.name.lower().endswith('.pdf'), force, enc)
    if not systems:
        st.error('Không tìm thấy khuông nhạc. Hãy dùng file rõ, thẳng và đủ lớn.'); st.stop()
    if header: st.caption('Chữ đầu trang trong file gốc: ' + ' | '.join(header))
    if scanned and scan.lang() != 'vie':
        st.warning('Máy chủ chưa có OCR tiếng Việt. Lời có thể sai dấu.')
    info = []
    for sy in systems:
        span = sy['img'].width if 'img' in sy else sy['x1']-sy['x0']
        info.append(core.align.slot_text(sy['rows'], .016*span))
    table = [{'_id': f'{i}.{j}', 'Dòng nhạc': i+1, 'Dòng lời': j+1, 'Lời (sửa tại đây)': t,
              'Cần xem lại': ', '.join(spelling.suspects(t))}
             for i, (texts, _) in enumerate(info) for j, t in enumerate(texts)]
    bad = sum(bool(r['Cần xem lại']) for r in table)
    if bad: st.warning(f'{bad} dòng lời có tiếng lạ (cột "Cần xem lại"). Tên riêng, tiếng Latin cũng bị đánh dấu.')
    with st.expander('Sửa lời và vị trí chữ theo nốt', expanded=scanned):
        st.caption("Mỗi chữ hoặc '_' ứng với một nốt. Thêm dòng: bấm + ở cuối bảng, nhập số Dòng nhạc và Dòng lời "
                   "(ví dụ 1.5 để chèn giữa dòng 1 và 2). Xóa dòng: đánh dấu ô bên trái rồi bấm biểu tượng thùng rác. "
                   "Muốn chừa một dòng trống thì để trống phần lời.")
        edited = st.data_editor(table, num_rows='dynamic', column_config={'_id': None}, disabled=['Cần xem lại'], key=up.name+str(force))
    systems, warns = core.align.apply_table(systems, info, edited)
    for w in warns: st.warning(w)
    if scanned:
        got = [g[4] for s in systems for g in s.get('chords', [])]
        if got:
            typed = st.text_input('Hợp âm đọc được từ ảnh (sửa nếu sai, cách nhau bằng dấu cách)', ' '.join(got), key='ch'+up.name).split()
            if len(typed) == len(got):
                it = iter(typed)
                systems = [dict(s, chords=[[*g[:4], next(it)] for g in s.get('chords', [])]) for s in systems]
            else: st.warning(f'Cần đúng {len(got)} hợp âm; app đang dùng bản đọc được.')
    if auto and show:
        if any(s.get('chords') for s in systems):
            st.info('Bài đã có hợp âm nên app giữ nguyên, không tự điền.')
        elif scanned and home == 'Tự đoán':
            st.warning('File ảnh hoặc bản quét: hãy chọn Hợp âm chủ để app điền các hợp âm còn lại.')
        else:
            systems, key_name = autochord.fill(systems, None if home == 'Tự đoán' else home, gospel=style == 'Gospel')
            st.warning(f'Hợp âm do app đoán (giọng {key_name}). Người đàn cần kiểm tra.' if key_name else 'Không đọc được nốt.')
    if halved: systems = halve.halve(systems)
    pdf, size = core.build(systems, title, sub, author, per, textsize, blue, music/100, style, show)
    names = [g[4] for s in systems for g in s.get('chords', [])]
    if show and style != 'Giữ nguyên' and names:
        key = chords.key_of(names)
        changes = sorted({f'{n} → {chords.restyle(n, key, style)}' for n in names if chords.restyle(n, key, style) != n})
        st.caption('Hợp âm thay đổi (gợi ý, hãy đàn thử): ' + (', '.join(changes) or 'không có'))
    if scanned and not names and not auto and (not show or style != 'Giữ nguyên'):
        st.warning('Không đọc được hợp âm nào trên ảnh.')
except Exception as e:
    st.error('Không xử lý được file này.'); st.exception(e); st.stop()

pages = core.render(pdf, 1.2)
m1, m2, m3 = st.columns(3)
m1.metric('Cỡ chữ thực tế', f'{size:.1f} pt')
m2.metric('Cỡ dòng nhạc', f'{music}%')
m3.metric('Số trang', len(pages))
if size < textsize-.5:
    st.warning(f'Chữ {textsize} pt không vừa trang nên đã giảm còn {size:.1f} pt. Giảm cỡ dòng nhạc hoặc tách phiên khúc nếu bị tràn chiều cao.')
st.download_button('Tải PDF', pdf, f'{name}_2027.pdf', 'application/pdf')
st.subheader('Xem trước')
for n, img in enumerate(pages, 1):
    st.image(img, caption=f'Trang {n}/{len(pages)}', width=900)
