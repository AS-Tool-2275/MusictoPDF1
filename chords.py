"""Gợi ý màu hợp âm theo phong cách. Chỉ đổi loại hợp âm, không đổi tiến trình."""
import re
PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
STYLES = ['Giữ nguyên', 'Thánh ca', 'Jazz', 'Ballad', 'Valse', 'Slow rock', 'Gospel']
RE = re.compile(r'^([A-G])([b#♭♯]?)(m(?!aj))?([^/]*)(/.*)?$')
def pc(m): return (PC[m[1]]+{'b': -1, '♭': -1, '#': 1, '♯': 1, '': 0}[m[2]]) % 12

def key_of(names):
    """Đoán giọng từ hợp âm cuối bài; trả về chủ âm trưởng tương ứng."""
    for n in reversed(names):
        m = RE.match(n)
        if m: return (pc(m)+(3 if m[3] else 0)) % 12
    return 0

def restyle(name, key, style):
    m = RE.match(name)
    if style == 'Giữ nguyên' or not m or 'dim' in name or 'aug' in name: return name
    deg, minor, ext, bass = (pc(m)-key) % 12, bool(m[3]), m[4], m[5] or ''
    root = m[1]+m[2]
    if style == 'Gospel':
        if bass: return name
        if minor: return root+'m7'+('' if ext in ('', '7') else ext)
        if ext: return name
        return root+('add9' if deg == 0 else 'maj7' if deg == 5 else '11' if deg == 7 else '')
    sus = 'sus4' if 'sus' in ext else ''
    if minor:
        q = 'm7' if style in ('Jazz', 'Ballad') or (style == 'Slow rock' and deg == 2) else 'm'
    elif sus: q = sus
    elif deg == 7 or (ext.startswith('7')):                      # át âm hoặc át phụ
        q = '7' if style != 'Ballad' else ''
    elif style == 'Jazz': q = 'maj7' if deg in (0, 5) else '7'     # trưởng ngoài bậc I, IV là át phụ
    elif style == 'Ballad' and deg in (0, 5): q = 'add9'
    else: q = ''
    return root+q+bass
