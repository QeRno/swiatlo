import zipfile,re,json,html,sys
src,dst=sys.argv[1],sys.argv[2]
z=zipfile.ZipFile(src)
MAP={'Ksiega_Rodzaju':'Rdz','Ksiega_Wyjscia':'Wj','Ksiega_Kaplanska':'Kpł','Ksiega_Liczb':'Lb','Ksiega_Powtorzonego_Prawa':'Pwt','Ksiega_Jozuego':'Joz','Ksiega_Sedziow':'Sdz','Ksiega_Rut':'Rt','Pierwsza_Ksiega_Samuela':'1 Sm','Druga_Ksiega_Samuela':'2 Sm','Pierwsza_Ksiega_Krolewska':'1 Krl','Druga_Ksiega_Krolewska':'2 Krl','Pierwsza_Ksiega_Kronik':'1 Krn','Druga_Ksiega_Kronik':'2 Krn','Ksiega_Ezdrasza':'Ezd','Ksiega_Nehemiasza':'Ne','Ksiega_Estery':'Est','Ksiega_Hioba':'Hi','Ksiega_Psalmow':'Ps','Ksiega_Przyslow':'Prz','Ksiega_Koheleta':'Koh','Piesn_nad_Piesniami':'Pnp','Ksiega_Izajasza':'Iz','Ksiega_Jeremiasza':'Jr','Treny':'Lm','Ksiega_Ezechiela':'Ez','Ksiega_Daniela':'Dn','Ksiega_Ozeasza':'Oz','Ksiega_Joela':'Jl','Ksiega_Amosa':'Am','Ksiega_Abdiasza':'Ab','Ksiega_Jonasza':'Jon','Ksiega_Micheasza':'Mi','Ksiega_Nahuma':'Na','Ksiega_Habakuka':'Ha','Ksiega_Sofoniasza':'So','Ksiega_Aggeusza':'Ag','Ksiega_Zachariasza':'Za','Ksiega_Malachiasza':'Ml','Ewangelia_wg_sw._Mateusza':'Mt','Ewangelia_wg_sw._Marka':'Mk','Ewangelia_wg_sw._Lukasza':'Łk','Ewangelia_wg_sw._Jana':'J','Dzieje_Apostolskie':'Dz','List_do_Rzymian':'Rz','Pierwszy_List_do_Koryntian':'1 Kor','Drugi_List_do_Koryntian':'2 Kor','List_do_Galatow':'Ga','List_do_Efezjan':'Ef','List_do_Filipian':'Flp','List_do_Kolosan':'Kol','Pierwszy_List_do_Tesaloniczan':'1 Tes','Drugi_List_do_Tesaloniczan':'2 Tes','Pierwszy_List_do_Tymoteusza':'1 Tm','Drugi_List_do_Tymoteusza':'2 Tm','List_do_Tytusa':'Tt','List_do_Filemona':'Flm','List_do_Hebrajczykow':'Hbr','List_sw._Jakuba':'Jk','Pierwszy_List_sw._Piotra':'1 P','Drugi_List_sw._Piotra':'2 P','Pierwszy_List_sw._Jana':'1 J','Drugi_List_sw._Jana':'2 J','Trzeci_List_sw._Jana':'3 J','List_sw._Judy':'Jud','Apokalipsa_sw._Jana':'Ap'}
def modern(t):
    t=t.replace('é','e').replace('É','E').replace('Ph','F').replace('ph','f').replace('Chrysta','Chrystusa').replace('Chryste','Chryste')
    t=re.sub(r'\s+',' ',t).strip()
    return re.sub(r'\s*↑.*$','',t).strip()
out={}
for n in z.namelist():
    m=re.match(r'OPS/c\d+_Biblia_Wujka__1923__(.+?)_(\d+)\.xhtml$',n)
    if not m or m.group(1) not in MAP: continue
    bk=MAP[m.group(1)];s=z.read(n).decode('utf-8','ignore')
    s=re.sub(r'<sup id="cite_ref.*?</sup>','',s,flags=re.S)
    s=re.sub(r'<ol class="mw-references.*','',s,flags=re.S)
    parts=re.split(r'<span[^>]*id="id-(\d+):(\d+)(?:-[^"]*)?"[^>]*?(?:/>|>.*?</span>)',s,flags=re.S)
    for i in range(1,len(parts)-2,3):
        ch,v,txt=parts[i],parts[i+1],parts[i+2]
        txt=txt.split('<div',1)[0]
        txt=modern(html.unescape(re.sub(r'<[^>]+>','',re.sub(r'<br[^>]*>|</p>|<p[^>]*>',' ',txt))))
        if txt: out.setdefault(bk,{}).setdefault(ch,{})[v]=txt
json.dump(out,open(dst,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print(len(out),sum(len(c) for b in out.values() for c in b.values()))
for k in ['Mt','Mk','Iz','Ps','1 Kor']: print(k,len(out.get(k,{})))
print(out['Mk']['13']['33'],'|',out['Ps']['79']['2'])
