"""Packaging only: simulation and all its output are executed in C, not Python."""
from pathlib import Path
import hashlib
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
import pymupdf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'hasil'
OUT.mkdir(exist_ok=True)
PDF = OUT / 'TUBES-I-Simulasi-Bus-13523089.pdf'
c = canvas.Canvas(str(PDF), pagesize=A4)
c.setTitle('TUBES I - Simulasi Antrian Perjalanan Bus - Soal 2.38')
c.setAuthor('Ahmad Ibrahim - 13523089; Carlo Angkisan - 13523091')
W,H = A4
M = 42
page = 0
y = H-M

def newpage(title):
    global page,y
    if page:
        footer()
        c.showPage()
    page += 1
    c.setFillColorRGB(.10,.20,.31)
    c.setFont('Helvetica-Bold',13)
    c.drawString(M,H-M,title)
    c.setStrokeColorRGB(.65,.70,.75)
    c.line(M,H-M-12,W-M,H-M-12)
    c.setFillColorRGB(0,0,0)
    y=H-M-32

def footer():
    c.setFont('Helvetica',8)
    c.setFillColorRGB(.35,.35,.35)
    c.drawString(M,24,'TUBES I | Ahmad Ibrahim 13523089 | Carlo Angkisan 13523091')
    c.drawRightString(W-M,24,str(page))

def para(text,size=10.2,leading=14):
    global y
    lines = simpleSplit(text,'Helvetica',size,W-2*M)
    for line in lines:
        c.setFont('Helvetica',size)
        c.drawString(M,y,line)
        y -= leading
    y -= 9

def listing(path,title,numbered=True,size=7.3):
    global y
    newpage(title)
    width=W-2*M
    for i,line in enumerate(path.read_text().splitlines(),1):
        prefix=f'{i:4}  ' if numbered else ''
        # Fixed-width wrapping is lossless: the continuation marker is margin-only.
        maxchars=int(width/(size*.6))
        text=prefix+line.expandtabs(4)
        parts=[text[j:j+maxchars] for j in range(0,len(text),maxchars)] or ['']
        for j,part in enumerate(parts):
            if y<52:
                newpage(title+' (lanjutan)')
            c.setFont('Courier',size)
            c.drawString(M,y,part)
            y-=size*1.32

newpage('1. Deskripsi masalah dan interpretasi model')
para('Ahmad Ibrahim | 13523089; Carlo Angkisan | 13523091',10,14)
paras=ROOT.joinpath('deskripsi.md').read_text().split('\n\n')
for p in paras:
    if p.startswith('#'):
        para('Acuan: Law, edisi 5 (2014), soal 2.38, halaman 179-180.',10,14)
    else:
        para(p.replace('→','->').replace('–','-').replace('·','|'),10.0,13.4)
assert y>48, f'Description exceeds one page: y={y}'
listing(ROOT/'bus.c','2. Source code program: bus.c')
listing(ROOT/'Makefile','2. Source code: Makefile',False,8.3)
listing(OUT/'output.txt','3. Output eksekusi: ./bus',False,8.0)
newpage('4. Reproduksi dan sumber SIMLIB')
para('Program simulasi ditulis dan dijalankan sepenuhnya dalam C. Python pada build_report.py hanya menyusun PDF dari source dan output yang sudah dihasilkan program C; bukan mesin simulasi.')
para('Compile: make\nDemo: ./bus\nOutput dalam laporan: ./bus > hasil/output.txt\nPetunjuk lengkap dan interpretasi operasional: README.md.')
para('SIMLIB: varian C pendamping buku Law, bukan SIMLIB/C++. Source library diambil dari mirror publik yusufRahmatullah/simlib; header simlib.c menyatakan adaptasi SUPERSIMLIB oleh Gregory Glockner. URL: https://github.com/yusufRahmatullah/simlib. Source library disertakan pada lampiran agar paket demo tidak memerlukan unduhan tambahan. Atribusi asal dipertahankan; tidak mengklaim library sebagai karya kelompok.')
para('Buku acuan diperiksa langsung pada halaman cetak 179 dan 180. Anggota kelompok: Ahmad Ibrahim (13523089) dan Carlo Angkisan (13523091). Hasil adalah satu realisasi deterministik, bukan estimasi dengan interval kepercayaan dari banyak replikasi.')
para('SHA-256 file source dan output (untuk mengikat kode dengan hasil):',9)
for p in [ROOT/'bus.c', OUT/'output.txt']:
    para(p.name,9)
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    c.setFont('Courier',7.5); c.drawString(M,y,digest); y-=20
for name in ['simlib.h','simlibdefs.h','simlib.c']:
    listing(ROOT/'vendor'/name,'Lampiran source SIMLIB: '+name)
footer(); c.save()
doc=pymupdf.open(PDF)
for i,p in enumerate(doc):
    assert p.get_text().strip(), f'Blank page {i+1}'
    for block in p.get_text('blocks'):
        assert block[2] <= W+1 and block[3]<=H+1, (i,block)
# Contact sheet for review plus first/source/output pages at readable scale.
for i in [0,1]+[i for i,p in enumerate(doc) if '3. Output eksekusi' in p.get_text()]:
    doc[i].get_pixmap(matrix=pymupdf.Matrix(1.4,1.4)).save(OUT/f'review-page-{i+1}.png')
print('PDF',PDF,'pages',len(doc),'bytes',PDF.stat().st_size)
