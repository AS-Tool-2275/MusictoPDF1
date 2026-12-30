# ScoreFlow 2027
Chuyển sheet nhạc thành PDF trình chiếu 16:9 cho ca đoàn.

Chạy: `pip install -r requirements.txt` rồi `streamlit run app.py`
Deploy: Streamlit Community Cloud, chọn repo, file chính `app.py`.

- PDF xuất từ phần mềm soạn nhạc (Encore...): giữ nốt vector, đánh lại lời Unicode cỡ lớn.
- PDF quét / ảnh: chỉ cắt và xếp lại dòng nhạc, không đánh lại lời.

Giới hạn: luôn dò lại bản xuất. Trang xoay/cắt lề đặc biệt chưa được xử lý.
Font: Roboto (Google), xem giấy phép tại github.com/googlefonts/roboto-classic.
