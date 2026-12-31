import io
import streamlit as st
from PIL import Image, ImageOps, ImageSequence
import core, scan

st.set_page_config(page_title='ScoreFlow 2027', layout='wide')
st.title('ScoreFlow 2027')
up = st.file_uploader('Sheet nhạc: PDF hoặc ảnh', type=['pdf', 'png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp', 'webp'])
if not up: st.stop()

@st.cache_data(show_spinner='Đang đọc sheet nhạc...')
def load(data, is_pdf, force_scan):
    if is_pdf and not force_scan:
        systems, header = core.analyze(data)
        if systems: return systems, header, False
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
    force = st.checkbox('Đọc như ảnh quét (dùng khi PDF ra sai)')

c1, c2 = st.columns(2)
music = c1.slider('Cỡ dòng nhạc + nốt (%)', 50, 100, 100, 5)
textsize = c2.slider('Cỡ chữ lời (pt)', 18, 54, 34)

try:
    systems, header, scanned = load(up.getvalue(), up.name.lower().endswith('.pdf'), force)
    if not systems:
        st.error('Không tìm thấy khuông nhạc. Hãy dùng file rõ, thẳng và đủ lớn.'); st.stop()
    if header: st.caption('Chữ đầu trang trong file gốc: ' + ' | '.join(header))
    if scanned:
        if scan.lang() != 'vie':
            st.warning('Máy chủ chưa có OCR tiếng Việt (tesseract-ocr-vie). Lời có thể sai dấu hoặc không đọc được.')
        table = [{'Dòng nhạc': i+1, 'Dòng lời': j+1, 'Lời (sửa tại đây)': ' '.join(w[0] for w in r)}
                 for i, s in enumerate(systems) for j, r in enumerate(s['rows'])]
        if table:
            st.info('Dò và sửa lời trước khi tải. Hợp âm được giữ trong phần ảnh nhạc.')
            edited = st.data_editor(table, disabled=['Dòng nhạc', 'Dòng lời'], key=up.name)
            fixed = [dict(s, rows=list(s['rows'])) for s in systems]
            for row in edited:
                i, j = row['Dòng nhạc']-1, row['Dòng lời']-1
                fixed[i]['rows'][j] = scan.retext(systems[i]['rows'][j], row['Lời (sửa tại đây)'] or '')
            systems = fixed
        else:
            st.warning('Chưa đọc được lời: file xuất giữ nguyên chữ gốc.')
    pdf, size = core.build(systems, title, sub, author, per, textsize, blue, music/100)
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
