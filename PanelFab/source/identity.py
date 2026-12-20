"""Outlined signature and visible circuit credits, with plot-level checks.

The three gold dots, DIN wordmark and gold trace follow Blanks de dingue.
Generation needs DIN Condensed Bold; rebuilding uses the supplied outlined SVG.
"""
from pathlib import Path
from html import escape
import json
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from klayout import db
from svg_geometry import U, load_svg, region, WHITE, GOLD
from shapely import box


def generate(root,m):
    font=TTFont('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf')
    glyphset=font.getGlyphSet();cmap=font.getBestCmap();em=font['head'].unitsPerEm
    w,h=m['width_mm'],m['height_mm'];items=[];parts=[]
    def label(text,x,y,size,width):
        glyphs=[];gap=.23;space=.7
        for ch in text:
            if ch==' ':continue
            glyph=glyphset[cmap[ord(ch)]];pen=SVGPathPen(glyphset);glyph.draw(pen)
            bounds=BoundsPen(glyphset);glyph.draw(bounds)
            glyphs.append((ch,pen.getCommands(),bounds.bounds))
        total=sum(b[2]-b[0] for _,_,b in glyphs)
        sy=size/em
        width=min(width,total*sy+gap*(len(glyphs)-1)+space*text.count(' '))
        sx=(width-gap*(len(glyphs)-1)-space*text.count(' '))/total
        left=x-width/2;cursor=left;paths=[];index=0
        for ch in text:
            if ch==' ':cursor+=space;continue
            _,d,b=glyphs[index];index+=1
            xx=cursor-b[0]*sx
            paths.append(f'<path d="{d}" transform="translate({xx:.8f} {y:.8f}) scale({sx:.10f} {-sy:.10f})"/>')
            cursor+=(b[2]-b[0])*sx+gap
        top=y-max(b[3] for _,_,b in glyphs)*sy
        parts.append(f'<g aria-label="{escape(text)}" fill="{WHITE}">'+''.join(paths)+'</g>')
        items.append({'text':text,'box_mm':[left-.18,top-.18,left+width+.18,y+.18],
                      'characters':''.join(text.split()),'counters':[2 if c=='B' else int(c in 'ODARQP') for c in ''.join(text.split())]})
    narrow=w<30;chord=m['slug']=='chordseq'
    cx=30.5 if chord else w/2
    by=126.0 if chord else 121.9 if narrow else 122.25
    bw=14.2 if narrow else 19.0
    label('MODUL.ARCORE',cx,by,3.55 if not narrow else 3.2,bw)
    dx=cx-bw/2-(1.4 if narrow else 2.0)
    mid=by-1.25
    for j in [-1,0,1]:parts.append(f'<circle cx="{dx}" cy="{mid+j*(.9 if narrow else 1.15)}" r="{.32 if narrow else .40}" fill="{GOLD}"/>')
    x=cx+bw/2+.8
    parts.append(f'<path d="M{x} {by-.55}h{1.0 if narrow else 1.7}l{.8 if narrow else 1.25} {-1.0 if narrow else -1.25}" fill="none" stroke="{GOLD}" stroke-width=".26"/>')
    parts.append(f'<circle cx="{x+(2.2 if narrow else 3.4)}" cy="{by-(1.55 if narrow else 1.8)}" r="{.32 if narrow else .43}" fill="none" stroke="{GOLD}" stroke-width=".26"/>')
    if narrow:
        label('TOIL',cx,124.4,2.7,5.6)
        label('YUSYNTH',cx,127.1,2.65,11.8)
    elif chord:label(m['credits'],135,125.9,3.05,43)
    else:label(m['credits'],cx,126.5,2.95,min(w-22,25))
    if chord:label('MOTION IN HARMONY',82.5,125.9,2.65,27)
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'+''.join(parts)+'</svg>'
    (root/'reference/identity.svg').write_text(svg)
    (root/'reference/identity.json').write_text(json.dumps({'items':items,'finish':'white ink; three-dot and trace motif in solid ENIG','provenance':'Blanks de dingue JLCPCB signature; upstream credits from original module documentation'},indent=2)+'\n')


def apply_identity(paint,root,m,back=False):
    identity,_=load_svg(root/'reference/identity.svg',m,production=False)
    top=123.0 if m['slug']=='chordseq' else 118.5
    band=region(box(0,top,m['width_mm'],m['height_mm']))
    if back:
        return db.Region(),db.Region(),(identity[0]|identity[2]).merged()
    return tuple(((old-band)|new).merged() for old,new in zip(paint,identity))


def check_identity(root,m,faces):
    specs=json.loads((root/'reference/identity.json').read_text())['items'];out={}
    for side,face in zip('FB',faces):
        records=[]
        for item in specs:
            r=face['SilkS']&region(box(*item['box_mm']))
            chars=sorted(r.each_merged(),key=lambda p:p.bbox().left)
            assert len(chars)==len(item['characters']),(m['slug'],side,item['text'],'missing or joined characters',len(chars))
            counters=[p.holes() for p in chars]
            assert counters==item['counters'],(m['slug'],side,item['text'],'damaged counters',counters,item['counters'])
            gap=min((b.bbox().left-a.bbox().right for a,b in zip(chars,chars[1:])),default=999)
            assert gap>=150,(m['slug'],side,item['text'],'gap',gap)
            records.append({'text':item['text'],'layer':side+'.SilkS','characters':len(chars),'minimum_glyph_gap_um':gap,'counters_verified':True})
        out[side]=records
    return out
