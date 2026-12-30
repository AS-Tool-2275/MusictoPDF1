import re
M={}
def add(base,marks,out):
    for m,o in zip(marks,out): M[base+m]=o
add('a','ùøûõï','áàảãạ'); add('a','âáàåãä','âấầẩẫậ'); add('a','êéèúüë','ăắằẳẵặ')
add('e','ùøûõï','éèẻẽẹ'); add('e','âáàåãä','êếềểễệ')
add('o','ùøûõï','óòỏõọ'); add('o','âáàåãä','ôốồổỗộ')
add('u','ùøûõï','úùủũụ'); add('y','ùøûõ','ýỳỷỹ')
add('ô','ùøûõï','ớờởỡợ'); add('ö','ùøûõï','ứừửữự')
S=dict(zip('ñôöæóòî','đơưỉĩịỵ'))
def uni(t):
    out=[];i=0
    while i<len(t):
        a=t[i]; b=t[i+1] if i+1<len(t) else ''
        k=a.lower()+b.lower()
        if b and k in M: r=M[k]; i+=2
        else: r=S.get(a.lower(),a.lower()); i+=1
        out.append(r.upper() if a.isupper() else r)
    return ''.join(out)
