import sys,zipfile,re,collections
from xml.etree import ElementTree as ET
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
f=sys.argv[1]
z=zipfile.ZipFile(f);print('file:',f)
ss=[]
if 'xl/sharedStrings.xml' in z.namelist():
    ss=[''.join(t.text or '' for t in si.iter(NS+'t')) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).iter(NS+'si')]
n=0;hdr=None;st=collections.Counter();cat=collections.Counter()
for ev,el in ET.iterparse(z.open('xl/worksheets/sheet1.xml')):
    if el.tag==NS+'row':
        d={}
        for c in el.iter(NS+'c'):
            col=re.match(r'[A-Z]+',c.get('r')).group(0);t=c.get('t')
            if t=='inlineStr': v=''.join(x.text or '' for x in c.iter(NS+'t'))
            else:
                ve=c.find(NS+'v');v=ve.text if ve is not None else ''
                if t=='s' and v!='': v=ss[int(v)]
            d[col]=v
        if d.get('A')=='S.No.': hdr=d
        elif d.get('A','').replace('.','').isdigit():
            n+=1;st[(d.get('B','').split('.')[0],d.get('C',''))]+=1;cat[d.get('J','')]+=1
        el.clear()
print('header:',[hdr[k] for k in sorted(hdr)] if hdr else 'NOT FOUND')
print('data rows:',n);print('states found:',len(st));print('categories:',dict(cat))
ref=set(map(str,list(range(1,25))+list(range(27,39))))
print('missing state codes:',sorted(ref-{k[0] for k in st},key=int))
for k,v in sorted(st.items(),key=lambda x:int(x[0][0])): print(k[0],k[1],v)
