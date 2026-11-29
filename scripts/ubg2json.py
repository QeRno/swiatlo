import zipfile,json,sys,re
src,dst=sys.argv[1],sys.argv[2]
codes='GEN Rdz EXO Wj LEV Kpł NUM Lb DEU Pwt JOS Joz JDG Sdz RUT Rt 1SA 1_Sm 2SA 2_Sm 1KI 1_Krl 2KI 2_Krl 1CH 1_Krn 2CH 2_Krn EZR Ezd NEH Ne EST Est JOB Hi PSA Ps PRO Prz ECC Koh SOL Pnp ISA Iz JER Jr LAM Lm EZE Ez DAN Dn HOS Oz JOE Jl AMO Am OBA Ab JON Jon MIC Mi NAH Na HAB Ha ZEP So HAG Ag ZEC Za MAL Ml MAT Mt MAR Mk LUK Łk JOH J ACT Dz ROM Rz 1CO 1_Kor 2CO 2_Kor GAL Ga EPH Ef PHI Flp COL Kol 1TH 1_Tes 2TH 2_Tes 1TI 1_Tm 2TI 2_Tm TIT Tt PHM Flm HEB Hbr JAM Jk 1PE 1_P 2PE 2_P 1JO 1_J 2JO 2_J 3JO 3_J JUD Jud REV Ap'.split()
M={codes[i]:codes[i+1].replace('_',' ') for i in range(0,len(codes),2)}
s=zipfile.ZipFile(src).read('polubg_vpl.txt').decode('utf-8')
out={}
for l in s.splitlines():
    m=re.match(r'^(\w+) (\d+):(\d+) (.*)$',l)
    if m and m.group(1) in M: out.setdefault(M[m.group(1)],{}).setdefault(m.group(2),{})[m.group(3)]=m.group(4).strip()
json.dump(out,open(dst,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print(len(out),sum(len(c) for b in out.values() for c in b.values()))
