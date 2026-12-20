"""Portable previews generated from independently re-read Gerber geometry."""
from html import escape
from pathlib import Path
import json
from design import rect,circle,line,n,hardware
from proofs import contours,materials,render,PAPER
from svg_geometry import BLACK
import cairocffi as cairo


def svg(face,m,prefix,with_hardware=True):
    w,h=m['width_mm'],m['height_mm']
    s=rect(0,0,w,h)
    for col,r in materials(face):
        parts=[]
        for pts in contours(r):
            parts.append('M'+'L'.join(f'{n(x)} {n(y)}' for x,y in pts)+'Z')
        s+=f'<path fill="{col}" fill-rule="evenodd" d="{"".join(parts)}"/>'
    for hole in m['holes']:s+=circle(hole['x'],hole['y'],hole['diameter']/2,'none',0,PAPER)
    if with_hardware:s+=hardware(m,prefix)
    overlay=''
    for hole in m['holes']:
        x,y=hole['x'],hole['y']
        overlay+=circle(x,y,hole['diameter']/2,'#50dfbb',.17)
        overlay+=line(x-.8,y,x+.8,y,'#50dfbb',.14)+line(x,y-.8,x,y+.8,'#50dfbb',.14)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(m["title"])} fabrication artwork with illustrative hardware" class="panel">'
            f'<title>{escape(m["title"])} / {escape(m["tagline"])}</title>'+s+
            f'<g class="drill-overlay" style="display:none">{overlay}</g></svg>')


def card(m,graphic,links=''):
    form=m.get('format_label',f'{m["hp"]:02d} HP')
    return (f'<article class="card{" wide" if m["width_mm"]>100 else ""}" style="--panel-width:{m["width_mm"]};--panel-height:{m["height_mm"]}">'
            f'<header><span>{escape(form)}</span><h2>{escape(m["title"])}</h2><p>{escape(m["tagline"])}</p></header>'
            f'<div class="panel-wrap">{graphic}</div><footer><strong>{len(m["holes"])} holes · {m["width_mm"]:.2f} × {m["height_mm"]:.2f} mm</strong>'
            f'{links}</footer></article>')


def page(title,cards,notes,description):
    template=(Path(__file__).parent/'preview-template.html').read_text()
    return template.replace('<!-- TITLE -->',escape(title)).replace('<!-- DESCRIPTION -->',escape(description)).replace('<!-- CARDS -->',cards).replace('<!-- NOTES -->',notes)


def publish_design(faces,m,folder):
    folder.mkdir(parents=True,exist_ok=True)
    slug=m['slug']
    fitted=svg(faces[0],m,slug+'-',True);flat=svg(faces[0],m,slug+'-flat-',False)
    (folder/(slug+'-fitted.svg')).write_text(fitted)
    (folder/(slug+'-artwork.svg')).write_text(flat)
    # This raster is also based on Gerber readback, not the pre-cleanup design.
    scale=10
    surface=cairo.ImageSurface(cairo.FORMAT_RGB24,round(m['width_mm']*scale),round(m['height_mm']*scale))
    ctx=cairo.Context(surface);ctx.scale(scale,scale);render(ctx,faces[0],m)
    surface.write_to_png(str(folder/(slug+'-artwork.png')))
    name=m.get('release_name',slug+'-panel-revJ1')
    links=f'<a href="../PanelFab/release/{name}-gerbers.zip" download>Gerbers ↗</a><a href="../PanelFab/release/output/pdf/{name}-1to1.pdf">1:1 fit proof ↗</a>'
    notes='<h3>Mechanical notes</h3><ul>'+''.join('<li>'+escape(s)+'</li>' for s in m['notes'])+'</ul>'
    html=page(m['title'],card(m,fitted,links),notes,'JLCPCB gold hatch. Black solder mask, ENIG gold and white legends. Visible upstream credits.')
    (folder/(slug+'-modularcore.html')).write_text(html)
    (folder/'hole-map.json').write_text(json.dumps(m,indent=2)+'\n')


def family_page(family):
    cards='';notes='<h3>Mechanical decisions</h3><ul>'
    for slug in ['gargler','clonk','wavefolder','wavefreaker','rat','chordseq']:
        root=family/'modules'/slug
        m=json.loads((root/'PanelFab/reference/mechanics.json').read_text())
        graphic=(root/'PanelDesign'/f'{slug}-fitted.svg').read_text()
        name=m.get('release_name',slug+'-panel-revJ1')
        links=f'<a href="modules/{slug}/PanelFab/release/{name}-gerbers.zip" download>Gerbers ↗</a><a href="modules/{slug}/PanelFab/release/output/pdf/{name}-1to1.pdf">1:1 fit proof ↗</a>'
        cards+=card(m,graphic,links)
        notes+=f'<li><strong>{escape(m["title"])}</strong> — {escape(m["notes"][0])}</li>'
    notes+='</ul>'
    (family/'modularcore-family.html').write_text(page('THE PANEL FAMILY',cards,notes,'Six panels in the Gargler / Blanks de dingue visual language. Fabrication artwork with illustrative hardware.'))
