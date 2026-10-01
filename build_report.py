"""Build the submission PDF. Simulation and its output remain entirely C/SIMLIB."""
from pathlib import Path
from xml.sax.saxutils import escape
import hashlib
import re
import textwrap
import zipfile
import pymupdf
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak,
    Table, TableStyle, Preformatted, KeepTogether, NextPageTemplate,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'hasil'
OUT.mkdir(exist_ok=True)
PDF = OUT / 'TUBES-I-Simulasi-Bus-13523089.pdf'
W, H = A4
# Measured from the user's Hands-On 4 DOCX/PDF, not a generic ITB template.
MARGIN = 72.0  # 2.54 cm on all sides, as in the reference DOCX.
INK = MUTED = BLUE = colors.black
LIGHT = colors.white
for name, filename in [('ITBSerif','LiberationSerif-Regular.ttf'),
                       ('ITBSerif-Bold','LiberationSerif-Bold.ttf'),
                       ('ITBSerif-Italic','LiberationSerif-Italic.ttf'),
                       ('ITBSerif-BoldItalic','LiberationSerif-BoldItalic.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(ROOT/'assets'/filename)))
pdfmetrics.registerFontFamily('ITBSerif', normal='ITBSerif', bold='ITBSerif-Bold',
                             italic='ITBSerif-Italic', boldItalic='ITBSerif-BoldItalic')
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='BodyID', fontName='ITBSerif', fontSize=12,
                          leading=15, spaceAfter=6, alignment=0))
styles.add(ParagraphStyle(name='CompactID', parent=styles['BodyID'], fontSize=12,
                          leading=15, spaceAfter=6))
styles.add(ParagraphStyle(name='ChapterID', fontName='ITBSerif-Bold', fontSize=14,
                          leading=18.5, textColor=INK, spaceAfter=18))
styles.add(ParagraphStyle(name='SectionID', fontName='ITBSerif-Bold', fontSize=12,
                          leading=16, textColor=BLUE, spaceBefore=12, spaceAfter=7,
                          keepWithNext=True))
styles.add(ParagraphStyle(name='CellID', fontName='ITBSerif', fontSize=11,
                          leading=13, spaceAfter=0))
styles.add(ParagraphStyle(name='SmallID', parent=styles['BodyID'], fontSize=11,
                          leading=14, alignment=0))
styles.add(ParagraphStyle(name='CodeID', fontName='Courier', fontSize=8.5,
                          leading=10.6, spaceAfter=0, alignment=0))
styles.add(ParagraphStyle(name='CoverTitle', fontName='ITBSerif-Bold', fontSize=14,
                          leading=33, alignment=TA_CENTER, textColor=INK))
styles.add(ParagraphStyle(name='CoverSub', fontName='ITBSerif', fontSize=12,
                          leading=19, alignment=TA_CENTER, textColor=MUTED))


def footer(c, doc):
    c.saveState()
    c.setFont('ITBSerif', 10)
    c.drawCentredString(W/2, 36, str(doc.page))
    c.restoreState()


def cover(c, doc):
    # Baselines and logo rectangle measured from the user's existing cover PDF.
    c.saveState()
    c.setFillColor(colors.black)
    def centered(text, top_baseline, font='ITBSerif-Bold'):
        c.setFont(font, 14)
        c.drawCentredString(W/2, H-top_baseline, text)
    centered('LAPORAN TUGAS BESAR', 84.5008)
    centered('Tugas Besar I', 121.5008, 'ITBSerif-BoldItalic')
    centered('Simulasi Antrian Perjalanan Bus', 140.0008, 'ITBSerif-BoldItalic')
    c.drawImage(str(ROOT/'assets'/'logo-itb.png'), 217.5, H-410.4508,
                width=160.5, height=160.5, mask='auto')
    for text, baseline in [('OLEH:',528.5007),('Ahmad Ibrahim',547.0007),
                           ('13523089',565.5007),('Carlo Angkisan',584.0007),
                           ('13523091',602.5007),('MODELING AND SIMULATION',695.0007),
                           ('SEKOLAH TEKNIK ELEKTRO DAN INFORMATIKA',713.5007),
                           ('INSTITUT TEKNOLOGI BANDUNG',732.0008),('2026',750.5008)]:
        centered(text, baseline)
    c.restoreState()


class Report(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == 'ChapterID':
            title = flowable.getPlainText()
            if title == 'DAFTAR ISI':
                return
            key = 'chapter-' + hashlib.sha256(title.encode()).hexdigest()[:12]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(title, key, level=0, closed=False)
            self.notify('TOCEntry', (0, title, self.page, key))


doc = Report(str(PDF), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
             topMargin=MARGIN, bottomMargin=MARGIN,
             title='TUBES I: Simulasi Antrian Perjalanan Bus',
             author='Ahmad Ibrahim (13523089); Carlo Angkisan (13523091)')
frame = Frame(MARGIN, MARGIN, W-2*MARGIN, H-2*MARGIN, id='body', leftPadding=0, rightPadding=0,
              topPadding=0, bottomPadding=0)
doc.addPageTemplates([PageTemplate(id='cover', frames=frame, onPage=cover),
                      PageTemplate(id='body', frames=frame, onPage=footer)])
story = []


def p(text, style='BodyID'):
    return Paragraph(escape(text.replace('<br/>', '\n')).replace('\n', '<br/>'), styles[style])


def body(text, style='BodyID'):
    story.append(p(text, style))


def section(text):
    story.append(p(text, 'SectionID'))


def chapter(text):
    story.extend([PageBreak(), p(text, 'ChapterID')])


def table(headers, rows, widths=None):
    data = [[p(str(x), 'CellID') for x in headers]]
    data += [[p(str(x), 'CellID') for x in row] for row in rows]
    if widths is not None:
        widths = [width * (W-2*MARGIN) / sum(widths) for width in widths]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), LIGHT),
        ('GRID', (0, 0), (-1, -1), .45, colors.black),
        ('TEXTCOLOR', (0, 0), (-1, 0), INK),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 7),
        ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LINEBELOW', (0, 0), (-1, 0), .8, BLUE),
        ('LINEBELOW', (0, 1), (-1, -1), .3, colors.black),
    ]))
    story.extend([t, Spacer(1, 8)])


def listing(path):
    section(path.relative_to(ROOT).as_posix())
    for i, line in enumerate(path.read_text().splitlines(), 1):
        prefix = f'{i:4}  '
        parts = textwrap.wrap(prefix + line.expandtabs(4), width=CODE_COLUMNS,
                              replace_whitespace=False, drop_whitespace=False,
                              subsequent_indent=' ' * len(prefix),
                              break_long_words=True, break_on_hyphens=False) or [prefix]
        for part in parts:
            story.append(Preformatted(part, styles['CodeID']))


raw = (OUT/'output.txt').read_text()
CODE_SIZE = styles['CodeID'].fontSize
CODE_COLUMNS = int((W - 2*MARGIN) / (0.6 * CODE_SIZE))


def metric(prefix):
    line = next(line for line in raw.splitlines() if line.startswith(prefix))
    return {k: float(v) for k, v in re.findall(r'(\w+)=(-?\d+(?:\.\d+)?)', line)}


def f(value):
    return f'{value:.3f}'.replace('.', ',')


def minutes(value):
    return f(value*60)


# The cover is drawn at measured reference positions by the page template.
story.extend([Spacer(1, 1), NextPageTemplate('body'), PageBreak(),
              p('DAFTAR ISI', 'ChapterID')])
toc = TableOfContents()
toc.dotsMinLevel = 0
toc.levelStyles = [ParagraphStyle(name='TOCID', fontName='ITBSerif', fontSize=12,
                                  leading=18, leftIndent=0, firstLineIndent=0,
                                  spaceBefore=8, textColor=INK)]
story.extend([toc, Spacer(1, 28)])
body('Petunjuk baca: deskripsi masalah terdapat pada Bab 1 dan dibatasi satu halaman. '
     'Bab 3 merangkum statistik (a)-(f) dalam menit; Lampiran B mempertahankan output '
     'mentah program dengan satuan jam. Source aplikasi dan SIMLIB disertakan lengkap.',
     'SmallID')

chapter('1. Deskripsi Masalah')
for text in (ROOT/'deskripsi.md').read_text().split('\n\n')[1:]:
    body(text.replace('→', '->'), 'CompactID')

chapter('2. Model dan Implementasi')
section('2.1 Parameter dan rute')
table(['Komponen', 'Nilai model'], [
    ['Rute bus', '3 -> 1 -> 2 -> 3, berlawanan arah jarum jam'],
    ['Jarak per ruas', '3 -> 1: 4,5 mil; 1 -> 2: 1 mil; 2 -> 3: 4,5 mil'],
    ['Waktu jalan per ruas', '9 menit; 2 menit; 9 menit (kecepatan 30 mil/jam)'],
    ['Kapasitas / minimum berhenti', '20 orang / 5 menit sejak tiba'],
    ['Kedatangan lokasi 1 / 2 / 3', 'Eksponensial independen; 14 / 10 / 24 orang per jam'],
    ['Waktu turun / naik', 'Uniform(16,24) / Uniform(15,25) detik per orang'],
    ['Tujuan dari lokasi 3', 'Terminal 1: 0,583; terminal 2: 0,417'],
    ['Horizon dan kondisi awal', '80 jam; antrian dan bus kosong; berangkat dari lokasi 3 pada t=0'],
], [145, W-96-145])
section('2.2 Kejadian dan transisi')
body('Simulasi memakai pendekatan next-event: SIMLIB mengambil kejadian terdekat dari '
     'kalender dan memajukan sim_time ke timestamp kejadian itu. Tidak digunakan '
     'perulangan time-step ataupun penundaan waktu nyata.')
table(['Kejadian', 'Perubahan keadaan'], [
    ['Kedatangan penumpang', 'Tentukan tujuan, masukkan ke antrian FIFO, jadwalkan kedatangan berikutnya. Jika bus sedang menunggu di lokasi yang sama sebelum deadline dan pelayanan idle, mulai naik.'],
    ['Bus tiba', 'Catat awal berhenti, jadwalkan deadline 5 menit, mulai menurunkan penumpang tujuan lokasi tersebut.'],
    ['Selesai turun', 'Keluarkan penumpang dari bus, catat waktu dalam sistem, lanjutkan turun atau mulai naik.'],
    ['Selesai naik', 'Masukkan penumpang ke bus; lanjutkan pelayanan selama kursi tersedia.'],
    ['Deadline berhenti', 'Jika pelayanan idle, berangkat; jika aktif, selesaikan pelayanan dan lanjutkan selama ada penumpang yang dapat naik.'],
    ['Bus berangkat', 'Catat waktu berhenti dan putaran bila berangkat dari lokasi 3; jadwalkan tiba di lokasi berikutnya.'],
], [125, W-96-125])
section('2.3 Penggunaan SIMLIB dan struktur data')
body('List 1-3 menyimpan antrian tiap lokasi; list 4 menyimpan penumpang bus menurut '
     'urutan selesai naik; list 5 membantu mengeluarkan penumpang dengan tujuan '
     'tertentu tanpa mengubah urutan penumpang lain. List 25 adalah kalender kejadian '
     'SIMLIB. Atribut penumpang mencakup ID, lokasi asal, tujuan, dan waktu kedatangan.')
table(['API SIMLIB', 'Peran'], [
    ['init_simlib / timing / event_schedule', 'Inisialisasi, pemilihan kejadian berikutnya, dan penjadwalan'],
    ['list_file / list_remove', 'Penyimpanan dan pengambilan penumpang FIFO'],
    ['expon / uniform / lcgrand', 'Distribusi kedatangan, pelayanan, dan pemilihan tujuan'],
    ['sampst', 'Statistik sampel delay, berhenti, putaran, dan waktu dalam sistem'],
    ['timest / filest', 'Statistik berbobot waktu untuk isi bus dan panjang antrian'],
], [205, W-96-205])
body('Stream 1, 2, dan 3 dipakai untuk kedatangan di lokasi masing-masing; stream 4 '
     'untuk turun, stream 5 untuk naik, dan stream 6 untuk tujuan dari lokasi 3. '
     'Default --seed 0 mempertahankan seed bawaan library. Semua waktu internal '
     'dihitung dalam jam.')
section('2.4 Definisi ukuran kinerja dan batas pengamatan')
body('Panjang antrian dan isi bus menggunakan rata-rata berbobot waktu: integral '
     'jumlah orang terhadap waktu dibagi 80 jam. Waktu tunggu dihitung sampai awal '
     'naik; waktu dalam sistem sampai selesai turun. Penumpang yang sedang naik '
     'berada dalam satu bucket pelayanan terpisah dan belum dihitung sebagai isi '
     'bus. Penumpang yang sedang turun tetap dihitung di bus sampai selesai.')
body('Tidak ada warm-up atau draining. Delay hanya disampel jika naik sudah dimulai; '
     'waktu dalam sistem hanya disampel jika turun selesai. Waktu berhenti dan '
     'putaran yang belum selesai pada horizon tidak masuk statistik durasi. '
     'Kejadian dengan timestamp sama mengikuti FIFO kalender SIMLIB. Hasil ini '
     'merupakan satu realisasi, bukan estimasi multi-replikasi dengan interval kepercayaan.')

chapter('3. Hasil Simulasi dan Pembahasan')
body('Tabel berikut diturunkan langsung dari hasil/output.txt untuk ./bus dengan '
     'horizon 80 jam dan --seed 0. Durasi diubah dari jam ke menit dan dibulatkan '
     'tiga angka desimal untuk memudahkan pembacaan. Output mentah dengan '
     'presisi program tersedia dalam Lampiran B.')
section('(a) Panjang antrian')
table(['Lokasi', 'Rata-rata (orang)', 'Maksimum (orang)'], [
    [str(i), f(metric(f'queue location {i}:')['avg']),
     str(int(metric(f'queue location {i}:')['max']))] for i in range(1,4)],
    [130,183,W-96-313])
section('(b) Waktu tunggu dalam antrian')
table(['Lokasi asal', 'Sampel', 'Rata-rata (menit)', 'Maksimum (menit)'], [
    [str(i), str(int(metric(f'delay origin {i}:')['n'])),
     minutes(metric(f'delay origin {i}:')['avg']),
     minutes(metric(f'delay origin {i}:')['max'])] for i in range(1,4)],
    [90,70,165,W-96-325])
section('(c) Jumlah penumpang di bus')
o = metric('occupancy:')
table(['Rata-rata berbobot waktu (orang)', 'Maksimum (orang)', 'Kapasitas'],
      [[f(o['avg']), str(int(o['max'])), '20 orang']], [245,145,W-96-390])
section('(d) Waktu berhenti bus pada setiap lokasi')
table(['Lokasi', 'Sampel', 'Rata-rata\n(menit)', 'Maksimum\n(menit)', 'Minimum\n(menit)'], [
    [str(i), str(int(metric(f'dwell location {i}:')['n'])),
     minutes(metric(f'dwell location {i}:')['avg']),
     minutes(metric(f'dwell location {i}:')['max']),
     minutes(metric(f'dwell location {i}:')['min'])] for i in range(1,4)],
    [65,65,125,125,W-96-380])
section('(e) Waktu satu putaran bus')
s = metric('loop_hours:')
table(['Putaran selesai', 'Rata-rata (menit)', 'Maksimum (menit)', 'Minimum (menit)'],
      [[str(int(s['n'])), minutes(s['avg']), minutes(s['max']), minutes(s['min'])]],
      [115,125,130,W-96-370])
section('(f) Waktu penumpang dalam sistem menurut lokasi asal')
table(['Asal', 'Sampel', 'Rata-rata\n(menit)', 'Maksimum\n(menit)', 'Minimum\n(menit)'], [
    [str(i), str(int(metric(f'system origin {i}:')['n'])),
     minutes(metric(f'system origin {i}:')['avg']),
     minutes(metric(f'system origin {i}:')['max']),
     minutes(metric(f'system origin {i}:')['min'])] for i in range(1,4)],
    [65,65,125,125,W-96-380])
section('3.1 Penumpang dan pengamatan yang belum selesai')
table(['Asal', 'Datang', 'Mulai naik', 'Selesai perjalanan', 'Belum selesai'], [
    [str(i), str(int(metric(f'origin {i}:')['arrivals'])),
     str(int(metric(f'origin {i}:')['boarding_started'])),
     str(int(metric(f'origin {i}:')['completed'])),
     str(int(metric(f'origin {i}:')['right_censored']))] for i in range(1,4)],
    [55,75,100,150,W-96-380])
inv = metric('end_inventory:')
cons = metric('conservation:')
body(f"Pada jam ke-80, {int(inv['queue'])} orang masih di antrian dan "
     f"{int(inv['onbus'])} orang masih di bus. Tidak ada penumpang yang sedang naik. "
     f"Konservasi penumpang: {int(cons['arrived'])} datang = "
     f"{sum(int(metric(f'origin {i}:')['completed']) for i in range(1,4))} selesai + "
     f"{int(inv['queue'])} di antrian + {int(inv['onbus'])} di bus. "
     'Satu putaran belum selesai pada horizon; seluruh pemberhentian yang telah dimulai '
     'pada run ini selesai sebelum horizon.')
section('3.2 Pembahasan')
body(f"Lokasi 3 memiliki rata-rata antrian terbesar, yaitu "
     f"{f(metric('queue location 3:')['avg'])} orang, tetapi waktu tunggu rata-rata "
     f"tertinggi terdapat di lokasi 1, yaitu "
     f"{minutes(metric('delay origin 1:')['avg'])} menit. Panjang antrian tidak dapat "
     'langsung dibandingkan sebagai waktu tunggu karena laju kedatangan dan jumlah '
     'penumpang yang diangkut setiap kunjungan berbeda antar lokasi.')
body(f"Waktu berhenti rata-rata terlama berada di lokasi 3, yaitu "
     f"{minutes(metric('dwell location 3:')['avg'])} menit. Pada lokasi ini, penumpang "
     'dari kedua terminal turun terlebih dahulu, lalu penumpang tujuan terminal naik. '
     'Mekanisme tersebut konsisten dengan kebutuhan pelayanan yang lebih besar di '
     'lokasi 3 pada hasil run ini.')
body(f"Bus mencapai kapasitas 20 orang dan memiliki rata-rata isi "
     f"{f(o['avg'])} orang. Rata-rata putaran adalah {minutes(s['avg'])} menit, "
     'lebih besar daripada batas bawah 35 menit, yaitu 20 menit perjalanan ditambah '
     'tiga pemberhentian minimum 5 menit. Selisihnya berasal dari pelayanan yang '
     'memperpanjang pemberhentian.')
body('Statistik penumpang yang belum selesai tidak diperlakukan sebagai nol. Karena '
     'hanya perjalanan yang selesai yang masuk statistik waktu dalam sistem, '
     'hasilnya bersyarat pada penyelesaian sebelum horizon. Kesimpulan kinerja '
     'jangka panjang atau rekomendasi penambahan bus memerlukan replikasi tambahan '
     'dan analisis ketidakpastian; keduanya tidak diklaim dari satu run ini.')

chapter('4. Verifikasi dan Panduan Demo')
section('4.1 Pengujian yang dijalankan')
table(['Pemeriksaan', 'Hasil dan cakupan'], [
    ['make test', 'PASS: output deterministik, konservasi, kapasitas, minimum berhenti, batas putaran, horizon, dan seed offset'],
    ['AddressSanitizer + UBSan', 'Eksekusi 80 jam tidak melaporkan error; deteksi leak dimatikan pada runtime Apple'],
    ['Audit trace independen', '19.771 baris event diperiksa: FIFO antrian, FIFO turun sesuai tujuan, kapasitas, tidak ada pelayanan bersamaan, konservasi per event, dan minimum berhenti'],
    ['Rekonsiliasi time-average', 'Integrasi ulang trace sesuai dengan rata-rata antrian dan isi bus yang dicetak SIMLIB'],
    ['Batas sumber / hasil', 'Output ./bus sama dengan hasil/output.txt; SHA-256 source dan output dicatat di bawah'],
], [155,W-96-155])
body('Library SIMLIB asli dipertahankan. Compiler dapat menampilkan dua warning '
     'strict-prototypes pada deklarasi lama init_simlib dan timing di vendor/simlib.c. '
     'Warning tersebut dibedakan dari error atau kegagalan tes. Pengujian membantu '
     'memeriksa implementasi, tetapi tidak membuktikan kebenaran seluruh interpretasi '
     'model untuk setiap kemungkinan kondisi.', 'SmallID')
section('4.2 Perintah menjalankan')
for line in ['make', 'make test', './bus', './bus --hours 2 --seed 7 --trace hasil/demo-events.csv']:
    story.append(Preformatted(line, styles['CodeID']))
story.append(Spacer(1,12))
body('Gunakan ./bus untuk mendemokan run yang sama dengan laporan. Opsi --hours '
     'mengubah horizon, --seed menambahkan offset ke seed stream, dan --trace '
     'menyimpan kejadian dalam CSV tanpa mengubah hasil simulasi. Paket demo '
     'menyertakan library sehingga tidak perlu mengunduh SIMLIB saat presentasi.')
section('4.3 Urutan penjelasan saat demo')
body('1. Jelaskan rute, laju kedatangan, kapasitas, dan aturan berhenti.\n'
     '2. Tunjukkan penggunaan kalender kejadian dan antrian SIMLIB pada bus.c.\n'
     '3. Compile dan jalankan ./bus. Cocokkan statistik (a)-(f) dengan Bab 3.\n'
     '4. Jelaskan mengapa masih ada penumpang pada jam ke-80 dan bagaimana mereka '
     'diperhitungkan dalam konservasi.\n'
     '5. Jalankan make test dan tunjukkan status PASS.')
digest_block = [p('4.4 Identitas source dan output', 'SectionID')]
for name in ['bus.c', 'hasil/output.txt']:
    digest_block.append(p(name, 'SmallID'))
    digest_block.append(Preformatted(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),
                                     styles['CodeID']))
    digest_block.append(Spacer(1, 10))
story.append(KeepTogether(digest_block))

chapter('Daftar Pustaka')
body('Law, Averill M. (2014). Simulation Modeling and Analysis. Edisi kelima. '
     'McGraw-Hill Education. Soal 2.38 dan Gambar 2.72, halaman cetak 179-180.')
body('yusufRahmatullah. simlib. Mirror source SIMLIB C: '
     'https://github.com/yusufRahmatullah/simlib. Commit sumber: '
     '79344790237cabc435ce33d1a14ec26c54ae25b9.', 'SmallID')
body('Header simlib.c menyatakan adaptasi SUPERSIMLIB yang ditulis Gregory Glockner. '
     'Source library dan atribusinya dipertahankan dalam Lampiran C. Library '
     'tidak diklaim sebagai karya kelompok. Buku lengkap tidak disertakan dalam '
     'paket demo atau repository.')

chapter('Lampiran A. Source Code Aplikasi')
body('Source berikut adalah kode yang digunakan untuk menghasilkan output laporan. '
     'Nomor baris dan pembungkusan baris panjang hanya untuk keterbacaan PDF. '
     'File asli tersedia dalam repository dan ZIP.', 'SmallID')
listing(ROOT/'bus.c')
listing(ROOT/'Makefile')

chapter('Lampiran B. Output Mentah Program')
body('Perintah: ./bus. Durasi dalam output mentah menggunakan satuan jam; '
     'angka tidak diubah dari hasil/output.txt.', 'SmallID')
for line in raw.splitlines():
    for part in textwrap.wrap(line, width=CODE_COLUMNS, replace_whitespace=False,
                              drop_whitespace=False, break_long_words=True,
                              break_on_hyphens=False) or ['']:
        story.append(Preformatted(part, styles['CodeID']))

chapter('Lampiran C. Source Code SIMLIB')
for name in ['simlib.h','simlibdefs.h','simlib.c']:
    listing(ROOT/'vendor'/name)

chapter('Lampiran D. Source Code Pengujian')
listing(ROOT/'tests.c')

doc.multiBuild(story)
pdf = pymupdf.open(PDF)
text = '\n'.join(page.get_text() for page in pdf)
assert 'Carlo Angkisan' in pdf[0].get_text() and '13523091' in pdf[0].get_text()
assert len(pdf.get_toc()) == 9
entries = pdf.get_toc()
assert entries[1][2] - entries[0][2] == 1, 'Description must remain one page'
for _, title, page_number in entries:
    assert title in pdf[page_number-1].get_text(), ('TOC mismatch', title)
assert all(abs(a-b) < 0.01 for a, b in zip(
    pdf[0].get_image_info()[0]['bbox'],
    (217.5, 249.9508, 378.0, 410.4508))), 'Logo differs from measured reference'
assert sum('1. Deskripsi Masalah' in page.get_text() for page in pdf) == 2
for i, page in enumerate(pdf):
    assert page.get_text().strip(), ('blank page', i+1)
    for block in page.get_text('blocks'):
        assert block[0] >= 0 and block[2] <= W+1 and block[3] <= H+1, (i+1, block)
for label in ['(a) Panjang antrian','(b) Waktu tunggu','(c) Jumlah penumpang',
              '(d) Waktu berhenti','(e) Waktu satu putaran','(f) Waktu penumpang']:
    assert label in text, label
# Layout quality gates: one type scale, no cramped or near-empty pages.
sizes = {round(s['size'], 1) for page in pdf
         for b in page.get_text('dict')['blocks'] if b['type'] == 0
         for l in b['lines'] for s in l['spans']}
assert sizes <= {8.5, 10.0, 11.0, 12.0, 14.0}, f'unexpected font sizes {sizes}'
line_counts = []
for i, page in enumerate(pdf):
    n = sum(1 for b in page.get_text('dict')['blocks'] if b['type'] == 0 for _ in b['lines'])
    line_counts.append((i+1, n))
    if i + 1 < len(pdf):
        # Chapter-end pages are legitimately short; guard only against orphan/blank-ish pages.
        assert n >= 5, f'near-empty page {i+1} has only {n} lines'
    # The centred page number lives below the text frame on purpose; measure body content only.
    body_blocks = [b for b in page.get_text('blocks')
                   if b[4].strip() and b[1] < H - MARGIN]
    deepest = max(b[3] for b in body_blocks)
    assert deepest <= H - MARGIN + 2, f'page {i+1} runs past the bottom margin ({deepest:.1f})'
    for block in body_blocks:
        assert block[0] >= MARGIN - 1.5, f'page {i+1} starts left of the margin ({block[0]:.1f})'
        assert block[2] <= W - MARGIN + 1.5, f'page {i+1} crosses the right margin ({block[2]:.1f})'
print('page line counts:', line_counts)
for i in range(min(9,len(pdf))):
    pdf[i].get_pixmap(matrix=pymupdf.Matrix(1.2,1.2)).save(OUT/f'review-page-{i+1}.png')
names = ['bus.c','tests.c','Makefile','README.md','deskripsi.md',
         'vendor/simlib.c','vendor/simlib.h','vendor/simlibdefs.h',
         'hasil/output.txt','hasil/TUBES-I-Simulasi-Bus-13523089.pdf']
archive = OUT/'TUBES-I-Paket-Demo-13523089.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for name in names:
        z.write(ROOT/name,'tubes1-bus/'+name)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert z.read('tubes1-bus/hasil/TUBES-I-Simulasi-Bus-13523089.pdf') == PDF.read_bytes()
print('PDF:', PDF)
print('Pages:', len(pdf))
print('TOC:', pdf.get_toc())
print('ZIP verified:', archive)
