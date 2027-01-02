"""Bắt tiếng Việt viết sai (thường do OCR hoặc sai bảng mã). Chấp nhận cả hòa/hoà, thúy/thuý, lí/lý."""
import re, unicodedata
ONSET = ' b c ch d đ g gh gi h k kh l m n ng ngh nh p ph qu r s t th tr v x'.split(' ')
RIME = set('''a ac ach ai am an ang anh ao ap at au ay ăc ăm ăn ăng ăp ăt âc âm ân âng âp ât âu ây e ec em en eng eo ep et
ê êch êm ên ênh êp êt êu i ia ich iêc iêm iên iêng iêp iêt iêu im in inh ip it iu o oa oac oach oai oam oan oang oanh oao oap oat oay
oăc oăm oăn oăng oăt oc oe oen oeo oet oi om on ong ooc oong op ot ô ôc ôi ôm ôn ông ôp ôt ơ ơi ơm ơn ơp ơt
u ua uân uâng uât uây uc uê uêch uênh ui um un ung uơ uôc uôi uôm uôn uông uôt up ut uy uya uych uyên uyêt uyn uynh uyt uyu
ư ưa ưc ưi ưm ưn ưng ươc ươi ươm ươn ương ươp ươt ươu ưt ưu y yêm yên yêng yêt yêu'''.split())
TONES = '\u0300\u0301\u0303\u0309\u0323'        # huyền, sắc, ngã, hỏi, nặng

def valid(word):
    d = unicodedata.normalize('NFD', word.lower())
    tone = [c for c in d if c in TONES]
    base = unicodedata.normalize('NFC', ''.join(c for c in d if c not in TONES))
    if len(tone) > 1: return False
    for o in ONSET:
        r = base[len(o):]
        if base.startswith(o) and (r in RIME or (o == 'gi' and (r == '' or 'i'+r in RIME))):
            stop = r.endswith(('c', 'ch', 'p', 't'))
            return not stop or (bool(tone) and tone[0] in '\u0301\u0323')
    return False

def suspects(text):
    words = re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', text))
    return [w for w in words if w != 'ĐK' and not valid(w)]
