"""Mechanical provenance and independent source-to-panel checks."""
import json
import re
from zipfile import ZipFile


def read_panel(path):
    with ZipFile(path) as z:
        outline=z.read('Gerber_BoardOutlineLayer.GKO').decode()
        drill=z.read('Drill_NPTH_Through.DRL').decode()
    assert '%FSLAX45Y45*%' in outline
    verts=[(int(x)/100000,int(y)/100000) for x,y in re.findall(r'X(-?\d+)Y(-?\d+)D0[12]',outline)]
    x0,y0=min(x for x,y in verts),min(y for x,y in verts)
    w,h=max(x for x,y in verts)-x0,max(y for x,y in verts)-y0
    assert y0==0
    assert ';FILE_FORMAT=3:3' in drill
    diam={t:float(d) for t,d in re.findall(r'T(\d+)C([\d.]+)',drill)}
    holes=[]
    for row in drill.splitlines():
        if re.fullmatch(r'T\d+',row):tool=row[1:]
        elif match:=re.fullmatch(r'X(-?\d+)Y(-?\d+)',row):
            d=diam[tool]
            kind={3.101:'LED',3.2:'Mount',5.101:'Button',6.101:'Jack',6.501:'Toggle',8.0:'Pot'}[d]
            holes.append(dict(x=int(match[1])/1000-x0,y=h-int(match[2])/1000,diameter=d,kind=kind))
    return dict(width_mm=w,height_mm=h,source_x_min_mm=x0,origin='top-left',holes=holes)


def verify(root,m):
    if m['slug']=='chordseq':
        from chordseq_mechanics import verify_chordseq
        return verify_chordseq(root,m)
    if m['slug']=='wavefreaker':
        # The source table is in front view, measured from the lower left.
        layout=(root/'reference/original-layout.md').read_text()
        rows=[(int(i),float(x),float(y)) for i,x,y in re.findall(r'\| (\d+) \| ([\d.]+) \| ([\d.]+) \|',layout)]
        assert len(rows)==15
        components=[h for h in m['holes'] if h['kind']!='Mount']
        assert len(components)==15 and len(m['holes'])==19
        expected=[(x+4.36,128.5-y) for _,x,y in rows]
        assert sorted((h['x'],h['y']) for h in components)==sorted(expected)
        assert (m['width_mm'],m['height_mm'])==(60.72,128.5)
        assert sorted((h['x'],h['y']) for h in m['holes'] if h['kind']=='Mount')==[(7.5,3),(7.5,125.5),(53.22,3),(53.22,125.5)]
        assert all(h['diameter']=={'Pot':8.,'Jack':6.101,'LED':3.101,'Toggle':6.501,'Mount':3.2}[h['kind']] for h in m['holes'])
        with ZipFile(root/'reference/control-board-thonk.zip') as z:
            drill=z.read('Drill_PTH_Through.DRL').decode()
        # Seven pot mechanical slot pairs. Rear PCB x is mirrored into front view.
        pot_block=drill.split('\nT11\n')[1].split('\nT12\n')[0]
        slots=[(int(x)/1000,(int(y)+int(yy))/2000) for x,y,xx,yy in re.findall(r'X(\d+)Y(\d+)G85X(\d+)Y(\d+)',pot_block)]
        assert len(slots)==14
        pcb_centres=[((slots[i][0]+slots[i+1][0])/2,slots[i][1]) for i in range(0,14,2)]
        panel_centres=sorted((50-x+4.36,128.5-(y+11.051)) for x,y in pcb_centres)
        pots=sorted((h['x'],h['y']) for h in m['holes'] if h['kind']=='Pot')
        err=max(abs(a-b) for p,q in zip(panel_centres,pots) for a,b in zip(p,q))
        assert err<.0011
        return {'basis':'15 component centres from layout table; 7 pot centres cross-checked against Thonk PCB; new 12 HP frame and mounting holes',
                'source_component_count':15,'pot_pcb_error_mm':round(err,6),'mechanical_fit':'Print template and fit to the actual assembly before ordering.'}
    original=read_panel(root/'reference/original-panel-gerbers.zip')
    assert (original['width_mm'],original['height_mm'])==(m['width_mm'],m['height_mm'])
    source=[dict(v) for v in original['holes']]
    corrected=[]
    if m['slug']=='rat':
        for hole in source:
            if hole['kind']=='Pot' and abs(hole['y']-(m['height_mm']-55))<.001:
                old=hole['x'];hole['x']=round(old+.459,3)
                corrected.append({'from_x_mm':old,'to_x_mm':hole['x'],'source_y_mm':55,'reason':'MIX pot column alignment confirmed in both control-PCB versions and source layout.'})
        assert len(corrected)==2
        for name in ['control-board-original.zip','control-board-thonk.zip']:
            with ZipFile(root/'reference'/name) as z:drill=z.read('Drill_PTH_Through.DRL').decode()
            # Centre pins are collinear across all three pot rows in both variants.
            yvalues=['032267','057267','082267'] if 'original' in name else ['037347','062347','087347']
            for x in ['009019','027019']:
                for y in yvalues:assert f'X{x}Y{y}' in drill
    coordinates=lambda rows:sorted((round(h['x'],6),round(h['y'],6),h['diameter'],h['kind']) for h in rows)
    assert coordinates(source)==coordinates(m['holes'])
    return {'basis':'Original panel outline and non-plated drill source','source_holes':len(source),'intentional_corrections':corrected}


def load(root):
    m=json.loads((root/'reference/mechanics.json').read_text())
    verify(root,m)
    return m
