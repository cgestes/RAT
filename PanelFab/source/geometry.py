"""Manufacturing geometry. Region coordinates are integer micrometres."""

import pyclipper as pc
from klayout import db

LIMIT = {"Cu": 153, "Mask": 150, "SilkS": 150}


def defects(r, minimum):
    """Necks and slots between opposing edges, plus all distinct island gaps.

    Exclude tangents along the same rounded tip from the neck/notch test.
    No angle filter for spacing between disjoint polygons.
    """
    opts = (minimum, False, db.Region.Euclidian, 45)
    return r.width_check(*opts) + r.space_check(*opts) + r.isolated_check(minimum)


def offset(r, delta):
    """Round joins, with less than 2 um chord error. Reverse winding for Clipper."""
    if r.is_empty():
        return db.Region()
    paths = []
    for p in r.each_merged():
        paths.append([(v.x, v.y) for v in p.each_point_hull()][::-1])
        for h in range(p.holes()):
            paths.append([(v.x, v.y) for v in p.each_point_hole(h)][::-1])
    op = pc.PyclipperOffset(arc_tolerance=1.5)
    op.AddPaths(paths, pc.JT_ROUND, pc.ET_CLOSEDPOLYGON)
    tree = op.Execute2(delta)
    result = db.Region()

    def points(node):
        return [db.Point(*xy) for xy in node.Contour]

    def collect(node):
        for outer in node.Childs:
            poly = db.Polygon(points(outer))
            for inner in outer.Childs:
                poly.insert_hole(points(inner))
                collect(inner)
            result.insert(poly)

    collect(tree)
    return result.merged()


def clean(r, width, gap, check):
    # Closing resolves short pinches in negative space. Opening removes acute
    # slivers of positive artwork. Preserve the centre lines of regular strokes.
    small, large = width // 2 + 11, gap // 2 + 11
    r = r.merged().smoothed(3, False)
    r = offset(offset(offset(r, large), -large - small), small).smoothed(3, False)
    return repair(r, check)


def bridged(r):
    """Rebuild the shape after joining holes to their hull on the KiCad grid."""
    plot = db.Region()
    for p in r.each_merged():
        plot.insert(p.to_simple_polygon())
    return plot.merged()


def repair(r, check, for_plot=False):
    # Fill pinches locally, without re-offsetting unrelated thin details.
    for i in range(12):
        issues = defects(bridged(r) if for_plot else r, check)
        if issues.is_empty():
            return r.merged()
        bad = issues.polygons(7).merged()
        local = offset(bad, 2 * check)
        grown = r | offset(bad, round(check * (0.30 + 0.04 * i)))
        radius = round(check * 0.6)
        r = (grown | offset(offset(grown & local, radius), -radius)).merged()
    raise ValueError(f"Could not resolve {issues.count()} features at {check} um")


def hatch(field):
    """Gold openings at 45 degrees: 0.22 mm width and 0.64 mm normal pitch."""
    stripes=db.Region()
    if field.is_empty():return stripes
    b=field.bbox();x0,x1=b.left-10,b.right+10
    for i in range((x0+b.bottom)//905-1,(x1+b.top)//905+1):
        a=i*905
        stripes.insert(db.Polygon([db.Point(x,y-x) for x,y in [(x0,a),(x1,a),(x1,a+311),(x0,a+311)]]))
    return field & stripes


def separate(paint):
    """Blanks de dingue JLCPCB Gold hatch separation, black mask and ENIG."""
    metal,exposed,white=paint
    silk=clean(white,134,140,LIMIT['SilkS'])
    field=offset(offset(metal-exposed,-310),316)&metal
    image=(metal-field)|exposed|hatch(field)
    for keepout in (210,240,280,320):
        mask=clean(image-offset(silk,keepout),158,162,LIMIT['Mask'])
        if mask.separation_check(silk,152).is_empty():break
    else:raise ValueError('Cannot keep white ink clear of gold')
    cu=clean(metal|offset(mask,110),160,160,LIMIT['Cu'])
    assert (mask-cu).is_empty(),'Decorative mask opening without copper'
    return {'Cu':cu,'Mask':mask,'SilkS':silk}
