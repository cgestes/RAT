"""Outlined MODUL.ARCORE panel artwork. Dimensions are millimetres."""
from html import escape
from math import sin, cos, pi
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

BLACK, CU, GOLD, WHITE = '#101112', '#b7663e', '#f2c168', '#f7f5eb'
FONT = Path('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf')


def n(v): return f'{v:.5f}'.rstrip('0').rstrip('.')


def path(d, col=CU, width=.24, fill='none'):
    return f'<path d="{d}" stroke="{col}" stroke-width="{n(width)}" fill="{fill}"/>'


def line(x1,y1,x2,y2,col=CU,width=.24):
    return path(f'M{n(x1)} {n(y1)}L{n(x2)} {n(y2)}',col,width)


def circle(x,y,r,col=CU,width=.24,fill='none'):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" stroke="{col}" stroke-width="{n(width)}" fill="{fill}"/>'


def rect(x,y,w,h,fill=BLACK,col='none',width=0):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}" stroke="{col}" stroke-width="{n(width)}"/>'


def curve(points):
    return ''.join(('M' if i==0 else 'L')+f'{n(x)} {n(y)}' for i,(x,y) in enumerate(points))


def polar(x,y,r,a): return x+r*cos(a),y+r*sin(a)


class Lettering:
    def __init__(self):
        font=TTFont(FONT)
        self.glyphs,self.cmap,self.units=font.getGlyphSet(),font.getBestCmap(),font['head'].unitsPerEm

    def label(self,text,x,y,size=3.15,col=WHITE,maxwidth=None):
        pieces=[]; advance=0
        for ch in text:
            name=self.cmap.get(ord(ch),'.notdef')
            pen=SVGPathPen(self.glyphs);self.glyphs[name].draw(pen)
            pieces.append(f'<path transform="translate({advance} 0)" d="{pen.getCommands()}"/>')
            advance+=self.glyphs[name].width
        sy=size/self.units;sx=min(sy,maxwidth/advance) if maxwidth else sy
        return (f'<g aria-label="{escape(text)}" fill="{col}" stroke="none" '
                f'transform="translate({n(x-advance*sx/2)} {n(y)}) scale({sx:.8f} {-sy:.8f})">'
                +''.join(pieces)+'</g>')


def labels(m):
    """Keep every functional legend separate from the decorative line field."""
    slug=m['slug'];w=m['width_mm'];result=[]
    for h in m['holes']:
        k,x,y=h['kind'],h['x'],h['y']
        if k=='Pot':
            yy=y+10.55
            if slug=='clonk' and h['label']=='MOD LEVEL': yy=y-10.0
            result.append((h['label'],x,yy,3.15,WHITE,16.3))
        elif k=='Toggle':
            if slug=='wavefreaker':
                result.extend([('SHAPER',x,y-6.1,2.95,WHITE,12),('MODE',x,y+7.0,2.95,WHITE,11)])
            else:result.append((h['label'],x,y-6.1,2.65,WHITE,15.2))
        elif k=='Jack':
            if slug=='wavefreaker' and 'CV' in h['label']:
                result.append((h['label'][-1],x+7.0,y+.9,2.8,GOLD,2.5))
            else:
                result.append((h['label'],x,y-5.8,3.05,WHITE,16))
        elif k=='LED':
            result.append((h['label'],x,y+5.25,2.65,WHITE,10.5))
    if slug=='wavefreaker':
        result.extend([('SHAPE CV',w/2+18,64.7,2.8,WHITE,12.7),('STEP CV',w/2+18,94.7,2.8,WHITE,12.7)])
    return result


def background(m):
    w=m['width_mm'];c=w/2;s='';slug=m['slug']
    if slug=='clonk':
        # A struck metal diaphragm. Regularly spaced contours survive etching.
        for j in range(19):
            r=10.4+j*.48
            s+=path(curve([(c+(r+1.6*sin(3*a))*cos(a),44+(r+1.6*sin(3*a))*sin(a))
                          for a in [i*2*pi/240 for i in range(241)]]),GOLD if j in [0,9,18] else CU,.23)
        # Parallel shock fronts and a central spring / hammer silhouette.
        for j in range(9):
            yy=62.7+j*.50
            s+=path(curve([(x,yy+1.15*sin((x-c)*.16)) for x in [4+i*(w-8)/110 for i in range(111)]]),WHITE if j==4 else CU,.22)
        s+=rect(c-3.4,69.0,6.8,1.8,GOLD)+rect(c-1.0,67.1,2,1.9,CU)
        for j in range(9):
            s+=path(f'M{n(c-4.8)} {n(78+j*.5)}l3.2 -.8h3.2l3.2 .8',GOLD if j==4 else CU,.23)
        for side in [-1,1]:
            x=c+side*24.4
            s+=path(f'M{n(x)} 16V108h{n(-side*3)}',CU,.30)
            for y in [38,62,81,106]:s+=line(x,y,x-side*1.7,y,GOLD,.35)
    elif slug=='wavefolder':
        # A continuous folded ribbon, revealed between the three controls.
        for j in range(15):
            xx=8.51+j*.57
            pts=[(xx+6.6*sin((y-10)*pi/25)**3,y) for y in [14+i*.36 for i in range(283)]]
            s+=path(curve(pts),GOLD if j in [0,7,14] else WHITE if j in [3,11] else CU,.215)
        for y in [38.3,63.3,88.3]:
            for j in range(5):
                s+=path(f'M3.1 {n(y+j*.52)}h4.2l3.3 -2.1l3.7 4.2l3.3 -2.1h4.2',GOLD if j==2 else CU,.23)
        s+=line(1.7,14,1.7,117,CU,.26)+line(w-1.7,14,w-1.7,117,CU,.26)
    elif slug=='wavefreaker':
        # Smooth oscillations become stepped bands across the instrument.
        for j in range(21):
            y=31.8+j*.48
            pts=[]
            for i in range(181):
                x=3+(w-6)*i/180
                mix=min(1,max(0,(x-26)/25))
                smooth=2.4*sin((x-3)*.22)
                stepped=2.4*(1 if sin((x-3)*.22)>0 else -1)
                pts.append((x,y+smooth*(1-mix)+stepped*mix))
            s+=path(curve(pts),GOLD if j in [0,10,20] else WHITE if j in [5,15] else CU,.22)
        # A small segmented converter on the right, with two subharmonic buses.
        x=c+18
        s+=rect(x-5.5,31.0,11,23.5,BLACK,CU,.32)
        for j in range(7):
            s+=path(f'M{n(x-4.1)} {n(34+j*2.7)}h2.5v-1.2h3.2v2.4h2.5',GOLD if j%3==0 else CU,.25)
        for j in range(9):
            y=56.8+j*.48
            s+=path(curve([(x,y+1.05*sin(x*.32)) for x in [4+i*34/120 for i in range(121)]]),GOLD if j==4 else CU,.22)
        for j in range(8):
            y=82.2+j*.48
            s+=path(curve([(x,y+1.05*sin(x*.16)) for x in [4+i*34/120 for i in range(121)]]),GOLD if j==3 else CU,.22)
        for y in [60.2,90.2]:
            s+=path(f'M{n(c+10.9)} {n(y+27.9)}V{n(y)}h14.2v27.9',CU,.28)
    elif slug=='rat':
        # Twin serrated jaws: complementary, electrically independent channels.
        for side in [-1,1]:
            for j in range(12):
                x=c+side*(3.5+j*.48)
                pts=[(x+side*(3.0*sin((y-11)*pi/25)**3),y) for y in [14+i*.33 for i in range(304)]]
                s+=path(curve(pts),GOLD if j in [0,11] else WHITE if j==5 else CU,.22)
            for y in [38.5,63.5,88.4]:
                x=11 if side==-1 else 29
                for j in range(5):
                    s+=path(f'M{n(x-5.8)} {n(y+j*.50)}h2.4l1.7 -1.7l1.7 3.4l1.7 -3.4l1.7 1.7h2.4',GOLD if j==2 else CU,.23)
        for x in [2,38]:
            s+=line(x,14,x,117,CU,.28)
            for y in [38,63,88]:s+=line(x-.6,y,x+.6,y,GOLD,.4)
    return s


def artwork(m):
    if m['slug']=='chordseq':
        from chordseq_art import artwork as chord_artwork
        return chord_artwork(m)
    w,h=m['width_mm'],m['height_mm'];c=w/2;slug=m['slug'];t=Lettering()
    legends=labels(m)
    quiet=rect(0,0,w,h,'white')+rect(0,0,w,13.7,'black')+rect(0,118,w,h-118,'black')
    for hole in m['holes']:
        radius={'Pot':8.65,'Jack':5.0,'Toggle':4.8,'LED':2.8,'Mount':3.0}[hole['kind']]
        quiet+=circle(hole['x'],hole['y'],radius,'none',0,'black')
    for txt,x,y,size,col,mw in legends:
        quiet+=rect(x-mw/2-.45,y-size*.77-.4,mw+.9,size*.77+.95,'black')
    s=rect(0,0,w,h)
    s+='<g mask="url(#quiet)">'+background(m)+'</g>'
    if slug=='wavefolder':
        s+=t.label('WAVE',c,7.3,5.6,WHITE,20.2)+t.label('FOLDER',c,12.0,5.6,WHITE,20.2)
    elif slug=='wavefreaker':
        s+=t.label('WAVEFREAKER',c,9.3,6.3,WHITE,44.2)
    else:
        s+=t.label(m['title'],c,9.5,8,WHITE,30 if slug=='clonk' else 19)
        for side in [-1,1]:
            x=c+side*(19.8 if slug=='clonk' else 13.3)
            s+=path(f'M{n(x)} 6v3.5h{n(side*3)}',CU,.3)
            for j in range(3):s+=circle(x+side*j*.85,11.1,.20,'none',0,GOLD)
    # Dials, collars and ticks share one mechanical language across the family.
    for hole in m['holes']:
        x,y,k=hole['x'],hole['y'],hole['kind']
        if k=='Pot':
            s+=path(curve([polar(x,y,7.9,(135+i*270/90)*pi/180) for i in range(91)]),CU,.26)
            s+=circle(x,y,5.45,GOLD,.27)
            for j in range(11):
                a=(135+j*27)*pi/180
                s+=line(*polar(x,y,7.15,a),*polar(x,y,8.15 if j%5==0 else 7.65,a),GOLD if j%5==0 else CU,.25)
        elif k=='Jack':
            s+=circle(x,y,4.55,GOLD,.29)
            if hole['label'] in ['OUT','OUT 1','OUT 2','AD OUT','MOD OUT']:
                s+=path(curve([polar(x,y,5.0,(200+i*140/40)*pi/180) for i in range(41)]),CU,.24)
        elif k=='Toggle': s+=circle(x,y,4.25,GOLD,.30)
        elif k=='LED':s+=circle(x,y,2.15,GOLD,.28)+circle(x,y,2.63,CU,.23)
        elif k=='Mount':s+=circle(x,y,2.16,CU,.26)
    for txt,x,y,size,col,mw in legends:s+=t.label(txt,x,y,size,col,mw)
    # Small serial motifs and circuit attribution are part of the panel itself.
    s+=t.label('MODUL.ARCORE',c,122.4,3.6,WHITE,min(24,w-5))
    s+=t.label(f'TOIL / {m["hp"]} HP',c,126.3,2.7,CU,min(18,w-8))
    for side in [-1,1]:
        if w>30:
            x=c+side*14
            s+=line(x,120.4,x+side*2.6,120.4,GOLD,.27)
            s+=circle(x+side*3.4,120.4,.32,'none',0,GOLD)
    defs=f'<defs><mask id="quiet">{quiet}</mask></defs>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">'
            f'<title>{escape(m["title"])} / {escape(m["tagline"])}</title>'+defs+
            '<g stroke-linecap="round" stroke-linejoin="round">'+s+'</g></svg>')


def rear_artwork(m):
    w,h=m['width_mm'],m['height_mm'];t=Lettering()
    if m['slug']=='chordseq':
        s=rect(0,0,w,h)+t.label('CHORDSEQ / THONK / REV A',w/2,120.8,3.8,WHITE,38)
        s+=t.label('MODUL.ARCORE / TOIL / TIMMJN',w/2,125.7,3.0,WHITE,39)
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{s}</svg>'
    s=rect(0,0,w,h)+t.label('MODUL.ARCORE',w/2,122.4,3.6,WHITE,min(24,w-5))
    s+=t.label(f'TOIL / {m["hp"]} HP',w/2,126.3,2.7,WHITE,min(18,w-8))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{s}</svg>'


def hardware(m,prefix):
    defs=f'''<defs><radialGradient id="{prefix}knob" cx="35%" cy="20%"><stop stop-color="#3b3e40"/><stop offset=".8" stop-color="#191b1d"/><stop offset="1" stop-color="#080a0b"/></radialGradient>
    <linearGradient id="{prefix}metal" x2="1" y2="1"><stop stop-color="#eeeee6"/><stop offset=".25" stop-color="#868c87"/><stop offset=".5" stop-color="#dcdfd5"/><stop offset=".8" stop-color="#747a72"/><stop offset="1" stop-color="#b9bfb1"/></linearGradient></defs>'''
    s='';pot=0
    for h in m['holes']:
        x,y,k=h['x'],h['y'],h['kind']
        s+=f'<g class="component {k.lower()}"><title>{escape(h.get("label",k))}</title>'
        metal=f'url(#{prefix}metal)'
        if k=='Pot':
            s+=circle(x,y+.4,6.65,'none',0,'#050606')+circle(x,y,6.3,'#454a45',.18,f'url(#{prefix}knob)')
            for j in range(36):s+=line(*polar(x,y,5.75,j*pi/18),*polar(x,y,6.15,j*pi/18),'#43473f',.15)
            s+=circle(x,y,5.3,'#464b44',.16,'#222628')+circle(x,y,4.65,'#131815',.15,'#2b2e2f')
            a=[-2.1,-.8,-1.3,-2.5,-1.55,-.4,-1.0][pot%7];pot+=1
            s+=line(*polar(x,y,3.45,a),*polar(x,y,5.65,a),WHITE,.48)
        elif k=='Jack':
            s+=circle(x,y+.3,4.7,'none',0,'#080909')
            s+=path(curve([polar(x,y,4.5,pi/6+i*pi/3) for i in range(7)])+'Z','#7e817b',.15,metal)
            s+=circle(x,y,3.55,'#363a34',.26,'#caccc4')+circle(x,y,2.95,'#f3f1e7',.18,'#565952')+circle(x,y,2.35,'#171a17',.38,'#080909')
        elif k=='Toggle':
            s+=path(curve([polar(x,y,3.7,pi/6+i*pi/3) for i in range(7)])+'Z','#7a8175',.2,metal)
            s+=circle(x,y,2.45,'#40433c',.3,'#777c72')+circle(x,y,1.55,'#151713',.4,'#191b17')
            s+=path(f'M{n(x-.4)} {n(y-.95)}l3.35 -.3q1.6 1.1 .15 2.2l-3.5 -.15Z','#81857a',.2,metal)
        elif k=='LED':
            lit=h.get('lit',True)
            s+=circle(x,y,1.51,'#4e3318',.12,'#ba752a' if lit else '#3f2a1a')+circle(x,y,1.1,'none',0,'#f2bf59' if lit else '#53341d')+circle(x-.35,y-.4,.35,'none',0,'#fff5cd' if lit else '#8b5a2c')
        elif k=='Button':
            s+=circle(x,y+.2,2.85,'none',0,'#050606')+circle(x,y,2.65,'#80877d',.18,metal)
            s+=circle(x,y,2.12,'#141813',.22,'#363c35')+circle(x-.25,y-.35,1.55,'none',0,'#454d42')
        else:
            s+=circle(x,y,2.65,'#7c8079',.15,metal)+circle(x,y,1.85,'#777c73',.2,'#acb0a5')
            s+=line(x-.9,y,x+.9,y,'#35392f',.45)+line(x,y-.9,x,y+.9,'#35392f',.45)
        s+='</g>'
    return defs+'<g class="hardware" stroke-linecap="round" stroke-linejoin="round">'+s+'</g>'
