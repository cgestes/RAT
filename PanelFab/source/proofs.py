"""Raster and actual-size PDF proofs drawn from re-read fabrication geometry."""
import math
import re
from collections import Counter
import cairocffi as cairo
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader
from svg_geometry import U, BLACK, CU, GOLD, WHITE

PAPER='#e9e7df'


def contours(r):
    for p in r.each_merged():
        yield [(v.x/U,v.y/U) for v in p.each_point_hull()]
        for i in range(p.holes()):
            yield [(v.x/U,v.y/U) for v in p.each_point_hole(i)]


def materials(face):
    return [(CU,face['Cu']),(GOLD,face['Cu']&face['Mask']),(WHITE,face['SilkS'])]


def color(ctx,value):
    ctx.set_source_rgb(*(v/255 for v in bytes.fromhex(value[1:])))


def render(ctx,face,m,back=False):
    w,h=m['width_mm'],m['height_mm']
    color(ctx,BLACK);ctx.rectangle(0,0,w,h);ctx.fill()
    color(ctx,PAPER)
    for hole in m['holes']:
        x=w-hole['x'] if back else hole['x']
        ctx.new_sub_path();ctx.arc(x,hole['y'],hole['diameter']/2,0,2*math.pi)
    ctx.fill()
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    for col,r in materials(face):
        color(ctx,col)
        for points in contours(r):
            ctx.move_to(*points[0])
            for xy in points[1:]:ctx.line_to(*xy)
            ctx.close_path()
        ctx.fill()


def preview(faces,m,path):
    w,h=m['width_mm'],m['height_mm']
    scale=9
    surface=cairo.ImageSurface(cairo.FORMAT_RGB24,round((2*w+24)*scale),round((h+26)*scale))
    ctx=cairo.Context(surface);color(ctx,PAPER);ctx.paint()
    ctx.scale(scale,scale)
    def label(x,y,text,size=2.6):
        color(ctx,BLACK);ctx.select_font_face('Helvetica',0,cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(size);ctx.move_to(x,y);ctx.show_text(text)
    label(7,7,m['title']+'  /  REV A  /  GERBER PROOF',2.8)
    for i,face in enumerate(faces):
        x=7+i*(w+10)
        ctx.save();ctx.translate(x,12);render(ctx,face,m,back=i==1);ctx.restore()
        label(x,h+18,'FRONT / Cu + Au + INK' if i==0 else 'REAR / INK',1.8 if w<30 else 2.4)
    label(7,h+23,f'Gerber readback / {len(m["holes"])} non-plated holes / simulated finishes',1.55 if w<30 else 2.05)
    surface.write_to_png(str(path))


def draw_pdf(c,face,m,x,top,drill=False):
    w,h=m['width_mm'],m['height_mm']
    c.saveState();c.translate(x*mm,A4[1]-top*mm);c.scale(mm,-mm)
    c.setFillColor(HexColor('#ffffff' if drill else BLACK))
    c.setStrokeColor(HexColor(BLACK));c.setLineWidth(.12)
    c.rect(0,0,w,h,stroke=int(drill),fill=1)
    if not drill:
        for col,r in materials(face):
            c.setFillColor(HexColor(col));p=c.beginPath()
            for pts in contours(r):
                p.moveTo(*pts[0])
                for v in pts[1:]:p.lineTo(*v)
                p.close()
            c.drawPath(p,stroke=0,fill=1,fillMode=0)
    for i,hole in enumerate(m['holes']):
        xx,y,d=hole['x'],hole['y'],hole['diameter']
        c.setFillColor(HexColor('#ffffff'));c.setStrokeColor(HexColor('#555555'));c.setLineWidth(.11)
        c.circle(xx,y,d/2,stroke=int(drill),fill=1)
        if drill:
            c.setLineWidth(.08);c.line(xx-.65,y,xx+.65,y);c.line(xx,y-.65,xx,y+.65)
    c.restoreState()


def print_proof(faces,m,path):
    c=Canvas(str(path),pagesize=A4,pageCompression=1,invariant=1)
    c.setTitle(m['title']+' - Rev A - actual-size fabrication proof')
    c.setAuthor('MODUL.ARCORE / TOIL circuit')
    c.setViewerPreference('PrintScaling','None')
    w,h=m['width_mm'],m['height_mm']
    left=18;right=192
    panel_left=(210-2*w-18)/2
    def text(x,y,s,size=8.5,bold=False,col=BLACK):
        c.setFillColor(HexColor(col));c.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
        c.drawString(x*mm,A4[1]-y*mm,s)
    def line(x1,y1,x2,y2,width=.16):
        c.setStrokeColor(HexColor('#777970'));c.setLineWidth(width*mm)
        c.line(x1*mm,A4[1]-y1*mm,x2*mm,A4[1]-y2*mm)
    text(left,15,'MODUL.ARCORE   /   TOIL CIRCUIT',8.5,True)
    text(right-38,15,f'{m["hp"]} HP   /   REV A',8.5,True,CU)
    line(left,20,right,20,.25)
    text(left,32,m['title'],25,True)
    text(left,40,'Print on A4 at 100% / Actual size. Disable Fit to page. Measure the 100 mm rule.',8.8)
    draw_pdf(c,faces[0],m,panel_left,48)
    draw_pdf(c,faces[0],m,panel_left+w+18,48,True)
    text(left,184,'FRONT / FROM EXPORTED GERBERS',8.2,True)
    text(112,184,f'{len(m["holes"])} HOLES / FIT TEMPLATE',8.2,True)
    text(left,190,f'{w:.5f} x {h:.5f} mm',8,False,'#555850')
    text(112,190,'Origin: upper-left. All holes non-plated.',8,False,'#555850')
    line(left,196,right,196)
    text(left,204,'HOLE DIAMETERS',9,True)
    rows=[(k,d,count) for (k,d),count in sorted(Counter((h['kind'],h['diameter']) for h in m['holes']).items())]
    for i,(label,d,count) in enumerate(rows):
        col=i//3;row=i%3
        x=left+col*93
        text(x,212+row*6,f'{label:<15}  {d:.3f} mm   x {count}',8.5)
    text(left,236,'FINISH: black FR-4, clear mask, ENIG gold and white ink. Nominal 1.6 mm / 2 layers / 1 oz.',8.3)
    text(left,242,'Large holes (over 6.35 mm) have milling tolerances. Check the actual pots and toggle fit.',8.3)
    note={'clonk':'Gate jack LEFT / LED RIGHT: follows the panel and control PCB, correcting the table labels.',
          'wavefolder':'Custom mount pitch: 19 mm. Use sliding nuts or check the actual rail before ordering.',
          'wavefreaker':'New 12 HP frame; source control layout shifted +4.36 mm in X. Confirm openings on hardware.',
          'rat':'MIX pot holes corrected +0.459 mm in X to match both control-PCB versions.'}[m['slug']]
    text(left,248,note,8.0)
    line(left,255,right,255)
    text(left,263,'100 mm scale',9,True)
    for i in range(101):
        tick=4 if i%10==0 else 2.5 if i%5==0 else 1.2
        line(left+i,273,left+i,273-tick,.17 if i%5==0 else .09)
    line(left,273,left+100,273,.22)
    text(left+109,273,'1 : 1',15,True,CU)
    text(left,285,'Check rail screws and component fit with this template before ordering.',8.3,False,'#555850')
    c.showPage();c.save()


def check_proof(path,m):
    pdf=PdfReader(path)
    assert len(pdf.pages)==1
    page=pdf.pages[0]
    assert abs(float(page.mediabox.width)/mm-210)<.001
    assert abs(float(page.mediabox.height)/mm-297)<.001
    data=page.get_contents().get_data()
    rects=re.findall(rb'n 0 0 ([.\d]+) ([.\d]+) re ',data)
    assert len(rects)==2,rects
    for w,h in rects:
        assert abs(float(w)-m['width_mm'])<.0001 and abs(float(h)-m['height_mm'])<.0001
    matrices=re.findall(rb'([.\d]+) 0 0 (-[.\d]+) ([.\d]+) ([.\d]+) cm',data)
    assert len(matrices)==2
    for sx,sy,*_ in matrices:
        assert abs(float(sx)/mm-1)<.00001 and abs(float(sy)/mm+1)<.00001
    assert pdf.trailer['/Root']['/ViewerPreferences']['/PrintScaling']=='/None'
