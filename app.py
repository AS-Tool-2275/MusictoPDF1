import io
import streamlit as st
from PIL import Image
import core

st.set_page_config(page_title='ScoreFlow 2027', layout='wide')
st.title('ScoreFlow 2027')
up = st.file_uploader('Sheet nhạc (PDF hoặc ảnh)', type=['pdf', 'png', 'jpg', 'jpeg'])
if not up: st.stop()
data = up.getvalue()
if not up.name.lower().endswith('.pdf'):
    b = io.BytesIO(); Image.open(io.BytesIO(data)).convert('RGB').save(b, 'PDF', resolution=150); data = b.getvalue()
try:
    systems, header = core.analyze(data)
except Exception as e:
    st.error(f'Không đọc được file: {e}'); st.stop()
if not systems:
    st.error('Không tìm thấy dòng nhạc.'); st.stop()
if not any('pdf' in s for s in systems):
    st.warning('File quét hoặc ảnh: app chỉ cắt và xếp lại dòng nhạc, không đánh lại lời.')

with st.sidebar:
    name = up.name.rsplit('.', 1)[0]
    title = st.text_input('Tên bài', name)
    sub = st.text_input('Phụ đề')
    author = st.text_input('Tác giả')
    if header: st.caption('Chữ đầu trang trong file gốc: ' + ' | '.join(header))
    maxsize = st.slider('Cỡ lời tối đa (pt)', 24, 44, 36)
    split = st.checkbox('Tách mỗi phiên khúc ra trang riêng')
    per = st.number_input('Số dòng lời mỗi phiên khúc', 1, 4, 2) if split else 0
    blue = st.checkbox('Tô xanh lượt hát thứ hai', True)

pdf, size = core.build(systems, title, sub, author, per, maxsize, blue)
st.success(f'Cỡ lời thực tế: {size:.1f} pt. Hãy dò lại trước khi trình chiếu.')
st.download_button('Tải PDF', pdf, f'{name}_2027.pdf', 'application/pdf')
for img in core.render(pdf, 1.2):
    st.image(img)
