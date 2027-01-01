# ScoreFlow 2027
Chuyển sheet nhạc thành PDF trình chiếu 16:9 cho ca đoàn.

Chạy: `pip install -r requirements.txt` rồi `streamlit run app.py`
Deploy: Streamlit Community Cloud, chọn repo, file chính `app.py`.

- PDF xuất từ phần mềm soạn nhạc (Encore...): giữ nốt vector, đánh lại lời Unicode cỡ lớn.
- PDF quét / ảnh: xem mục Cập nhật.

Giới hạn: luôn dò lại bản xuất. Trang xoay/cắt lề đặc biệt chưa được xử lý.
Font: Roboto (Google), xem giấy phép tại github.com/googlefonts/roboto-classic.

## Cập nhật
- Ảnh / bản quét: OCR lời, sửa trong bảng rồi xuất chữ lớn; phần nhạc vẫn là ảnh.
- Cài OCR khi chạy máy riêng: cài Tesseract kèm gói tiếng Việt (`vie`). Streamlit Cloud đọc `packages.txt`.
- Không nhận MusicXML, file Encore, font TCVN3.
