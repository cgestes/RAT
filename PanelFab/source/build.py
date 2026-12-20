"""Build and validate a MODUL.ARCORE panel in a clean stage, then publish it."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import uuid
import warnings
from zipfile import ZipFile, ZIP_DEFLATED

from gerbonara import GerberFile, ExcellonFile
from gerbonara import graphic_objects as go
from gerbonara.utils import MM
from klayout import db

from svg_geometry import U, load_svg, region, keep_region, BLACK, CU, GOLD, WHITE
from geometry import LIMIT, separate, repair, defects, offset
from identity import apply_identity, check_identity

ROOT=Path(__file__).resolve().parents[1]
from mechanics import load, verify
M=load(ROOT) if (ROOT/'reference/mechanics.json').exists() else {}
NAME=M.get('release_name',M.get('slug','panel')+'-panel-revJ1')
LAYERS='F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts'
EXTENSIONS=('gtl','gbl','gts','gbs','gto','gbo','gm1','drl')
ORIGIN=50


def require(value,message):
    if not value:raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mechanics():
    return load(ROOT)


def prepare(m):
    paint,changes=load_svg(ROOT/'reference/source-artwork.svg',m,production=m['slug']=='gargler')
    paint=apply_identity(paint,ROOT,m)
    print('  SVG masks, holes and outlined type resolved.',flush=True)
    clearance=.80 if m['slug']=='gargler' else .65
    paint=tuple(r & keep_region(m,.8,clearance) for i,r in enumerate(paint))
    front=separate(paint)
    w,h=m['width_mm'],m['height_mm']
    # Rear identification uses the footer only, leaving the control area bare.
    rear=apply_identity(None,ROOT,m,back=True)
    back=separate(rear)
    for side,layers in zip('FB',[front,back]):
        for key,r in layers.items():
            clip=keep_region(m,.8,clearance)
            r=repair((r&clip).merged(),LIMIT[key],for_plot=True)
            require((r-keep_region(m,.50,.50)).is_empty(),f'{side}.{key}: clearance changed during cleanup')
            layers[key]=r
            print(f'  {side}.{key}: {r.area()/U**2:.2f} mm2 / {r.count()} polygons',flush=True)
    # Local grid repair can extend a mask edge by a few micrometres after
    # clipping. Restore a 30 um copper margin after the final mask geometry, avoiding
    # coincident edges whose boolean intersections round on the integer grid.
    front['Cu']=repair((front['Cu']|offset(front['Mask'],30)).merged(),LIMIT['Cu'],for_plot=True)
    require((front['Mask']-front['Cu']).is_empty(),'Prepared mask is not backed by copper')
    require((front['Cu']-keep_region(m,.50,.50)).is_empty(),'Backing copper clearance')
    return [front,back],changes


PREAMBLE='''(kicad_pcb (version 20241229) (generator "modul_arcore_panel")
 (general (thickness 1.6)) (paper "A4")
 (title_block (title "MODULE_TITLE / MODUL.ARCORE panel") (rev "J1")
   (comment 1 "FR4 / black solder mask / ENIG gold hatch / white legend")
   (comment 2 "HOLE_COUNT non-plated holes; see mechanics and source verification report"))
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal)
   (5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen")
   (1 "F.Mask" user) (3 "B.Mask" user) (13 "F.Paste" user) (15 "B.Paste" user)
   (25 "Edge.Cuts" user) (31 "F.CrtYd" user) (33 "B.Fab" user) (35 "F.Fab" user))
 (setup (stackup
   (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
   (layer "F.Paste" (type "Top Solder Paste"))
   (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.0152))
   (layer "F.Cu" (type "copper") (thickness 0.0356))
   (layer "dielectric 1" (type "core") (thickness 1.524) (material "FR4") (color "Natural") (epsilon_r 4.35) (loss_tangent 0.02))
   (layer "B.Cu" (type "copper") (thickness 0.0356))
   (layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.0152))
   (layer "B.Paste" (type "Bottom Solder Paste"))
   (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
   (copper_finish "ENIG") (dielectric_constraints no))
   (pad_to_mask_clearance 0))
 (net 0 "")
'''


def board(stage,m,faces):
    folder=stage/'kicad'
    folder.mkdir()
    file=folder/(NAME+'.kicad_pcb')
    uid=lambda key:uuid.uuid5(uuid.NAMESPACE_URL,'modul.arcore/'+m['slug']+'/revJ1/'+key)
    w,h=m['width_mm'],m['height_mm']
    with file.open('w') as f:
        title=m['title']+(' / '+m['variant'].upper() if m.get('variant') else '')
        f.write(PREAMBLE.replace('MODULE_TITLE',title).replace('HOLE_COUNT',str(len(m['holes']))))
        f.write(f' (gr_rect (start 50 50) (end {50+w:.6f} {50+h:.6f}) (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{uid("edge")}"))\n')
        for i,hole in enumerate(m['holes']):
            x,y,d=hole['x'],hole['y'],hole['diameter']
            f.write(f''' (footprint "PanelHole_{hole['kind']}_{i+1}" (layer "F.Cu") (uuid "{uid('hole'+str(i))}") (at {50+x:.6f} {50+y:.6f})
   (attr board_only exclude_from_pos_files exclude_from_bom)
   (pad "" np_thru_hole circle (at 0 0) (size {d:.3f} {d:.3f}) (drill {d:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid('drill'+str(i))}")))
''')
        for side,layers in zip('FB',faces):
            flip=db.Trans(db.Trans.M90,round(w*U),0) if side=='B' else db.Trans()
            for key,points in layers.items():
                points=repair(points.transformed(flip),LIMIT[key],for_plot=True)
                layers[key]=points.transformed(flip)
                for j,p in enumerate(points.each_merged()):
                    f.write(' (gr_poly (pts')
                    for i,v in enumerate(p.to_simple_polygon().each_point()):
                        if i%6==0:f.write('\n  ')
                        f.write(f'(xy {50+v.x/U:.3f} {50+v.y/U:.3f})')
                    f.write(f') (stroke (width 0) (type default)) (fill solid) (layer "{side}.{key}") (uuid "{uid(f"{side}.{key}.{j}")}"))\n')
        f.write(')\n')
    project={'board':{'design_settings':{'rules':{'min_clearance':.153,'min_copper_edge_clearance':.5,
             'min_hole_clearance':.5,'min_silk_clearance':.15,'min_track_width':.153,'min_text_thickness':.15},'meta':{'version':2}}},
             'meta':{'filename':NAME+'.kicad_pro','version':1}}
    file.with_suffix('.kicad_pro').write_text(json.dumps(project,indent=2)+'\n')
    return file


def export(cli,file,stage):
    plots=stage/'gerbers'
    plots.mkdir()
    def run(*args):
        p=subprocess.run([cli,'pcb',*args,str(file)],text=True,capture_output=True)
        require(p.returncode==0,f'KiCad: {p.args}\n{p.stdout}\n{p.stderr}')
        return p.stdout
    drcfile=stage/'drc.json'
    run('drc','--format','json','-o',str(drcfile))
    drc=json.loads(drcfile.read_text())
    for key in ['violations','unconnected_items','schematic_parity']:
        require(not drc[key],f'KiCad {key}: {drc[key]}')
    print('  KiCad DRC passed.',flush=True)
    run('export','gerbers','-l',LAYERS,'-o',str(plots)+os.sep)
    run('export','drill','--excellon-units','mm','--generate-report','--report-path',str(stage/'drill-report.txt'),'-o',str(plots)+os.sep)
    archive=stage/(NAME+'-gerbers.zip')
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for ext in EXTENSIONS:
            (p,)=plots.glob('*.'+ext)
            z.write(p,p.name)
    with ZipFile(archive) as z:
        require(z.testzip() is None and len(z.namelist())==8,'ZIP integrity')
        z.extractall(stage/'unpacked')
    return drc,archive


def xy(x,y):
    return (x-ORIGIN,-y-ORIGIN)


def point(x,y):
    a,b=xy(x,y)
    return db.Point(round(a*U),round(b*U))


def validate(stage,m,faces):
    folder=stage/'unpacked'
    file=lambda ext:next(folder.glob('*.'+ext))
    outline=GerberFile.open(file('gm1'))
    segments=[]
    for obj in outline.objects:
        require(isinstance(obj,go.Line) and obj.unit==MM,'Unexpected outline primitive')
        segments.append(tuple(sorted([tuple(round(v,5) for v in xy(obj.x1,obj.y1)),tuple(round(v,5) for v in xy(obj.x2,obj.y2))])))
    w,h=m['width_mm'],m['height_mm']
    corners=[(0,0),(w,0),(w,h),(0,h)]
    require(Counter(segments)==Counter(tuple(sorted([a,corners[(i+1)%4]])) for i,a in enumerate(corners)),'Exported outline mismatch')
    require('NonPlated,NPTH' in file('drl').read_text(),'Drill file must be marked NPTH')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',SyntaxWarning)
        hits=ExcellonFile.open(file('drl')).objects
    require(len(hits)==len(m['holes']) and all(isinstance(o,go.Flash) and o.unit==MM for o in hits),'Unexpected metric round drill hit count')
    actual=sorted((*xy(o.x,o.y),o.aperture.diameter) for o in hits)
    expected=sorted((r['x'],r['y'],r['diameter']) for r in m['holes'])
    max_error=max(abs(a-b) for row,target in zip(actual,expected) for a,b in zip(row,target))
    require(max_error<.001,'Hole position or diameter changed')
    exported=[]
    receipts={}
    for side,letter,master in zip('FB','tb',faces):
        layers={}; stats={}
        for key,ext in [('Cu','l'),('Mask','s'),('SilkS','o')]:
            result=db.Region(); flashes=[]
            for obj in GerberFile.open(file('g'+letter+ext)).objects:
                require(obj.unit==MM and obj.polarity_dark,'Unexpected Gerber polarity or unit')
                if isinstance(obj,go.Flash):
                    flashes.append((*xy(obj.x,obj.y),obj.aperture.diameter))
                else:
                    require(isinstance(obj,go.Region) and not any(obj.arc_centers),'Unexpected artwork primitive')
                    result.insert(db.Polygon([point(x,y) for x,y in obj.outline]))
            if key=='Mask':
                require(len(flashes)==len(m['holes']) and all(abs(a-b)<.001 for row,target in zip(sorted(flashes),expected) for a,b in zip(row,target)),'Mask drill apertures mismatch')
            else:require(not flashes,'Unexpected copper or ink flash')
            if side=='B':result.transform(db.Trans(db.Trans.M90,round(w*U),0))
            result=result.merged()
            require(result.strange_polygon_check().is_empty(),f'{side}.{key} invalid polygons')
            issues=defects(result,LIMIT[key])
            require(issues.is_empty(),f'{side}.{key}: {issues.count()} narrow features')
            edge=.50;hole=.50
            # Hole coordinates must be mirrored too when inspecting face-on rear art.
            mechanical=m if side=='F' else {**m,'holes':[{**v,'x':round(w*U)/U-v['x']} for v in m['holes']]}
            require((result-keep_region(mechanical,edge,hole)).is_empty(),f'{side}.{key}: clearance')
            area=result.area()/U**2
            difference=(result^master[key]).area()/U**2
            require(difference<max(.001,area*.001),f'{side}.{key}: Gerber changed geometry by {difference} mm2')
            layers[key]=result
            stats[key]={'area_mm2':round(area,4),'xor_vs_prepared_mm2':round(difference,6),'minimum_feature_um':LIMIT[key],'feature_errors':0}
        require(layers['Mask'].separation_check(layers['SilkS'],150).is_empty(),f'{side} silk/mask spacing')
        if side=='F':
            require(0<layers['Mask'].area()<layers['Cu'].area(),'Missing gold hatch or backing copper')
            require((layers['Mask']-layers['Cu']).is_empty(),'Decorative mask opening without copper')
        else:require(layers['Cu'].is_empty() and layers['Mask'].is_empty(),'Rear copper and decorative mask must be empty')
        exported.append(layers);receipts[side]=stats
    identity_checks=check_identity(ROOT,m,exported)
    return exported,dict(identity=identity_checks,holes_verified=len(m['holes']),max_drill_error_mm=round(max_error,7),outline_verified=True,artwork=receipts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'release')
    parser.add_argument('--kicad-cli',default=shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    m=mechanics()
    print('Preparing '+m['title']+' production geometry...',flush=True)
    faces,changes=prepare(m)
    if args.prepare_only:
        from proofs import preview
        preview(faces,m,ROOT/'prepared-preview.png')
        print(changes);return
    with TemporaryDirectory(prefix=m['slug']+'-fab-') as tmp:
        stage=Path(tmp)
        file=board(stage,m,faces)
        drc,archive=export(args.kicad_cli,file,stage)
        reread,checks=validate(stage,m,faces)
        print('  Reopened ZIP: outline, all holes and every artwork layer verified.',flush=True)
        from proofs import preview,print_proof,check_proof
        preview(reread,m,stage/(m['slug']+'-gerber-proof.png'))
        pdf=stage/('output/pdf/'+NAME+'-1to1.pdf')
        pdf.parent.mkdir(parents=True)
        print_proof(reread,m,pdf)
        check_proof(pdf,m)
        from presentation import publish_design
        publish_design(reread,m,ROOT.parent/'PanelDesign')
        report={'revision':'J1','target':'JLCPCB 2-layer FR4 / 1.6 mm / 1 oz / black solder mask / ENIG gold hatch / white ink',
                'kicad_version':drc['kicad_version'],'drc_violations':len(drc['violations']),
                'geometry':m,'production_adjustments':changes,'source_verification':verify(ROOT,m),'validation':checks,
                'sha256':{'identity_artwork':digest(ROOT/'reference/identity.svg'),'source_artwork':digest(ROOT/'reference/source-artwork.svg'),'mechanical_definition':digest(ROOT/'reference/mechanics.json'),
                          'board':digest(file),'gerber_zip':digest(archive),'print_proof':digest(pdf)}}
        (stage/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
        (stage/'hole-map.json').write_text(json.dumps(m,indent=2)+'\n')
        (stage/'SHA256SUMS.txt').write_text('\n'.join(f'{digest(f)}  {f.relative_to(stage)}' for f in [file,file.with_suffix('.kicad_pro'),archive,pdf])+'\n')
        args.output.mkdir(parents=True,exist_ok=True)
        for name in ['kicad','gerbers','output']:
            shutil.copytree(stage/name,args.output/name,dirs_exist_ok=True)
        for name in [archive.name,m['slug']+'-gerber-proof.png','checks.json','drc.json','drill-report.txt','hole-map.json','SHA256SUMS.txt']:
            shutil.copyfile(stage/name,args.output/name)
    print(f'Validated release published to {args.output.resolve()}',flush=True)


if __name__=='__main__':main()
