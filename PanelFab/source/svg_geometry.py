"""Flatten this panel's outlined SVG into mm geometry, resolving paint and masks.

Adapted from the Blanks de dingue artwork pipeline. Fails on unsupported SVG
features rather than silently dropping them. Fonts are already outlined.
"""
import math
import re
import xml.etree.ElementTree as ET
from fontTools.misc.transform import Transform
from fontTools.pens.basePen import BasePen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from klayout import db
from shapely import LineString, Point, Polygon, box
from shapely.affinity import affine_transform

U = 1000
BLACK, CU, GOLD, WHITE = '#101112', '#b7663e', '#f2c168', '#f7f5eb'


def region(geometry):
    out = db.Region()
    def points(ring):
        return [db.Point(round(x*U), round(y*U)) for x,y in ring.coords[:-1]]
    if geometry.is_empty:
        return out
    if isinstance(geometry, Polygon):
        p = db.Polygon(points(geometry.exterior))
        for hole in geometry.interiors:
            p.insert_hole(points(hole))
        out.insert(p)
    elif hasattr(geometry, 'geoms'):
        for g in geometry.geoms:
            out += region(g)
    return out


class Flatten(BasePen):
    def __init__(self):
        super().__init__(None)
        self.rings = []
    def _moveTo(self, p):
        self.rings.append([p])
    def _lineTo(self, p):
        self.rings[-1].append(p)
    def _qCurveToOne(self, p1, p2):
        a,b,c = [complex(*v) for v in (self.rings[-1][-1],p1,p2)]
        count = max(1,math.ceil(math.sqrt(abs(a-2*b+c)/.008)))
        for j in range(1,count+1):
            t=j/count
            z=(1-t)**2*a+2*t*(1-t)*b+t*t*c
            self._lineTo((z.real,z.imag))
    def _curveToOne(self, p1, p2, p3):
        a,b,c,d=[complex(*v) for v in (self.rings[-1][-1],p1,p2,p3)]
        def segment(a,b,c,d,depth=0):
            chord=d-a
            dist=lambda p: abs((p-a).real*chord.imag-(p-a).imag*chord.real)/(abs(chord) or 1)
            if max(dist(b),dist(c))<.002 or depth>18:
                self._lineTo((d.real,d.imag)); return
            ab,bc,cd=(a+b)/2,(b+c)/2,(c+d)/2
            abc,bcd=(ab+bc)/2,(bc+cd)/2
            mid=(abc+bcd)/2
            segment(a,ab,abc,mid,depth+1)
            segment(mid,bcd,cd,d,depth+1)
        segment(a,b,c,d)
    def _closePath(self):
        if self.rings[-1][0] != self.rings[-1][-1]:
            self._lineTo(self.rings[-1][0])
    def _endPath(self):
        pass


def transform(parent, value):
    consumed=''
    for m in re.finditer(r'(translate|scale|rotate|matrix)\(([^)]*)\)',value or ''):
        kind,args=m.groups()
        v=[float(x) for x in re.split(r'[ ,]+',args.strip())]
        if kind=='translate': parent=parent.translate(v[0],v[1] if len(v)>1 else 0)
        elif kind=='scale': parent=parent.scale(v[0],v[1] if len(v)>1 else v[0])
        elif kind=='rotate':
            x,y=v[1:] if len(v)==3 else (0,0)
            parent=parent.translate(x,y).rotate(math.radians(v[0])).translate(-x,-y)
        else: parent=parent.transform(Transform(*v))
        consumed+=m.group()
    assert re.sub(r'\s','',consumed)==re.sub(r'\s','',value or ''), value
    return parent


def load_svg(path, mechanical, production=True):
    root=ET.parse(path).getroot()
    width,height=mechanical['width_mm'],mechanical['height_mm']
    assert all(abs(a-b)<.0001 for a,b in zip(map(float,root.get('viewBox').split()),[0,0,width,height]))
    paints=[]
    adjustments={'led_collars':0,'vortex_lines_original':27,'vortex_lines_final':23,
                 'ripple_lines':0,'footer_scale':[1.27,1.30]} if production else {}
    vortex_index=0
    ripple_index=0
    # Equal-offset contours retain an engraved flow without sub-rule pinches.
    cx=width/2
    core=[]
    for j in range(361):
        a=j*2*math.pi/360
        radius=10.2+.65*math.sin(4*a+2.5)+.25*math.cos(7*a-1.5)
        angle=a+.16*math.sin(3*a+.5)
        core.append((cx+radius*math.cos(angle),34.5+radius*math.sin(angle)))
    vortex=Polygon(core)

    def shape(el,tr):
        tag=el.tag.split('}')[-1]
        a,b,c,d,e,f=tr
        def world(g): return affine_transform(g,[a,c,b,d,e,f])
        if tag=='path':
            pen=Flatten()
            parse_path(el.get('d'),TransformPen(pen,tr))
            face=db.Region()
            for ring in pen.rings:
                if len(ring)>2:
                    face ^= region(Polygon(ring).buffer(0))
            lines=[LineString(ring) for ring in pen.rings if len(ring)>1]
            return face,lines
        if tag=='circle':
            x,y,r=[float(el.get(k)) for k in ['cx','cy','r']]
            if production and abs(r-1.94)<.00001:
                r=2.12
                adjustments['led_collars']+=1
            g=Point(x,y).buffer(r,quad_segs=max(24,math.ceil(math.sqrt(r)*18)))
        elif tag=='rect':
            x,y=[float(el.get(k,0)) for k in ['x','y']]
            w,h=[width if el.get('width')=='100%' else float(el.get('width')),
                 height if el.get('height')=='100%' else float(el.get('height'))]
            radius=float(el.get('rx',0))
            g=box(x+radius,y+radius,x+w-radius,y+h-radius)
            if radius:g=g.buffer(radius,quad_segs=12)
        else: raise ValueError(f'Unsupported primitive {tag}')
        g=world(g)
        return region(g),[g.exterior]

    masks={}
    for el in root.findall('.//{*}mask'):
        visible=db.Region()
        for child in el:
            # The quiet zones also need clearance to the enlarged LED collars.
            if production and child.tag.endswith('circle') and child.get('r')=='2.25':
                child.set('r','2.48')
            fill,_=shape(child,Transform())
            if child.get('fill')=='white':visible|=fill
            elif child.get('fill')=='black':visible-=fill
            else:raise ValueError('Unsupported mask paint')
        masks[el.get('id')]=visible

    def walk(el,tr,style,clip=None):
        nonlocal vortex_index,ripple_index
        tag=el.tag.split('}')[-1]
        if tag in ['defs','title','desc']:return
        if 'display:none' in el.get('style',''):return
        tr=transform(tr,el.get('transform'))
        if production and el.get('aria-label')=='TOIL CIRCUIT / 16 HP':
            tr=Transform().translate(cx,126).scale(1.27,1.30).translate(-cx,-126).transform(tr)
        style={**style,**{k:el.get(k) for k in ['fill','stroke','stroke-width'] if el.get(k) is not None}}
        if el.get('mask'):
            m=masks[el.get('mask')[5:-1]]
            clip=m if clip is None else clip & m
        if tag in ['g','svg']:
            for child in el:walk(child,tr,style,clip)
            return
        face,lines=shape(el,tr)
        for key in ['fill','stroke']:
            col=style.get(key,'none')
            if col=='none':continue
            assert col in [BLACK,CU,GOLD,WHITE],col
            if key=='fill':r=face
            else:
                pen=float(style.get('stroke-width',1))
                if pen==0:continue
                # Replace pinching vortex paths by constant-distance contours.
                if production and tag=='path' and len(lines)==1 and len(lines[0].coords)>200:
                    index=vortex_index
                    vortex_index+=1
                    if index in [5,13,21,26]:continue
                    position=index-sum(v<index for v in [5,13,21,26])
                    lines=[vortex.buffer(-4.1+8.6*position/22,quad_segs=24).exterior]
                    pen=.170 if col==WHITE else .205 if col==GOLD else .195
                elif production and tag=='path' and len(lines)==1 and len(lines[0].coords)==66:
                    index=ripple_index
                    ripple_index+=1
                    channel,j=divmod(index,7)
                    x=(lines[0].bounds[0]+lines[0].bounds[2])/2
                    points=[]
                    for step in range(66):
                        u=step/65
                        xx=(u-.5)*12.8
                        yy=81.9+(j-3)*.46+.65*math.sin(xx*.6+channel*1.4)*math.sin(math.pi*u)**2
                        points.append((x+xx,yy))
                    lines=[LineString(points)]
                    pen=.180 if col==WHITE else .200
                    adjustments['ripple_lines']+=1
                r=db.Region()
                for ln in lines:r+=region(ln.buffer(pen/2,quad_segs=8))
            if clip is not None:r&=clip
            paints.append((col,r))
    walk(root,Transform(),{'fill':BLACK,'stroke':'none','stroke-width':'0'})
    clear,metal,exposed,ink,covered=(db.Region() for _ in range(5))
    for col,r in reversed(paints):
        if col==BLACK:clear+=r
        elif col==WHITE:ink+=r-clear
        else:
            visible=r-clear
            metal+=visible
            if col==GOLD:exposed+=visible-covered
            else:covered+=visible
    return (metal.merged(),exposed.merged(),ink.merged()),adjustments


def hole_clearance(mechanical, margin):
    r=db.Region()
    for h in mechanical['holes']:
        r+=region(Point(h['x'],h['y']).buffer(h['diameter']/2+margin,quad_segs=72))
    return r.merged()


def keep_region(mechanical, edge, hole):
    w,h=mechanical['width_mm'],mechanical['height_mm']
    return region(box(edge,edge,w-edge,h-edge))-hole_clearance(mechanical,hole)
