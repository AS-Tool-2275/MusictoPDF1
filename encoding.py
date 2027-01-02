"""Nhận biết và chuyển Unicode / VNI / TCVN3 (.Vn) sang Unicode dựng sẵn."""
import re, unicodedata
from vni import uni
_T = dict(zip("µ¸¶·¹¨»¾¼½Æ©ÇÊÈÉË®ÌÐÎÏÑªÒÕÓÔÖ×ÝØÜÞßãáâä«åèæçé¬êíëìîïóñòô\xadõøö÷ùúýûüþ¡¢§£¤¥¦",
              "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵĂÂĐÊÔƠƯ"))
NAMES = {'uni': 'Unicode', 'vni': 'VNI', 'tcvn3': 'TCVN3 (.Vn)'}

def detect(font, text):
    name = font.split('+')[-1]
    if 'VNI' in name.upper(): return 'vni'
    if name.startswith('.Vn') or name.startswith('Vn'): return 'tcvn3'
    if any(ord(c) >= 0x1EA0 or c in 'ưĂăƯ' for c in text) or not text: return 'uni'
    if sum(c in 'µ¸¶·¹¨»¾¼½©®ª§¡¢\xad' for c in text) > .04*len(text): return 'tcvn3'
    if len(re.findall('[aeouyAEOUY][øùûõïâêëåäáàé]|[ñÑöÖ]', text)) > .04*len(text): return 'vni'
    return 'uni'

def decode(t, enc, font=''):
    if enc == 'vni': t = uni(t)
    elif enc == 'tcvn3':
        t = ''.join(_T.get(c, c) for c in t)
        if font.endswith('H'): t = t.upper()                   # font .Vn...H là font chữ hoa
    else: t = t.translate({0xD0: 'Đ', 0xF0: 'đ'})            # Ð/ð trông giống Đ/đ nhưng khác mã
    return unicodedata.normalize('NFC', t)
