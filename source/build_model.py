"""Build the original Tripoli mesh and its hand-authored texture atlas.

Run with Python 3.9 or newer. Coordinates are in meters from the waterline,
with +X to starboard, +Y up, and +Z forward.

References for the silhouette and flight deck are NHHC photographs NH 107676
and DN-SC-93-04557, and the DANFS entry for Tripoli II (LPH-10).
"""

from bisect import bisect_right
from math import ceil, cos, floor, pi, radians, sin, sqrt
from pathlib import Path
from struct import pack
from zlib import compress, crc32


OUT = Path(__file__).resolve().parents[1] / 'vessels' / 'models'
MODEL = 'uss_tripoli_lph10'
ATLAS_SIZE = 2048
DECK_HEIGHT = 14.0
METERS_TO_GAME = 0.0148809375
PROPELLER_PIVOT = (0, -4.65, -77.8)
PORT_ANTENNA_STATION = -57.8
LIFT_LENGTH = 15.24
LIFT_WIDTH = 10.36
LIFT_RUNNING_GAP = 0.08
HANGAR_FLOOR = 8.55
HANGAR_SILL = 7.32
HANGAR_BACK = 7.0
LIFT_INBOARD = {-1: 10.08, 1: 13.0}
LIFT_STATION = {-1: 10.0, 1: -28.0}
HANGAR_BOUNDS = {
    side: (z-LIFT_LENGTH/2-LIFT_RUNNING_GAP, z+LIFT_LENGTH/2+LIFT_RUNNING_GAP)
    for side, z in LIFT_STATION.items()
}
PALETTE = {
    'hull': (126, 134, 139), 'hull_light': (143, 150, 154),
    'hull_dark': (92, 101, 110), 'rust': (123, 92, 72),
    'primer': (139, 57, 45), 'boot': (39, 44, 48),
    'steel': (148, 155, 158), 'steel_light': (174, 180, 182),
    'steel_dark': (103, 113, 119), 'walkway': (88, 98, 102),
    'stack': (59, 68, 72), 'black': (27, 32, 35),
    'glass': (39, 65, 75), 'glint': (87, 121, 127),
    'white': (231, 229, 212), 'orange': (188, 100, 53),
    'yellow': (191, 156, 74), 'tan': (142, 138, 113),
    'bronze': (126, 103, 62), 'red': (160, 51, 48),
    'blue': (48, 68, 102), 'green': (66, 123, 88),
    'decks_sand': (159, 148, 115), 'hangar_floor': (56, 62, 66),
    'hangar_lamp': (222, 192, 133), 'hangar_recess': (61, 70, 77),
    'lifeboat': (157, 139, 107), 'canvas': (114, 121, 108),
    'insulator': (195, 171, 145),
}
SWATCHES = {
    name: (1550 + 48 * (i % 8), 72 + 48 * (i // 8))
    for i, name in enumerate(PALETTE)
}


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def unit(v):
    length = sqrt(dot(v, v))
    return tuple(a / length for a in v)


def atlas_uv(x, y):
    return ((x + 0.5) / ATLAS_SIZE, 1 - (y + 0.5) / ATLAS_SIZE)


def deck_pixel(x, z):
    return (285 + x * 11.2, 1024 - z * 10.3)


def topside_pixel(x, y, z):
    center = 653 if x < 0 else 1198
    return (center + y * 10.8, 1024 - z * 10.1)


class Mesh:
    def __init__(self):
        self.vertices = {}
        self.uvs = {}
        self.normals = {}
        self.objects = {}
        self.object('hull')

    def object(self, name, pivot=(0, 0, 0)):
        self.faces = self.objects.setdefault(name, [])
        self.pivot = pivot

    @staticmethod
    def index(point, points):
        point = tuple(round(n, 6) for n in point)
        return points.setdefault(point, len(points) + 1)

    def face(self, points, color, outward, corner_normals=None):
        for offset in range(1, len(points) - 1):
            indices = [0, offset, offset + 1]
            triangle = [points[i] for i in indices]
            n = cross(sub(triangle[1], triangle[0]), sub(triangle[2], triangle[0]))
            if dot(n, n) < 1e-12:
                continue
            if outward is not None and dot(n, outward) < 0:
                triangle.reverse()
                indices.reverse()
                n = tuple(-v for v in n)
            flat_normal = unit(n)
            corners = []
            for i, p in zip(indices, triangle):
                if color == 'deck':
                    uv = deck_pixel(p[0], p[2])
                elif color == 'topside':
                    uv = topside_pixel(outward[0], p[1], p[2])
                else:
                    uv = SWATCHES[color]
                vertex = self.index(sub(p, self.pivot), self.vertices)
                texcoord = self.index(atlas_uv(*uv), self.uvs)
                normal = self.index(corner_normals[i] if corner_normals else flat_normal, self.normals)
                corners.append(f'{vertex}/{texcoord}/{normal}')
            self.faces.append('f ' + ' '.join(corners))

    def slab(self, footprint, y0, y1, side_color, top_color=None):
        xmid = sum(x for x, z in footprint) / len(footprint)
        zmid = sum(z for x, z in footprint) / len(footprint)
        bottom = [(x, y0, z) for x, z in footprint]
        top = [(x, y1, z) for x, z in footprint]
        self.face(top, top_color or side_color, (0, 1, 0))
        self.face(bottom, side_color, (0, -1, 0))
        for i in range(len(footprint)):
            j = (i + 1) % len(footprint)
            dx = (top[i][0] + top[j][0]) / 2 - xmid
            dz = (top[i][2] + top[j][2]) / 2 - zmid
            self.face([bottom[i], bottom[j], top[j], top[i]], side_color, (dx, 0, dz))

    def box(self, x0, x1, y0, y1, z0, z1, color, top=None):
        ring = [(x0, z0), (x0, z1), (x1, z1), (x1, z0)]
        self.slab(ring, y0, y1, color, top)

    def bar(self, start, end, radius, color, sides=6, top_radius=None):
        axis = unit(sub(end, start))
        u = unit(cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (0, 1, 0)))
        v = cross(axis, u)
        around = [tuple(cos(2*pi*i/sides)*a + sin(2*pi*i/sides)*b for a, b in zip(u, v)) for i in range(sides)]
        top_radius = radius if top_radius is None else top_radius
        lower = [tuple(a + radius*b for a, b in zip(start, r)) for r in around]
        upper = [tuple(a + top_radius*b for a, b in zip(end, r)) for r in around]
        self.face(lower, color, tuple(-a for a in axis))
        self.face(upper, color, axis)
        for i in range(sides):
            j = (i + 1) % sides
            normal = tuple(a + b for a, b in zip(around[i], around[j]))
            self.face([lower[i], lower[j], upper[j], upper[i]], color, normal)

    def write(self, path):
        lines = ['# USS Tripoli (LPH-10), original model', f'mtllib {MODEL}.mtl']
        for kind, points in [('v', self.vertices), ('vt', self.uvs), ('vn', self.normals)]:
            scale = METERS_TO_GAME if kind == 'v' else 1
            lines.extend(kind + ' ' + ' '.join(f'{value*scale:.7f}' for value in p) for p in points)
        for name,faces in self.objects.items():
            lines.extend([f'o {name}', f'usemtl {MODEL}', 's off', *faces])
        path.write_text('\n'.join(lines) + '\n', encoding='ascii')


TRANSOM_STATION = -90.9
STERN_RAKE_START = -76.0
TRANSOM_WATERLINE_Z = -88.30
# NH 107676 and later photos show the same structural stern openings.
# Each entry is center X and Y, width, height, corner radius, and recess depth.
TRANSOM_PORTS = (
    (-3.72, 6.55, 4.25, 1.85, .48, 2.05),
    (-.72, 7.04, .48, .86, .08, .38),
    (0, 5.60, .48, .40, .12, .46),
    (.72, 7.04, .48, .86, .08, .38),
    (3.72, 6.55, 4.25, 1.85, .48, 2.05),
)
STERN_QUARTER_PORT = (-89.15, -85.60, 6.65, 8.15)

# Hull station and half-breadths from the keel to the underside of the flight deck.
HULL = [
    (TRANSOM_STATION, (1.00, 1.29, 1.62, 2.08, 8.50, 11.20)), (-87, (1.75, 2.90, 3.65, 4.90, 9.15, 11.95)),
    (-81, (2.25, 4.45, 6.10, 7.55, 10.48, 12.70)), (-72, (2.6, 6.4, 8.1, 9.7, 10.8, 13.0)),
    (-60, (5.9, 9.0, 10.6, 11.0, 11.6, 13.0)), (-47, (8.4, 11.1, 12.1, 12.4, 12.5, 13.0)),
    (-32, (9.8, 11.9, 12.6, 12.8, 12.8, 13.0)), (-13, (9.8, 11.9, 12.6, 12.8, 12.8, 13.0)),
    (10, (9.8, 11.9, 12.6, 12.8, 12.8, 13.0)), (32, (8.9, 11.8, 12.4, 12.8, 12.8, 13.0)),
    (48, (7.4, 10.2, 11.3, 12.0, 12.3, 13.0)), (62, (5.1, 8.6, 9.4, 10.9, 11.5, 12.6)),
    (73, (2.4, 6.2, 7.2, 9.1, 10.2, 12.0)), (82, (0.8, 3.8, 4.6, 6.35, 8.25, 11.30)),
    (87, (0.25, 1.85, 2.85, 4.2, 5.8, 9.75)), (89.7, (0.10, 0.8, 1.4, 2.35, 3.3, 7.4)),
    (91.0, (0.04, 0.24, 0.48, 0.9, 1.45, 4.2)), (91.7448, (0, 0, 0, 0, 0, 0)),
]
LEVELS = [-8.84, -3.8, -0.9, 0.42, 8.2, 13.71]
# The deck rounds off in plan above the narrower, raked stem visible in NH 107676.
FORWARD_DECK_EDGE = [(48, 13.0), (70, 13.0), (77, 12.75), (83, 11.95), (87, 10.55),
                     (89, 9.0), (90.3, 7.35), (91.15, 4.85), (91.57, 2.55), (91.7448, 0)]
STEM_RAKE_START = 66
STEM_RAKE = .30
# Tripoli's aerial photographs and FM 1-564 figure 4-2 establish the spotting plan.
DECK_SPOTS = [
    (2, -8.5, 60), (3, -8.5, 28), (4, -8.5, -4),
    (5, -8.5, -35), (7, -8.5, -68),
]
TRAMWAY_X = -4.55
TRAMWAY_WIDTH = 1.00


def deck_outline(stations):
    port = [(-flight_deck_width(z), z) for z in stations]
    return port + [(-x, z) for x, z in reversed(port) if x != 0]


def lerp(a, b, ratio):
    return a + (b - a) * ratio


def fair_curve(knots, values, query):
    i = max(0, min(bisect_right(knots, query) - 1, len(knots) - 2))
    width = knots[i + 1] - knots[i]
    t = (query - knots[i]) / width

    def slope(j):
        if j == 0:
            return (values[1] - values[0]) / (knots[1] - knots[0])
        if j == len(knots) - 1:
            return (values[j] - values[j - 1]) / (knots[j] - knots[j - 1])
        left = (values[j] - values[j - 1]) / (knots[j] - knots[j - 1])
        right = (values[j + 1] - values[j]) / (knots[j + 1] - knots[j])
        return 2 * left * right / (left + right) if left * right > 0 else 0

    return (2*t**3 - 3*t**2 + 1)*values[i] + (-2*t**3 + 3*t**2)*values[i+1] + (t**3 - 2*t**2 + t)*width*slope(i) + (t**3 - t**2)*width*slope(i+1)


STATIONS = [z for z, widths in HULL]
LEVEL_WIDTHS = list(zip(*(widths for z, widths in HULL)))
FORWARD_DECK_STATIONS, FORWARD_DECK_WIDTHS = zip(*FORWARD_DECK_EDGE)


def flight_deck_width(z):
    if z <= FORWARD_DECK_STATIONS[0]:
        return fair_curve(STATIONS, LEVEL_WIDTHS[-1], z)
    return fair_curve(FORWARD_DECK_STATIONS, FORWARD_DECK_WIDTHS, z)


def transom_z(y):
    """Aft plating position at the given height above the waterline."""
    if y < 0:
        return TRANSOM_WATERLINE_Z - y*.60
    return lerp(TRANSOM_WATERLINE_Z, TRANSOM_STATION, min(y/LEVELS[-1], 1))


def hull_level(y):
    i = max(0, min(bisect_right(LEVELS, y)-1, len(LEVELS)-2))
    return i + (y-LEVELS[i]) / (LEVELS[i+1]-LEVELS[i])


def hull_surface(z, blend):
    # The bow rakes from its foot and the stern rises above the shaft.
    level = min(int(blend), len(LEVELS) - 2)
    ratio = blend - level
    width = lerp(fair_curve(STATIONS, LEVEL_WIDTHS[level], z), fair_curve(STATIONS, LEVEL_WIDTHS[level+1], z), ratio)
    y = lerp(LEVELS[level], LEVELS[level+1], ratio)
    if z < -60:
        y += min(4.7, (-60-z)*.17) * max(0, 1-blend/2)
    if z < -64 and y < LEVELS[2]:
        # Fair the lower stern up over the screw's swept disk.
        rise = min(1, (-64-z)/14)
        raised = lerp(-1.24, LEVELS[2], (y-LEVELS[0])/(LEVELS[2]-LEVELS[0]))
        y = lerp(y, raised, rise*rise*(3-2*rise))
    end_fairing = sin((z - TRANSOM_STATION) / (STATIONS[-1] - TRANSOM_STATION) * pi) ** 2
    if blend < 2:
        width += .34 * end_fairing * sin(pi * blend / 2)
    stern_factor = max(0, STERN_RAKE_START-z) / (STERN_RAKE_START-TRANSOM_STATION)
    actual_z = z + stern_factor * (transom_z(y)-TRANSOM_STATION)
    actual_z -= (1-blend/5) * max(0, z-STEM_RAKE_START) * STEM_RAKE
    return (width, y, actual_z)


def hull_normal(z, blend, sign):
    left = hull_surface(max(STATIONS[0], z-.06), blend)
    right = hull_surface(min(STATIONS[-1], z+.06), blend)
    low = hull_surface(z, max(0,blend-.006))
    high = hull_surface(z, min(5,blend+.006))
    nx, ny, nz = unit(cross(sub(high, low), sub(right, left)))
    return (sign*nx, ny, nz)


def transom_port_edges(port, y):
    x, center_y, width, height, radius, _ = port
    corner_y = max(0, abs(y-center_y) - (height/2-radius))
    half_width = width/2 - radius + sqrt(max(0, radius**2 - corner_y**2))
    return x-half_width, x+half_width


def transom(mesh, bands):
    # Slice the plating at every opening edge so each opening has a real lip
    # and a dark bulkhead set forward of the sloping exterior face.
    profile = [hull_surface(TRANSOM_STATION, blend) for blend in range(len(LEVELS))]
    widths, heights, _ = zip(*profile)

    def edges_at(y, ports):
        i = max(0, min(bisect_right(heights,y)-1, len(heights)-2))
        width = lerp(widths[i], widths[i+1], (y-heights[i])/(heights[i+1]-heights[i]))
        cuts = [x for port in ports for x in transom_port_edges(port,y)]
        return [-width, *cuts, width]

    rows = {0, *(hull_surface(TRANSOM_STATION, blend)[1] for blend in bands)}
    for _, center_y, _, height, radius, _ in TRANSOM_PORTS:
        for i in range(5):
            offset = height/2 - radius + radius*sin(i*pi/8)
            rows.update((center_y-offset, center_y+offset))
    rows = sorted(rows)
    for low, high in zip(rows,rows[1:]):
        mid = (low+high)/2
        ports = [port for port in TRANSOM_PORTS if abs(mid-port[1]) < port[3]/2]
        starts, ends = edges_at(low,ports), edges_at(high,ports)
        aft, fore = transom_z(low), transom_z(high)
        material = 'primer' if high <= heights[2] else 'boot' if high <= heights[3] else 'hull'
        for i in range(0,len(starts),2):
            mesh.face([(starts[i],low,aft),(starts[i+1],low,aft),(ends[i+1],high,fore),(ends[i],high,fore)], material, (0,0,-1))
        for port in ports:
            depth = port[-1]
            left0, right0 = transom_port_edges(port,low)
            left1, right1 = transom_port_edges(port,high)
            mesh.face([(left0,low,aft),(left0,low,aft+depth),(left1,high,fore+depth),(left1,high,fore)], 'hull_dark', (1,0,0))
            mesh.face([(right0,low,aft),(right0,low,aft+depth),(right1,high,fore+depth),(right1,high,fore)], 'hull_dark', (-1,0,0))
            mesh.face([(left0,low,aft+depth),(right0,low,aft+depth),(right1,high,fore+depth),(left1,high,fore+depth)], 'black', (0,0,-1))
    for port in TRANSOM_PORTS:
        for sign in (-1,1):
            y = port[1] + sign*port[3]/2
            x0, x1 = transom_port_edges(port,y)
            z0 = transom_z(y)
            z1 = z0 + port[-1]
            sill = 'steel' if sign < 0 and port[3] > 1 else 'hull_dark'
            mesh.face([(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)], sill, (0,-sign,0))


def stern_quarter_port(mesh, sign, stations, bands, aft, fore, bottom, top):
    # The swept quarter opening below each tub follows the adjacent plating.
    along = [station for station in stations if aft <= station <= fore]
    levels = [blend for blend in bands if bottom <= blend <= top]
    rim = ([(station,bottom) for station in along[:-1]]
           + [(fore,blend) for blend in levels[:-1]]
           + [(station,top) for station in reversed(along[1:])]
           + [(aft,blend) for blend in reversed(levels[1:])])
    edge = [(sign*x,y,z) for x,y,z in (hull_surface(station, blend) for station,blend in rim)]
    lining = [(x-sign*.82,y,z) for x,y,z in edge]
    mesh.face(lining, 'black', (sign,0,0))
    center_y = sum(point[1] for point in edge) / len(edge)
    center_z = sum(point[2] for point in edge) / len(edge)
    for i, point in enumerate(edge):
        j = (i+1) % len(edge)
        inside = (0, center_y-(point[1]+edge[j][1])/2, center_z-(point[2]+edge[j][2])/2)
        mesh.face([point,edge[j],lining[j],lining[i]], 'hull_dark', inside)


def hull_skin(mesh):
    # Cut below the lowered lift's underframe as well as the hangar floor.
    span = ceil((STATIONS[-1]-STATIONS[0])/2.2)
    quarter_aft, quarter_fore, quarter_bottom, quarter_top = STERN_QUARTER_PORT
    quarter_bottom, quarter_top = hull_level(quarter_bottom), hull_level(quarter_top)
    hangar_stations = {z for ends in HANGAR_BOUNDS.values() for z in ends}
    stations = sorted({*STATIONS, *hangar_stations, quarter_aft, quarter_fore,
                       *(lerp(STATIONS[0],STATIONS[-1],i/span) for i in range(span+1))})
    sill = hull_level(HANGAR_SILL)
    bands = sorted({*(i/4 for i in range(21)), sill, quarter_bottom, quarter_top, hull_level(0)})
    for sign in (-1, 1):
        aft, fore = HANGAR_BOUNDS[sign]
        for z0,z1 in zip(stations,stations[1:]):
            for low,high in zip(bands,bands[1:]):
                if z0 >= aft and z1 <= fore and low >= sill:
                    continue
                if z0 >= quarter_aft and z1 <= quarter_fore and low >= quarter_bottom and high <= quarter_top:
                    continue
                corners = [(z0,low),(z1,low),(z1,high),(z0,high)]
                points = [(sign*x, y, z) for x,y,z in (hull_surface(z, blend) for z,blend in corners)]
                normals = [hull_normal(z,blend,sign) for z,blend in corners]
                color = 'primer' if high <= 2 else 'boot' if high <= 3 else 'topside'
                mesh.face(points,color,(sign,0,0),normals)
        stern_quarter_port(mesh,sign,stations,bands,quarter_aft,quarter_fore,quarter_bottom,quarter_top)
        for low,high in zip(bands,bands[1:]):
            a,b = [(sign*x,y,z) for x,y,z in (hull_surface(stations[-1],low),hull_surface(stations[-1],high))]
            color = 'primer' if high <= 2 else 'boot' if high <= 3 else 'hull'
            mesh.face([a,b,(0,b[1],b[2]),(0,a[1],a[2])],color,(0,0,1))
    transom(mesh,bands)
    for z0,z1 in zip(stations,stations[1:]):
        x0,y0,a = hull_surface(z0,0)
        x1,y1,b = hull_surface(z1,0)
        mesh.face([(-x0,y0,a),(-x1,y1,b),(x1,y1,b),(x0,y0,a)],'primer',(0,-1,0))


def deck_section(aft, fore, port_edge=None, starboard_edge=None):
    count = ceil((fore-aft)/2.2)
    points = [lerp(aft,fore,i/count) for i in range(count+1)]
    points = sorted({*points, *(z for z in FORWARD_DECK_STATIONS if aft < z < fore)})
    port = [(-flight_deck_width(z),z) for z in points] if port_edge is None else [(port_edge,aft),(port_edge,fore)]
    starboard = [(flight_deck_width(z),z) for z in reversed(points)] if starboard_edge is None else [(starboard_edge,fore),(starboard_edge,aft)]
    return port + starboard


def hull(mesh):
    hull_skin(mesh)
    starboard_aft,starboard_fore = HANGAR_BOUNDS[1]
    port_aft,port_fore = HANGAR_BOUNDS[-1]
    sections = [
        deck_section(STATIONS[0],starboard_aft),
        deck_section(starboard_aft,starboard_fore,starboard_edge=LIFT_INBOARD[1]-LIFT_RUNNING_GAP),
        deck_section(starboard_fore,port_aft),
        deck_section(port_aft,port_fore,port_edge=-LIFT_INBOARD[-1]+LIFT_RUNNING_GAP),
        deck_section(port_fore,STATIONS[-1]),
    ]
    for section in sections:
        mesh.slab(section,13.71,DECK_HEIGHT,'steel_dark','deck')


def elevator_hangar(mesh, side):
    aft, fore = HANGAR_BOUNDS[side]
    inboard = LIFT_INBOARD[side]-LIFT_RUNNING_GAP
    center = LIFT_STATION[side]

    def box(x0,x1,y0,y1,z0,z1,color,top=None):
        left, right = sorted((side*x0,side*x1))
        mesh.box(left,right,y0,y1,z0,z1,color,top)

    # Leave the lift well clear between the deck edge and the recessed sill.
    box(-HANGAR_BACK,inboard,8.09,HANGAR_FLOOR,aft,fore,'hull_dark','hangar_floor')
    if inboard < 12.73:
        box(inboard,12.73,HANGAR_SILL-.25,HANGAR_SILL,aft,fore,'steel_dark')
    box(inboard-.16,inboard,HANGAR_SILL,8.09,aft,fore,'hangar_recess')
    box(-HANGAR_BACK-.25,-HANGAR_BACK,HANGAR_FLOOR,13.69,aft,fore,'hangar_recess')
    box(-HANGAR_BACK,inboard,13.69,13.71,aft,fore,'hangar_recess')
    for z0,z1,into_bay in [(aft-.24,aft,1),(fore,fore+.24,-1)]:
        box(-HANGAR_BACK,13.0,HANGAR_SILL,13.69,z0,z1,'hangar_recess')
        brace = .012 * into_bay
        guide = .020 * into_bay
        stop = .027 * into_bay
        for x in (-6.8,-4.2,-.5,3.4,7.8,10.26,12.65):
            box(x-.13,x+.13,HANGAR_SILL,13.61,z0+brace,z1+brace,'steel_dark')
        box(12.57,13.19,HANGAR_SILL,13.95,z0+guide,z1+guide,'steel_light')
        box(12.55,13.22,HANGAR_SILL,8.18,z0+stop,z1+stop,'black')
    # The header sits behind the deck edge rather than bridging the lift well.
    box(inboard-.25,inboard-.025,13.67,13.88,aft,fore,'steel_dark')
    for x in (-5.7,-1.0,3.8,8.6):
        for z in (center-7.52,center+7.52):
            box(x-.14,x+.14,13.33,13.69,z-.23,z+.23,'steel_dark')
            box(x-.14,x+.14,13.28,13.35,z-.17,z+.17,'hangar_lamp')
    for z in (center-6.9,center+6.9):
        for x in (-5.5,-4,-2.5,-1,.5,2,3.5,5,6.5,8,9.45):
            box(x-.28,x+.28,8.55,8.565,z-.068,z+.068,'yellow')
        box(-HANGAR_BACK+.02,-HANGAR_BACK+.19,9.10,9.79,z-.35,z+.35,'red')
    box(-HANGAR_BACK,-HANGAR_BACK+.18,8.54,10.55,center-.68,center+.68,'steel_dark')
    box(-HANGAR_BACK+.17,-HANGAR_BACK+.23,10.78,11.11,center-.36,center+.42,'hangar_lamp')


def elevator_footprint(side, inset=0):
    # The 50 by 34 ft solid plate excludes the projecting safety nets.
    inner = side*(LIFT_INBOARD[side]+inset)
    outer = side*(LIFT_INBOARD[side]+LIFT_WIDTH-inset)
    center = LIFT_STATION[side]
    half_length = LIFT_LENGTH/2-inset
    return [(inner,center-half_length),(outer,center-half_length),
            (outer,center+half_length),(inner,center+half_length)]


def elevator_net(mesh, start, end, offset):
    # Model the metal net frame and its open grid directly in the lift mesh.
    x0, z0 = start
    x1, z1 = end
    dx, dz = offset
    for across in (0,.33,.67,1):
        y = 13.96 - .21*across
        radius = .032 if across in (0,1) else .014
        mesh.bar((x0+dx*across,y,z0+dz*across),(x1+dx*across,y,z1+dz*across),radius,'steel_light',4)
    count = ceil(sqrt((x1-x0)**2+(z1-z0)**2)/.35)
    for i in range(count+1):
        x, z = lerp(x0,x1,i/count), lerp(z0,z1,i/count)
        mesh.bar((x,13.96,z),(x+dx,13.75,z+dz),.025 if i in (0,count) else .013,'steel_light',4)


def elevator_platform(mesh, side):
    footprint = elevator_footprint(side)
    (inner,aft), (outer,_), (_,fore), _ = footprint
    mesh.slab(footprint,13.37,DECK_HEIGHT,'steel_dark','deck')
    # The deep section of each transverse truss starts outside the hull plating.
    root = side*max(13.45,LIFT_INBOARD[side]+.10)
    tip = outer-side*.15
    for offset in (-6.62,-4.42,-2.21,0,2.21,4.42,6.62):
        z = LIFT_STATION[side]+offset
        x0,x1 = sorted((inner+side*.07,tip))
        mesh.box(x0,x1,13.17,13.40,z-.13,z+.13,'steel_dark')
        points = [lerp(root,tip,i/4) for i in range(5)]
        lower = [12.63,12.66,12.80,12.95,13.22]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            mesh.bar((a,lower[i],z),(b,lower[i+1],z),.061,'steel_dark',4)
            mesh.bar((a,lower[i],z),(b,13.33,z),.053,'steel',4)
    # The short side nets start outside the hull and jambs, so they clear the well.
    net_root = side*max(13.45,LIFT_INBOARD[side]+.15)
    elevator_net(mesh,(net_root,aft),(outer,aft),(0,-.95))
    elevator_net(mesh,(outer,aft),(outer,fore),(side*1.25,0))
    elevator_net(mesh,(net_root,fore),(outer,fore),(0,.95))
    for z, direction in ((aft,-1),(fore,1)):
        for fraction in (.33,.67,1):
            y = 13.96-.21*fraction
            radius = .032 if fraction == 1 else .014
            mesh.bar((outer,y,z+direction*.95*fraction),
                     (outer+side*1.25*fraction,y,z),radius,'steel_light',4)


def aircraft_elevator(mesh, side, name):
    x = side*(LIFT_INBOARD[side]+LIFT_WIDTH/2)
    mesh.object(name, (x,DECK_HEIGHT,LIFT_STATION[side]))
    elevator_platform(mesh, side)
    aft, fore = HANGAR_BOUNDS[side]
    guide_x = side*max(12.79,LIFT_INBOARD[side]+.22)
    for z in (aft+.44,fore-.44):
        mesh.box(guide_x-.18,guide_x+.18,12.96,13.39,z-.25,z+.25,'steel_light')


def railing(mesh, path, height=.98, spacing=2.6, color='steel_light'):
    for a,b in zip(path,path[1:]):
        distance = sqrt(dot(sub(b,a),sub(b,a)))
        count = ceil(distance/spacing)
        if not count:
            continue
        for i in range(count+1):
            x,y,z = (lerp(start,end,i/count) for start,end in zip(a,b))
            mesh.bar((x,y,z),(x,y+height,z),.048,color,4)
        for level in (.48,1):
            start = (a[0],a[1]+height*level,a[2])
            end = (b[0],b[1]+height*level,b[2])
            mesh.bar(start,end,.045 if level==1 else .028,color,4)


def ladder(mesh, x, z, y0, y1, face='side', lower_x=None):
    offsets = [(.26,0),(-.26,0)] if face == 'end' else [(0,.26),(0,-.26)]
    lower_x = x if lower_x is None else lower_x
    for dx,dz in offsets:
        mesh.bar((lower_x+dx,y0,z+dz),(x+dx,y1,z+dz),.039,'steel_light',4)
    count = ceil((y1-y0)/.3)
    for i in range(count):
        y = lerp(y0+.12,y1-.12,i/count)
        rung_x = lerp(lower_x,x,(y-y0)/(y1-y0))
        a,b = [(rung_x+dx,y,z+dz) for dx,dz in offsets]
        mesh.bar(a,b,.027,'steel_light',4)


def hatch(mesh, x, z, y, sign, narrow=False):
    half_width = .34 if narrow else .48
    hull = sorted([x,x+.105*sign])
    mesh.box(*hull,y,y+1.90,z-half_width,z+half_width,'steel_dark')
    sill = sorted([x+.11*sign,x+.16*sign])
    mesh.box(*sill,y+.048,y+1.81,z-half_width+.055,z+half_width-.055,'steel')
    handle = sorted([x+.17*sign,x+.25*sign])
    mesh.box(*handle,y+.87,y+.95,z+.16,z+.36,'hull_dark')
    mesh.box(*handle,y+1.78,y+1.97,z-half_width-.06,z+half_width+.06,'steel_light')


def bridge_storey(mesh, footprint, floor, sill, lintel, roof, pane_counts):
    # The glass tilts outward at the head, just below the projecting roof edge.
    cx = sum(x for x,z in footprint)/len(footprint)
    cz = sum(z for x,z in footprint)/len(footprint)
    window_heads = [(cx + (x-cx)*1.037, cz + (z-cz)*1.021) for x,z in footprint]
    canopy = [(cx + (x-cx)*1.078, cz + (z-cz)*1.046) for x,z in footprint]
    mesh.slab(footprint, floor, sill, 'steel', 'walkway')
    mesh.slab(window_heads, lintel, roof - .10, 'steel', 'walkway')
    mesh.slab(canopy, roof - .10, roof, 'steel_light', 'walkway')

    for i, count in enumerate(pane_counts):
        j = (i + 1) % len(footprint)
        a, b = footprint[i], footprint[j]
        c, d = window_heads[i], window_heads[j]
        outward = unit((a[1] - b[1], 0, b[0] - a[0]))

        def surface(start, end, inset=0):
            return [
                (lerp(a[0], b[0], start) - outward[0] * inset, sill, lerp(a[1], b[1], start) - outward[2] * inset),
                (lerp(c[0], d[0], start) - outward[0] * inset, lintel, lerp(c[1], d[1], start) - outward[2] * inset),
                (lerp(c[0], d[0], end) - outward[0] * inset, lintel, lerp(c[1], d[1], end) - outward[2] * inset),
                (lerp(a[0], b[0], end) - outward[0] * inset, sill, lerp(a[1], b[1], end) - outward[2] * inset),
            ]

        if count == 0:
            mesh.face(surface(0, 1), 'steel', outward)
            continue

        for k in range(count):
            start, end = k / count, (k + 1) / count
            left, right = (k + .060) / count, (k + .940) / count
            mesh.face(surface(start, left), 'steel_light', outward)
            mesh.face(surface(right, end), 'steel_light', outward)
            pane = surface(left, right, .024)
            edges = surface(left, right)
            mesh.face(pane, 'glass', outward)
            center = tuple(sum(corner[axis] for corner in pane) / 4 for axis in range(3))
            for p, q in ((0, 1), (1, 2), (2, 3), (3, 0)):
                midpoint = tuple((edges[p][axis] + edges[q][axis]) / 2 for axis in range(3))
                mesh.face([edges[p], edges[q], pane[q], pane[p]], 'steel_dark', sub(center, midpoint))


def aft_flight_control(mesh):
    cabin = [(7.01,-15.38),(6.70,-14.39),(6.70,-9.93),(7.38,-8.75),
             (10.27,-8.75),(10.27,-14.67),(9.52,-15.54)]
    bridge_storey(mesh, cabin, 18.44, 19.38, 20.15, 20.63, (1,4,1,0,0,0,3))
    # Cantilevered cabin and the narrow gallery visible below its windows.
    gallery = [(6.91,-15.37),(6.33,-14.61),(6.33,-10.15),(7.22,-8.73),(7.62,-8.73),(7.62,-15.37)]
    mesh.slab(gallery,18.40,18.67,'steel_dark','walkway')
    railing(mesh,[(x,18.67,z) for x,z in gallery[:4]],height=.57,spacing=1.35)
    for x,z in ((8.72,-14.06),(8.14,-10.51)):
        mesh.bar((x,17.00,z),(6.58,18.48,z),.106,'steel_dark',4)


def aft_radome(mesh):
    # The 1972 profile and NH 107676 place this enclosure on a raised aft platform.
    cx, cz = 12.18, -14.65
    deck_y = 20.70
    deck = [(9.10,-16.99),(9.10,-12.68),(9.96,-11.78),(14.57,-11.78),
            (15.36,-12.72),(15.36,-16.95),(14.53,-17.88),(9.96,-17.88)]
    mesh.slab(deck,deck_y-.27,deck_y,'steel','walkway')
    rim = [(lerp(x,cx,.035),deck_y,lerp(z,cz,.035)) for x,z in deck]
    railing(mesh,rim+rim[:1],height=.78,spacing=1.36)
    leg_bottom, leg_top, leg_z = 13.98, deck_y-.16, -16.25
    for foot,head,brace in ((9.70,9.70,9.70),(12.66,14.64,14.06)):
        mesh.bar((foot,leg_bottom,leg_z),(head,leg_top,leg_z),.132,'steel_dark',8)
        mesh.bar((brace,17.05,-13.90),(head,leg_top,leg_z),.110,'steel',4)
    for y in (17.38,19.95):
        x = lerp(12.66,14.64,(y-leg_bottom)/(leg_top-leg_bottom))
        mesh.bar((9.70,y,leg_z),(x,y,leg_z),.095,'steel',4)

    radius, shoulder = 2.55, 21.80
    directions = [(cos(2*pi*i/32),sin(2*pi*i/32)) for i in range(32)]
    # A straight-sided skirt supports the rounded cover. Smooth normals keep the
    # silhouette distinct from the faceted steel platform beneath it.
    rings = [(deck_y+.17,radius,0)]
    rings.extend((shoulder+radius*sin(a),radius*cos(a),a) for a in (i*pi/16 for i in range(8)))
    for (ay,ar,aa),(by,br,ba) in zip(rings,rings[1:]):
        for i,(x0,z0) in enumerate(directions):
            x1,z1 = directions[(i+1)%len(directions)]
            points = [(cx+r*x,y,cz+r*z) for x,z,y,r in
                      ((x0,z0,ay,ar),(x1,z1,ay,ar),(x1,z1,by,br),(x0,z0,by,br))]
            normals = [(x*cos(a),sin(a),z*cos(a)) for x,z,a in
                       ((x0,z0,aa),(x1,z1,aa),(x1,z1,ba),(x0,z0,ba))]
            mesh.face(points,'steel_light',(x0+x1,0,z0+z1),normals)
    y,r,a = rings[-1]
    for i,(x0,z0) in enumerate(directions):
        x1,z1 = directions[(i+1)%len(directions)]
        mesh.face([(cx+r*x0,y,cz+r*z0),(cx+r*x1,y,cz+r*z1),(cx,shoulder+radius,cz)],
                  'steel_light',(0,1,0),[(x0*cos(a),sin(a),z0*cos(a)),
                                       (x1*cos(a),sin(a),z1*cos(a)),(0,1,0)])
    mesh.bar((cx,deck_y+.09,cz),(cx,deck_y+.22,cz),radius+.045,'steel',32)


def gallery_bulwark(mesh, path, deck_y, height):
    for (x0,z0),(x1,z1) in zip(path,path[1:]):
        dx, dz = x1-x0, z1-z0
        length = sqrt(dx*dx + dz*dz)
        nx, nz = .065*dz/length, -.065*dx/length
        panel = [(x0+nx,z0+nz),(x1+nx,z1+nz),(x1-nx,z1-nz),(x0-nx,z0-nz)]
        mesh.slab(panel,deck_y-.035,deck_y+height,'steel')
        mesh.bar((x0,deck_y+height,z0),(x1,deck_y+height,z1),.049,'steel_light',4)


def island_access_stair(mesh, x0, x1, foot_z, landing_z, y_top):
    # NH 107676 shows the stair disappearing behind the lower gallery bulwark.
    steps = 13
    for i in range(1,steps+1):
        y = lerp(DECK_HEIGHT,y_top,i/steps)
        aft = lerp(foot_z,landing_z,i/steps)
        fore = lerp(foot_z,landing_z,(i-1)/steps)
        mesh.box(x0+.035,x1-.035,y-.075,y,aft,min(foot_z,fore+.055),'steel_dark','walkway')
    for x in (x0+.08,x1-.08):
        mesh.bar((x,DECK_HEIGHT-.015,foot_z),(x,y_top-.12,landing_z-.15),.071,'steel_dark',4)
        railing(mesh,[(x,DECK_HEIGHT,foot_z),(x,y_top,landing_z)],height=.78,spacing=1.02)


def island_galleries(mesh, base, bridge_roof):
    # A solid bulwark follows the flight-deck side and wraps the forward ends.
    lower = [(7.69,-15.58),(6.34,-9.19),(6.34,12.24),(7.46,17.70),
             (10.97,20.06),(14.57,17.98),(15.31,10.22),(15.31,-12.64),(14.53,-15.58)]
    deck_y = 17.15
    for i,point in enumerate(base):
        if i == 1:
            continue
        j = (i+1)%len(base)
        mesh.slab([lower[i],lower[j],base[j],point],deck_y-.23,deck_y,'steel_dark','walkway')
    # A stairwell interrupts the gallery floor. Its outer flange carries the
    # continuous bulwark, and the lower deckhouse roof provides the inboard passage.
    edge, wall, guard_edge = 6.34, 7.50, 6.52
    landing, opening_fore, foot = -1.18, 2.24, 3.06
    mesh.slab([lower[1],(edge,landing),(wall,landing),base[1]],deck_y-.23,deck_y,'steel_dark','walkway')
    mesh.box(edge,guard_edge,deck_y-.23,deck_y,landing,opening_fore,'steel_dark','walkway')
    mesh.slab([(edge,opening_fore),lower[2],base[2],(wall,opening_fore)],deck_y-.23,deck_y,'steel_dark','walkway')
    gallery_bulwark(mesh,lower[:7],deck_y,.81)
    starboard_paths = [[lower[6],(15.31,-9.06)],[(15.31,-9.86)]+lower[7:]+lower[:1]]
    for path in starboard_paths:
        railing(mesh,[(x,deck_y,z) for x,z in path],height=.85,spacing=1.68)
    island_access_stair(mesh,guard_edge,wall-.018,foot,landing,deck_y)
    for z in (-7.45,-3.28,3.62,8.35,12.04):
        mesh.bar((7.53,15.87,z),(6.53,deck_y-.12,z),.087,'steel_dark',4)

    # The narrower gallery stops just forward of the aft flight-control cabin.
    upper = [(7.43,14.71),(6.65,12.30),(6.65,3.31),(6.86,2.22),(6.86,-7.95)]
    inner = [(8.04,14.71),(7.80,12.30),(7.85,3.31),(9.62,2.22),(9.62,-7.95)]
    upper_y = 19.55
    for (a,b),(c,d) in zip(zip(upper,inner),zip(upper[1:],inner[1:])):
        mesh.slab([a,c,d,b],upper_y-.20,upper_y,'steel_dark','walkway')
    gallery_bulwark(mesh,upper+[inner[-1]],upper_y,.76)
    for x,z in ((6.86,-6.77),(6.86,-2.48),(6.65,5.19),(6.65,10.76)):
        root_x,root_y = (9.53,18.46) if z < 2.3 else (7.80,17.98)
        mesh.bar((root_x,root_y,z),(x+.12,upper_y-.10,z),.076,'steel_dark',4)

    # Keep the bridge roof and small starboard service landing in open rail.
    railing(mesh,[(x,22.22,z) for x,z in bridge_roof],height=.79,spacing=1.60)
    mesh.box(13.90,15.47,19.34,19.55,-11.08,-7.28,'steel_dark','walkway')
    railing(mesh,[(14.05,19.55,-11.05),(15.41,19.55,-11.05),(15.41,19.55,-9.86)],height=.79,spacing=1.5)
    railing(mesh,[(15.41,19.55,-9.06),(15.41,19.55,-7.31),(14.05,19.55,-7.31)],height=.79,spacing=1.5)
    ladder(mesh,15.48,-9.46,17.10,19.78,lower_x=15.27)


def island(mesh):
    base = [(8.65,-15.0),(7.5,-9),(7.5,12.1),(8.4,17.1),(11.0,19.2),(13.8,17.4),(14.5,10.1),(14.5,-12.5),(13.8,-15.0)]
    mesh.slab(base, 13.75, 17.1, 'steel', 'walkway')
    # The forward island has two independently glazed decks. The lower face
    # projects slightly forward, with the aft flight-control cabin separate.
    lower_bridge = [
        (7.45,2.9), (7.44,9.1), (7.44,13.7), (8.40,17.12),
        (10.08,18.63), (12.66,18.63), (14.62,16.94), (15.25,13.6),
        (15.25,9.2), (15.25,2.9),
    ]
    upper_bridge = [
        (7.67,3.4), (7.67,10.0), (7.67,13.35), (8.59,16.12),
        (10.25,17.92), (12.51,17.92), (14.24,16.16), (15.03,13.08),
        (15.03,10.0), (15.03,3.4),
    ]
    bridge_storey(mesh, lower_bridge, 17.05, 18.25, 19.13, 19.49, (0,3,1,2,4,2,1,3,0,0))
    bridge_storey(mesh, upper_bridge, 19.46, 20.46, 21.38, 22.22, (0,2,2,1,3,1,2,2,0,0))
    mesh.box(9.5,14.0,17.06,21.0,-13.5,3.0,'steel','walkway')
    stack = [(9.0,-10.8),(8.6,-7.7),(9.0,-3.9),(10.0,-2.8),
             (13.5,-2.8),(14.6,-3.8),(14.6,-9.7),(13.5,-10.8)]
    mesh.slab(stack, 20.95, 27.4, 'steel', 'stack')
    cap_rim = [(11.7 + (x-11.7)*1.045,-5.2+(z+5.2)*1.035) for x,z in stack]
    mesh.slab(cap_rim,26.93,27.48,'stack','black')
    mesh.slab([(10.0,-10.0),(9.9,-6.1),(10.4,-3.25),(13.8,-3.25),(13.5,-10.0)], 27.4, 28.05, 'stack', 'black')
    for z in (-7.95, -4.32):
        mesh.bar((11.76,27.9,z),(11.76,28.4,z),.97,'steel_dark',14,.89)
        mesh.bar((11.76,28.36,z),(11.76,28.426,z),.78,'black',14)
    for z in (-12.9, -8.7, -4.5, -.5, 3.0, 7.4, 11.5):
        mesh.box(14.48,14.59,15.0,16.95,z,z+.68,'steel_dark')
    aft_flight_control(mesh)
    aft_radome(mesh)
    island_galleries(mesh,base,upper_bridge)
    for z in (-7.5,-4.8,-2,4.6,8.1,11.45):
        hatch(mesh,7.50,z,14.07,-1)
        mesh.box(7.40,7.54,16.32,16.62,z-.27,z+.27,'hangar_lamp')
    for z in (-9.10,-7.56,-6.02,-4.48):
        mesh.box(14.55,14.72,22.2,25.08,z-.45,z+.45,'steel_dark')
        for y in (22.42,22.78,23.14,23.50,23.86,24.22,24.58,24.94):
            mesh.box(14.71,14.80,y-.047,y+.047,z-.37,z+.37,'black')
    mesh.bar((15.16,20.2,14.0),(15.55,20.37,14.13),.15,'green',8)
    mesh.bar((7.56,20.0,14.0),(7.10,20.21,14.13),.15,'red',8)
    mesh.box(9.54,10.77,22.24,22.55,15.0,15.93,'steel')
    mesh.bar((10.03,22.55,15.45),(10.03,23.01,15.45),.37,'steel_light',8,.29)
    mesh.bar((10.03,22.91,15.45),(10.03,23.30,16.58),.22,'steel_dark',8,.30)
    mesh.bar((13.85,22.2,16.02),(13.85,23.1,16.02),.18,'steel_light',8)
    mesh.bar((13.85,22.84,16.02),(13.85,23.14,17.14),.14,'steel',8,.20)


def mast_and_crane(mesh):
    # Baker's profile and the July 1973 photograph show a pole with three stages.
    cx, cz = 11.25, 4.35
    mesh.bar((cx,22.16,cz),(cx,22.60,cz),.65,'steel_dark',16,.48)
    mesh.bar((cx,22.50,cz),(cx,33.61,cz),.46,'steel',16,.31)
    mesh.bar((cx,33.52,cz),(cx,37.08,cz),.29,'steel_dark',12,.23)
    mesh.bar((cx,36.99,cz),(cx,42.05,cz),.23,'steel',12,.155)
    for y,span,depth in ((33.50,2.78,.83),(36.95,4.00,.80),(41.85,3.92,.61)):
        gallery = [(cx-span,cz-.29),(cx-span,cz+.32),(cx-span+.78,cz+depth),
                   (cx+span-.78,cz+depth),(cx+span,cz+.32),(cx+span,cz-.29),
                   (cx+span-.78,cz-depth),(cx-span+.78,cz-depth)]
        mesh.slab(gallery,y-.17,y,'steel_dark','walkway')
        railing(mesh,[(x,y,z) for x,z in gallery+gallery[:1]],height=.66,spacing=1.25)
        for side in (-1,1):
            tip = cx+side*(span-.13)
            mesh.bar((tip,y-.12,cz-.25),(cx,y-1.67,cz),.085,'steel',4)
            mesh.bar((tip,y-.12,cz+.27),(cx,y-1.67,cz),.085,'steel',4)
            mesh.bar((cx+side*span*.48,y-.15,cz),(cx,y-1.67,cz),.062,'steel',4)
            if y > 35:
                mesh.bar((tip,y,cz+.16),(tip,y+1.22,cz+.16),.063,'steel_light',8,.036)

    # Masthead cap and short array on the middle platform.
    mesh.bar((cx,41.86,cz),(cx,43.25,cz),.18,'steel_dark',12)
    mesh.bar((cx,43.20,cz),(cx,43.77,cz),.62,'steel_light',24)
    mesh.bar((cx,43.75,cz),(cx,44.18,cz),.62,'steel_light',24,.46)
    mesh.bar((cx,44.17,cz),(cx,44.36,cz),.46,'steel_light',24,.24)
    mesh.bar((cx+1.19,41.82,cz),(cx+1.19,45.25,cz),.058,'steel',8,.032)
    mesh.bar((cx+1.19,45.24,cz),(cx+1.19,47.35,cz),.032,'steel_light',8,.016)
    mesh.bar((cx+1.50,36.95,cz+.29),(cx+1.50,37.76,cz+.29),.20,'steel_dark',8)
    mesh.box(cx+.26,cx+2.74,37.73,38.04,cz+.09,cz+.46,'steel_dark')
    for x in (cx-1.58,cx+1.59):
        mesh.bar((x,33.51,cz),(x,34.22,cz),.26,'steel_light',12,.21)

    # The larger basket sits on a separate pedestal forward of the pole.
    radar_y, radar_z = 29.52, 10.8
    mesh.bar((cx,22.18,radar_z),(cx,radar_y+.45,radar_z),.49,'steel_dark',12,.33)
    for side in (-1,1):
        mesh.bar((cx+side*1.04,22.18,radar_z-.5),(cx,27.6,radar_z),.095,'steel',4)
    uprights = []
    for i in range(11):
        t = (i-5)/5
        z = radar_z + .53*t*t
        low = (cx+2.43*t,radar_y+.31*t*t,z)
        high = (cx+2.49*t,radar_y+1.81-.25*t*t,z+.13)
        uprights.append((low,high))
        mesh.bar(low,high,.043,'steel_dark',4)
    for (a,b),(c,d) in zip(uprights,uprights[1:]):
        for fraction in (0,.33,.67,1):
            start = tuple(lerp(s,t,fraction) for s,t in zip(a,b))
            end = tuple(lerp(s,t,fraction) for s,t in zip(c,d))
            mesh.bar(start,end,.048 if fraction in (0,1) else .028,'steel_dark',4)
    for x,z in [(9.1,17.1),(13.92,15.3),(13.72,-13.4),(8.85,-13.25)]:
        mesh.bar((x,21.9 if z>0 else 20,z),(x,26.5 if z>0 else 25.9,z+.58),.061,'steel_light')
    # The crane sits aft of the island beside the starboard elevator.
    mesh.bar((12.3,14.0,-17.5),(12.3,17.1,-17.5),1.00,'steel_dark',12,.8)
    mesh.box(11.61,13.22,16.7,18.25,-18.6,-16.31,'steel','walkway')
    mesh.bar((12.47,17.88,-17.0),(12.10,23.3,-24.9),.245,'steel_light',4,.12)
    mesh.bar((12.55,17.1,-17.6),(12.19,20.18,-20.11),.12,'steel_dark')
    mesh.bar((12.10,23.18,-24.9),(12.10,19.75,-24.9),.027,'stack')
    for side in (-1,1):
        mesh.bar((cx+side*3.72,36.96,cz),(cx+side*1.57,22.20,7.3),.019,'steel_dark',4)
    for y,color in ((33.9,'red'),(33.17,'yellow'),(32.44,'blue'),(31.71,'white')):
        t = (y-22.20)/(36.96-22.20)
        x, z = cx-lerp(1.57,3.72,t),lerp(7.3,cz,t)
        points = [(x,y,z),(x-.63,y-.05,z-.27),(x-.70,y-.52,z-.32),(x,y-.43,z)]
        mesh.face(points,color,(-1,0,0))
        mesh.face(points,color,(1,0,0))


def port_antenna_gallery_edge():
    z = PORT_ANTENNA_STATION
    aft, fore = z-4.0, z+4.1
    return [(-flight_deck_width(aft)-.82,aft),(-15.5,aft),(-16.8,z-3.2),
            (-16.8,z+3.1),(-15.8,fore),(-flight_deck_width(fore)-.82,fore)]


def catwalk_ladder(mesh, sign, z):
    bottom, top = 10.74, 12.71
    lower_x = sign*(hull_side(z,bottom)+.24)
    upper_x = sign*max(hull_side(z,top)+.24, flight_deck_width(z)-.17)
    ladder(mesh,upper_x,z,bottom,top,lower_x=lower_x)
    for y in (bottom+.17, top-.17):
        ladder_x = lerp(lower_x,upper_x,(y-bottom)/(top-bottom))
        for rail_z in (z-.26,z+.26):
            plating_x = sign*(hull_side(rail_z,y)-.04)
            mesh.bar((plating_x,y,rail_z),(ladder_x,y,rail_z),.047,'steel_dark',4)


def catwalk_detail(mesh):
    gallery_edge = port_antenna_gallery_edge()
    gallery_aft, gallery_fore = gallery_edge[0][1], gallery_edge[-1][1]
    gallery_rail_gap = .77
    for sign in (-1,1):
        well_aft, well_fore = HANGAR_BOUNDS[sign]
        spans = [(-84,-68),(-63,-41),(-38,-13),(-10,-.2),(21,38),(40,58),(60,76)]
        if sign > 0:
            spans = [(-84,-68),(-63,-41),(-19,-15),(21,38),(40,58),(60,76)]
        for aft,fore in spans:
            stations = [aft,(aft+fore)/2,fore]
            for a,b in zip(stations,stations[1:]):
                inner_a = flight_deck_width(a) - .22
                inner_b = flight_deck_width(b) - .22
                coords = [(sign*inner_a,a),(sign*(inner_a+1.04),a),(sign*(inner_b+1.04),b),(sign*inner_b,b)]
                mesh.slab(coords,12.47,12.76,'steel_dark','walkway')
            path = [(sign*(flight_deck_width(z)+.80),z) for z in stations]
            rail_paths = [path]
            if sign < 0 and aft < gallery_aft < gallery_fore < fore:
                rail_paths = [
                    [p for p in path if p[1] < gallery_aft] + gallery_edge[:3]
                    + [(-16.8,PORT_ANTENNA_STATION-gallery_rail_gap)],
                    [(-16.8,PORT_ANTENNA_STATION+gallery_rail_gap)] + gallery_edge[3:]
                    + [p for p in path if p[1] > gallery_fore],
                ]
            for run in rail_paths:
                railing(mesh, [(x,12.76,z) for x,z in run], height=.87, spacing=2.8)
            for i in range(ceil((fore-aft)/4.4)):
                z = aft+.65+i*4.4
                x = flight_deck_width(z) + .54
                mesh.bar((sign*(x-.94),11.52,z),(sign*x,12.53,z),.08,'steel_dark',4)
        for z in (-69.2,-14.2 if sign < 0 else -16.2,24,52,71):
            catwalk_ladder(mesh,sign,z)
        for z in (-37,-31,-22,-9,0,22,30,38,49,59,71,81):
            if well_aft-2 < z < well_fore+1:
                continue
            x = sign*(hull_side(z,10.99)+.06)
            hatch(mesh,x,z,10.25,sign,True)
        for z in (-74,-51,-10,25,63):
            x = sign*(hull_side(z,8.2)+.10)
            mesh.bar((x-sign*.055,8.2,z),(x+sign*.095,8.2,z),.23,'steel_dark',10)
            mesh.bar((x+sign*.10,8.2,z),(x+sign*.109,8.2,z),.153,'black',10)
    for z,sign in [(-53,-1),(48,-1),(45,1),(-48,1)]:
        x = sign*(hull_side(z,11.7)+.46)
        for i in range(4):
            mesh.bar((x,11.36,z+i*.82),(x,11.36,z+i*.82+.59),.29,'tan',9)
            mesh.bar((x,11.36,z+i*.82+.21),(x,11.36,z+i*.82+.29),.301,'steel_dark',10)


def deck_edge_whips(mesh):
    # Both sets of hinged deck whips are lowered outboard for flight operations.
    stations = { -1: (73, 61, 43, -7, -16, -30), 1: (61, -47, -69, -80) }
    for side, positions in stations.items():
        for z in positions:
            edge = flight_deck_width(z)
            x0, x1 = sorted((side*(edge+.45), side*(edge+.95)))
            x = side*(edge+.70)
            pivot = (x, 13.77, z)
            mesh.box(x0,x1,12.72,12.86,z-.32,z+.32,'steel_dark')
            mesh.bar((x,12.86,z),pivot,.11,'steel_dark',8)
            mesh.bar((x,13.77,z-.22),(x,13.77,z+.22),.15,'steel',10)
            base = (x+side*.44, 13.75, z)
            tip = (x+side*9.50, 13.40, z)
            mesh.bar(pivot,base,.12,'insulator',10,.08)
            mesh.bar(base,tip,.049,'steel_light',8,.012)


def port_quarter_antenna_support(mesh):
    # Baker's plan places the lattice on the widened port gallery, aft of the elevator.
    z = PORT_ANTENNA_STATION
    walkway_y = 12.76
    mesh.slab(port_antenna_gallery_edge(), 12.43, walkway_y, 'steel_dark', 'walkway')
    for support_z in (z-2.7, z+2.7):
        hull_x = -hull_side(support_z, 10.4) + .08
        mesh.bar((hull_x,10.4,support_z),(-16.35,12.48,support_z),.13,'steel_dark',4)
    # Four open bays carry the slim upright frame at the outboard end.
    root, tip = -16.48, -20.68
    bottom, top = 12.42, 13.61
    aft, fore = z-.59, z+.59
    stations = [lerp(root,tip,i/4) for i in range(5)]
    for edge in (aft, fore):
        mesh.bar((root,bottom,edge),(tip,bottom,edge),.094,'steel_dark',4)
        mesh.bar((root,top,edge),(tip,top,edge),.094,'steel',4)
        for x in stations:
            mesh.bar((x,bottom,edge),(x,top,edge),.068,'steel',4)
        for i, (start, end) in enumerate(zip(stations, stations[1:])):
            low, high = (bottom,top) if i % 2 == 0 else (top,bottom)
            mesh.bar((start,low,edge),(end,high,edge),.068,'steel',4)
        mesh.bar((root-.48,walkway_y,edge),(root,top,edge),.10,'steel_dark',4)
    for x in stations:
        mesh.bar((x,bottom,aft),(x,bottom,fore),.068,'steel_dark',4)
        mesh.bar((x,top,aft),(x,top,fore),.068,'steel',4)
    for start, end in zip(stations, stations[1:]):
        mesh.bar((start,bottom,aft),(end,bottom,fore),.059,'steel_dark',4)

    posts = [(tip+.54,aft+.10),(tip,aft+.10),(tip,fore-.10),(tip+.54,fore-.10)]
    for x, edge in posts:
        mesh.bar((x,10.72,edge),(x,14.06,edge),.065,'steel',4)
    for y in (10.72, 11.02, 12.42, 13.61, 14.06):
        for (x1,z1), (x2,z2) in zip(posts, posts[1:] + posts[:1]):
            mesh.bar((x1,y,z1),(x2,y,z2),.052,'steel',4)
    mesh.bar((tip,10.95,aft+.10),(tip,12.42,fore-.10),.052,'steel_dark',4)


def bow_fittings(mesh):
    # The low walkway follows the rounded deck rim across the forecastle.
    rim_stations = sorted({76, 79, 85, *FORWARD_DECK_STATIONS[2:]})
    rim = deck_outline(rim_stations)
    inner, outer = [], []
    for i, (x, z) in enumerate(rim):
        before, after = rim[max(0, i-1)], rim[min(i+1, len(rim)-1)]
        dx, dz = after[0]-before[0], after[1]-before[1]
        nx, _, nz = unit((-dz, 0, dx))
        inner.append((x-.17*nx, z-.17*nz))
        outer.append((x+.77*nx, z+.77*nz))
    for i in range(len(rim)-1):
        mesh.slab([inner[i], outer[i], outer[i+1], inner[i+1]],12.62,12.83,'steel_dark','walkway')
        x, z = outer[i]
        inside_x, inside_z = inner[i]
        mesh.bar((inside_x,12.22,inside_z),(x,12.68,z),.066,'steel_dark',5)
    railing(mesh,[(x,12.83,z) for x,z in outer],height=.71,spacing=2.35)

    for sign in (-1, 1):
        def on_plating(z,y,offset):
            return (sign*(hull_side(z,y)+offset),y,z)

        # Oval hawse plate, dark opening and stowed stockless anchor.
        anchor_z, anchor_y = 82.6, 6.85
        for rz, ry, offset, color in [(.87,.67,.045,'steel_dark'),(.66,.47,.075,'black')]:
            oval = [on_plating(anchor_z+rz*cos(2*pi*i/14),anchor_y+ry*sin(2*pi*i/14),offset) for i in range(14)]
            mesh.face(oval,color,(sign,0,0))
        mesh.bar(on_plating(82.9,6.96,.24),on_plating(82.0,5.48,.28),.145,'hull_dark',7,.18)
        mesh.bar(on_plating(81.36,5.75,.29),on_plating(82.63,5.28,.30),.14,'hull_dark',7)
        for z, angle in [(81.36,-1),(82.63,1)]:
            mesh.face([on_plating(z,5.56,.25),on_plating(z+angle*.48,6.25,.30),
                       on_plating(z-angle*.08,6.03,.65),on_plating(z-angle*.2,5.30,.37)],
                      'steel_dark',(sign,0,0))
        for z in (88.1,89.5):
            oval = [on_plating(z+.42*cos(2*pi*i/10),12.13+.19*sin(2*pi*i/10),.075) for i in range(10)]
            mesh.face(oval,'black',(sign,0,0))


def boat(mesh, x, z, sign):
    shape = [(-.52,-3.1),(.46,-3.1),(.90,-1.95),(.87,1.27),(.40,2.86),(0,3.55),(-.45,2.87),(-.90,1.23),(-.84,-2.03)]
    footprint = [(x+dx,z+dz) for dx,dz in shape]
    tapered = [(x+dx*.75,z+dz*.91) for dx,dz in shape]
    mesh.slab(tapered,10.10,10.49,'hull_dark')
    mesh.slab(footprint,10.47,10.91,'lifeboat','canvas')
    mesh.slab([(x+dx*.89,z+dz*.85) for dx,dz in shape],10.91,11.06,'steel_light','canvas')
    for offset in (-2.5,2.15):
        a = (x-sign*.87,12.94,z+offset)
        b = (x+sign*.86,12.78,z+offset)
        c = (x+sign*1.07,11.75,z+offset)
        mesh.bar(a,b,.115,'steel_light',6)
        mesh.bar(b,c,.08,'steel_dark',6)
        mesh.bar(c,(x,11.04,z+offset),.041,'black',5)
        mesh.box(x-.71,x+.71,10.22,10.49,z+offset-.17,z+offset+.17,'steel_dark')


def fitted_details(mesh):
    for sign in (-1, 1):
        well_aft, well_fore = HANGAR_BOUNDS[sign]
        for z in (-55,-52,-49,-38,-35,-32,-29,-6,-3,0,3,35,38,41,44,47):
            if z+.8 > well_aft and z < well_fore:
                continue
            x = sign * hull_side(z, 9.25)
            mesh.box(min(x,x+sign*.09),max(x,x+sign*.09),9.1,9.42,z,z+.8,'steel_dark')
        for z in (-42,-39,-36,24,27,30,34,37):
            if z+1.18 > well_aft and z < well_fore:
                continue
            x = sign*12.84
            mesh.box(min(x,x+sign*.19),max(x,x+sign*.19),11.18,11.98,z,z+1.18,'steel_dark')
        for z in (-49,-44,28,33,39):
            mesh.bar((sign*13.2,11.59,z),(sign*13.2,11.59,z+1.38),.31,'tan',8)
        for z in (52,57,62):
            x = sign*(hull_side(z,6.25)+.03)
            mesh.bar((x-sign*.12,6.3,z),(x+sign*.15,6.3,z),.18,'hull_dark',12)
        for z in (-48.0,-13.0,11.5,47.0):
            if z+.57 > well_aft and z-.57 < well_fore:
                continue
            # The geometric lifesaving canisters read from waterline camera angles.
            x = sign*(hull_side(z,11.5)+.32)
            mesh.bar((x,11.65,z-.57),(x,11.65,z+.57),.28,'tan',8)
        for x,z in [(12.9,33),(12.55,-61)]:
            d = sign*x
            mesh.slab([(d,z-3.6),(d+sign*2.5,z-2.4),(d+sign*2.72,z+2.1),(d,z+3.7)],11.66,12.25,'steel_dark','walkway')
            mesh.bar((d+sign*1.11,12.25,z),(d+sign*1.11,12.61,z),.55,'steel')
        draw_hull_number(mesh, sign)
    # Ship's boats sit below the main deck edge.
    for x,z,sign in [(13.6,17.4,1),(-13.3,-32.7,-1)]:
        boat(mesh,x,z,sign)
    x, y, z = PROPELLER_PIVOT
    mesh.bar((0,-3.9,-65.5),(x,y,z+1.203),.54,'primer',24)
    mesh.box(-.24,.24,-7.15,-1.0,-81.1,-78.7,'primer')


def propeller_hub(mesh, y, z):
    # The forward boss seats against the shaft. The aft fairing covers the nut.
    axial, radii = zip(*[
        (-.72, 0), (-.70, .19), (-.63, .35), (-.50, .47),
        (-.30, .55), (-.04, .61), (.27, .65), (.60, .65),
        (.90, .62), (1.11, .59), (1.20, .58),
    ])
    segments = 32
    directions = [(cos(2*pi*i/segments), sin(2*pi*i/segments)) for i in range(segments)]
    rings = []
    normals = []
    for i in range(1, len(axial)):
        before, after = i-1, min(i+1, len(axial)-1)
        dz = axial[after] - axial[before]
        dr = radii[after] - radii[before]
        rings.append([(radii[i]*c, y+radii[i]*s, z+axial[i]) for c,s in directions])
        normals.append([unit((dz*c, dz*s, -dr)) for c,s in directions])

    aft = (0, 0, -1)
    nose = (0, y, z+axial[0])
    for i in range(segments):
        j = (i+1) % segments
        mesh.face([nose,rings[0][i],rings[0][j]], 'bronze', aft, [aft,normals[0][i],normals[0][j]])
        for a, b, na, nb in zip(rings, rings[1:], normals, normals[1:]):
            mesh.face([a[i],a[j],b[j],b[i]], 'bronze', na[i], [na[i],na[j],nb[j],nb[i]])
    mesh.face(rings[-1], 'bronze', (0,0,1))


def propeller_blade(mesh, y, z, clocking):
    # Radius, sweep in radians, chord, pitch in degrees, thickness, and axial rake.
    # The planform follows the 1972 profile, with four blades assumed for the model.
    stations = [
        (.42, -.08, .50, 38, .24, .09), (.68, -.09, .81, 35, .23, .07),
        (1.00, -.09, 1.14, 32, .20, .05), (1.33, -.07, 1.36, 29, .17, .03),
        (1.67, -.03, 1.50, 26, .14, .01), (2.00, .03, 1.56, 23, .11, -.02),
        (2.32, .10, 1.53, 21, .09, -.05), (2.61, .18, 1.42, 19, .07, -.08),
        (2.88, .26, 1.23, 17, .05, -.10), (3.08, .33, .98, 16, .04, -.12),
        (3.23, .38, .72, 15, .03, -.13), (3.34, .41, .44, 15, .02, -.14),
        (3.38, .42, .24, 15, .01, -.14),
    ]
    segments = 24
    profile = [(cos(2*pi*i/segments), sin(2*pi*i/segments)) for i in range(segments)]
    rings = []
    for radius, sweep, chord, pitch, thickness, rake in stations:
        c, s = cos(clocking+sweep), sin(clocking+sweep)
        cp, sp = cos(radians(pitch)), sin(radians(pitch))
        ring = []
        for along, across in profile:
            t = (1-along)/2
            chord_offset = chord*(t-.48)
            foil_offset = .16*chord*t*(1-t) + .70*thickness*across*(1-.66*t)
            tangent = cp*chord_offset + sp*foil_offset
            axial = rake - sp*chord_offset + cp*foil_offset
            ring.append((radius*c-s*tangent, y+radius*s+c*tangent, z+axial))
        rings.append(ring)

    sweep = clocking + .426
    tip_normal = (cos(sweep), sin(sweep), 0)
    tip = (3.40*tip_normal[0], y+3.40*tip_normal[1], z-.14)
    normals = []
    for i, ring in enumerate(rings):
        before = rings[max(i-1, 0)]
        # Use the tip for the last span tangent so the narrowing surface stays smooth.
        after = rings[i+1] if i+1 < len(rings) else [tip]*segments
        normals.append([
            unit(cross(sub(after[j], before[j]), sub(ring[(j+1)%segments], ring[j-1])))
            for j in range(segments)
        ])

    mesh.face(rings[0], 'bronze', (-cos(clocking),-sin(clocking),0))
    for a, b, na, nb in zip(rings, rings[1:], normals, normals[1:]):
        for i in range(segments):
            j = (i+1) % segments
            mesh.face([a[i],b[i],b[j],a[j]], 'bronze', None, [na[i],nb[i],nb[j],na[j]])
    for i in range(segments):
        j = (i+1) % segments
        mesh.face([rings[-1][i],tip,rings[-1][j]], 'bronze', None, [normals[-1][i],tip_normal,normals[-1][j]])


def propeller(mesh):
    mesh.object('tripoli_propeller', PROPELLER_PIVOT)
    _, y, z = PROPELLER_PIVOT
    propeller_hub(mesh, y, z)
    for i in range(4):
        propeller_blade(mesh, y, z, pi*i/2 + .25)


def hull_side(z, y):
    blend = hull_level(y)
    rake = 1-blend/5
    station = z
    if z > STEM_RAKE_START:
        station = STEM_RAKE_START + (z-STEM_RAKE_START)/(1-rake*STEM_RAKE)
    elif z < STERN_RAKE_START:
        stern_rake = (transom_z(y)-TRANSOM_STATION) / (STERN_RAKE_START-TRANSOM_STATION)
        station = STERN_RAKE_START + (z-STERN_RAKE_START)/(1-stern_rake)
    station = max(STATIONS[0], min(STATIONS[-1], station))
    return hull_surface(station, blend)[0]


DIGITS = {
    '0': [(0,0,.20,1),(.80,0,1,1),(.20,0,.80,.17),(.20,.83,.80,1)],
    '1': [(.16,.75,.57,1),(.41,0,.64,1),(.12,0,.92,.16)],
}

SPOT_DIGITS = {
    1: [(0.5, 0), (0.5, 1)],
    2: [(0, 1), (1, 1), (1, 0.58), (0, 0.36), (0, 0), (1, 0)],
    3: [(0, 1), (1, 1), (1, 0), (0, 0), (1, 0), (1, 0.52), (0.2, 0.52)],
    4: [(0.14, 1), (0, 0.40), (1, 0.40), (0.75, 0.40), (0.75, 1), (0.75, 0)],
    5: [(1, 1), (0, 1), (0, 0.53), (1, 0.53), (1, 0), (0, 0)],
    6: [(0.86, 1), (0.16, 1), (0, 0.80), (0, 0), (1, 0), (1, 0.54), (0, 0.54)],
    7: [(0, 1), (1, 1), (0.35, 0)],
    8: [(0.22,0.50),(0,0.65),(0,0.82),(0.22,1),(0.78,1),(1,0.82),
        (1,0.65),(0.78,0.50),(0.22,0.50),(0,0.35),(0,0.18),(0.22,0),
        (0.78,0),(1,0.18),(1,0.35),(0.78,0.50)],
}


def draw_hull_number(mesh, sign):
    # Mirror the glyph placement between sides so both hull numbers read left to right.
    for color, offset, distance in [('black', .10, .085), ('white', 0, .11)]:
        for i,glyph in enumerate('10'):
            for u0,v0,u1,v1 in DIGITS[glyph]:
                def mark(u,v):
                    z = 75.9 + sign*(i*2.21 + u*1.86 + offset - 2.02)
                    y = 9.1 + v*2.65 - offset
                    return (sign*(hull_side(z,y)+distance),y,z)
                mesh.face([mark(u0,v0),mark(u1,v0),mark(u1,v1),mark(u0,v1)],color,(sign,0,0))


def draw_stern_name(mesh, surface_z):
    letters = {
        'T': [((0,1),(1,1)), ((.5,1),(.5,0))],
        'R': [((0,0),(0,1),(.77,1),(1,.82),(1,.63),(.77,.5),(0,.5)), ((.52,.5),(1,0))],
        'I': [((.5,0),(.5,1))],
        'P': [((0,0),(0,1),(.77,1),(1,.82),(1,.62),(.77,.48),(0,.48))],
        'O': [((.20,0),(.80,0),(1,.16),(1,.84),(.80,1),(.20,1),(0,.84),(0,.16),(.20,0))],
        'L': [((0,1),(0,0),(1,0))],
    }
    name = 'TRIPOLI'
    width, height, gap = .30, .39, .12
    origin = -(len(name) * (width + gap) - gap) / 2
    for index, letter in enumerate(name):
        left = origin + index * (width + gap)
        for path in letters[letter]:
            points = [(left + u * width, 4.04 + v * height) for u,v in path]
            for (x0,y0),(x1,y1) in zip(points,points[1:]):
                dx, dy = x1-x0, y1-y0
                half = .023 / sqrt(dx*dx + dy*dy)
                a, b = -dy*half, dx*half
                stroke = [(x0+a,y0+b),(x1+a,y1+b),(x1-a,y1-b),(x0-a,y0-b)]
                mesh.face([(x,y,surface_z(y)-.025) for x,y in stroke], 'boot', (0,0,-1))


def write_texture(path):
    size = ATLAS_SIZE
    deck = (76, 80, 80)
    paint = PALETTE['white']
    yellow = (209, 185, 111)
    tramway_yellow = (222, 176, 59)
    data = bytearray(size*size*3)

    def pixel(x,y,rgb):
        if 0 <= x < size and 0 <= y < size:
            index = 3*(size*y+x)
            data[index:index+3] = bytes(rgb)

    def rectangle(x0,y0,x1,y1,rgb):
        for y in range(round(min(y0,y1)),round(max(y0,y1))+1):
            for x in range(round(min(x0,x1)),round(max(x0,x1))+1):
                pixel(x,y,rgb)

    def deck_rect(x0,z0,x1,z1,rgb):
        rectangle(*deck_pixel(x0,z0),*deck_pixel(x1,z1),rgb)

    def deck_line(x0, z0, x1, z1, width, rgb):
        dx, dz = x1 - x0, z1 - z0
        half = width / (2 * sqrt(dx * dx + dz * dz))
        a, b = -dz * half, dx * half
        corners = [deck_pixel(x0+a,z0+b), deck_pixel(x1+a,z1+b),
                   deck_pixel(x1-a,z1-b), deck_pixel(x0-a,z0-b)]
        edges = list(zip(corners, corners[1:] + corners[:1]))
        for y in range(ceil(min(p[1] for p in corners)), ceil(max(p[1] for p in corners))):
            hits = [lerp(x0, x1, (y-y0)/(y1-y0)) for (x0, y0), (x1, y1) in edges
                    if min(y0, y1) <= y < max(y0, y1)]
            if hits:
                for x in range(ceil(min(hits)), floor(max(hits)) + 1):
                    pixel(x, y, rgb)

    def deck_path(points, width, rgb):
        for (x0, z0), (x1, z1) in zip(points, points[1:]):
            deck_line(x0, z0, x1, z1, width, rgb)

    def spot_number(number, x, z):
        glyph = [(x + (u - .5) * 1.16, z + (v - .5) * 1.72) for u, v in SPOT_DIGITS[number]]
        deck_path(glyph, .23, paint)

    def deck_identifier(z):
        deck_line(-3.2, z - 4.35, -3.2, z + 4.35, .65, paint)
        zero = [(-.32, -4.35), (2.76, -4.35), (3.45, -3.59), (3.45, 3.59),
                (2.76, 4.35), (-.32, 4.35), (-1.01, 3.59), (-1.01, -3.59), (-.32, -4.35)]
        deck_path([(x, z + step) for x, step in zero], .71, paint)

    def scatter(x,y):
        return ((x*73856093 ^ y*19349663 ^ (x*y)*1469597) % 19) - 9

    for y in range(64,1980):
        for x in range(35,558):
            tone = scatter(x,y)//2 + scatter(x//19,y//47)//3
            center_wear = max(0, 7 - abs(x - 232)//19)
            pixel(x,y,tuple(c+tone+center_wear for c in deck))
    for center, mirror in [(653, -1),(1198,1)]:
        for level in range(-8,160):
            seam = 1 if level % 32 == 0 else 0
            for depth in range(65,1987):
                x = center + level
                panel = (depth+(level//32 % 2)*54)//110
                vertical_weld = (depth+(level//32 % 2)*54)%110
                weather = scatter(panel,level//32)//3 + scatter(x,depth)//4
                shadow = max(0, 9 - level//6) + 4*seam + (5 if vertical_weld==0 else -1 if vertical_weld==1 else 0)
                spray = max(0, 4-level//6) + (0 if level<133 else (level-133)//6)
                drizzle = max(0,4-abs((depth+mirror*41)%131-47)) * (1 if level < 86 else 2)
                base = (158 + spray + drizzle//2,166 + spray,170 + spray - drizzle//3)
                pixel(x,depth,tuple(v+weather-shadow for v in base))
    for name,(x,y) in SWATCHES.items():
        rectangle(x-15,y-15,x+15,y+15,PALETTE[name])

    for z in range(-84,89,11):
        deck_rect(-18,z,16,z+.08,(63,67,68))
        deck_rect(-18,z+.12,16,z+.18,(88,91,90))
    for z in range(-85,90,3):
        for x in range(-15,16,3):
            if (round((z+x)/3)) % 2 == 0:
                deck_rect(x-.12,z-.13,x+.13,z+.14,(48,54,56))
                deck_rect(x-.04,z-.05,x+.07,z+.06,(101,106,103))

    # The port fore-and-aft marks line up across the gaps between landing spots.
    for z in (-80, -53, -20, 13, 44, 71):
        deck_line(-8.5, z - 2.6, -8.5, z + 2.6, .51, paint)

    # Number 1 is a short white T on the rounded foredeck.
    deck_line(.15, 84.0, 9.1, 84.0, .56, paint)
    deck_line(6.65, 84.0, 6.65, 88.25, .50, paint)
    spot_number(1, 5.55, 85.47)

    # The five port spots have a forward stem and a diagonal inboard arm.
    for number, x, z in DECK_SPOTS:
        deck_line(-12.0, z, .55, z, .48, paint)
        deck_line(x, z, x, z+5.65, .54, paint)
        deck_line(x, z, -1.4, z+5.80, .45, paint)
        spot_number(number, x+1.32, z+3.11)

    # Spot 6 mirrors the port stencil aft of the island. Spot 8 is the
    # T-mark farther aft, inboard of the starboard catwalk and beside spot 7.
    deck_line(1.0,-52,11.85,-52,.48,paint)
    deck_line(7.5,-52,7.5,-46.6,.53,paint)
    deck_line(7.5,-52,1.5,-46.4,.44,paint)
    spot_number(6,6.0,-48.65)
    deck_line(-8.75,-75,10.45,-75,.46,paint)
    deck_line(1.9,-75,1.9,-68.9,.55,paint)
    spot_number(8,.45,-71.6)

    # The later photos show a solid yellow tramway over the white crossings.
    # Short white dashes flank its edges. The bow bar meets the same stripe.
    deck_line(TRAMWAY_X,-90.5,TRAMWAY_X,91.02,TRAMWAY_WIDTH,tramway_yellow)
    for edge in (TRAMWAY_X-.61,TRAMWAY_X+.61):
        for z in range(-90,91,3):
            deck_line(edge,z,edge,min(z+1.45,91.02),.13,paint)
    deck_line(-10.15,86.25,1.0,86.25,.75,tramway_yellow)
    deck_identifier(76.8)
    deck_identifier(-81.4)

    # Paint and tie-downs use the same rectangular plate bounds as the mesh.
    for side in (-1,1):
        for inset in (.22,.51):
            lift = elevator_footprint(side,inset)
            deck_path(lift + lift[:1], .14, yellow)
        for distance in (16.6,19.4,22.0):
            if distance > LIFT_INBOARD[side]+LIFT_WIDTH-.8:
                continue
            x = side*distance
            for offset in (-5.4,-2.7,0,2.7,5.4):
                z = LIFT_STATION[side]+offset
                deck_rect(x-.12,z-.13,x+.13,z+.14,(48,54,56))
                deck_rect(x-.04,z-.05,x+.07,z+.06,(101,106,103))
    raw = b''.join(b'\x00'+data[i:i+size*3] for i in range(0,len(data),size*3))

    def chunk(tag,content):
        return pack('>I',len(content)) + tag + content + pack('>I',crc32(tag+content))

    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',pack('>IIBBBBB',size,size,8,2,0,0,0)) + chunk(b'IDAT',compress(raw,9)) + chunk(b'IEND',b''))


def colliders(mesh):
    # The simplified tapered body volume covers the hull. Use the deck volume for
    # deck-specific checks so it cannot include the island, masts or sponsons.
    mesh.object('tripoli_collision')
    stations = [STATIONS[i] for i in (0,2,3,9,11)] + [83,89,91.15,STATIONS[-1]]
    deck = deck_outline(stations)
    top = [(x,DECK_HEIGHT,z) for x,z in deck]
    bottom = [(x*.64,-8.1,z*.82) for x,z in deck]
    mesh.face(top,'steel',(0,1,0))
    mesh.face(bottom,'steel',(0,-1,0))
    for i in range(len(deck)):
        j = (i+1)%len(deck)
        mesh.face([bottom[i],bottom[j],top[j],top[i]],'steel',(top[i][0]+top[j][0],0,top[i][2]+top[j][2]))
    mesh.object('tripoli_deck_collision')
    mesh.slab(deck, 13.63, DECK_HEIGHT, 'steel')


def main():
    from stern_fittings import build_stern_fittings
    from weapon_fittings import build_weapon_fittings

    OUT.mkdir(parents=True, exist_ok=True)
    mesh = Mesh()
    hull(mesh)
    elevator_hangar(mesh, -1)
    elevator_hangar(mesh, 1)
    island(mesh)
    mast_and_crane(mesh)
    fitted_details(mesh)
    catwalk_detail(mesh)
    bow_fittings(mesh)
    build_stern_fittings(mesh, railing, transom_z)
    draw_stern_name(mesh, transom_z)
    deck_edge_whips(mesh)
    port_quarter_antenna_support(mesh)
    build_weapon_fittings(mesh, railing)
    aircraft_elevator(mesh, -1, 'tripoli_port_elevator')
    aircraft_elevator(mesh, 1, 'tripoli_starboard_elevator')
    propeller(mesh)
    colliders(mesh)
    mesh.write(OUT / f'{MODEL}.obj')
    write_texture(OUT / f'{MODEL}.png')
    (OUT / f'{MODEL}.mtl').write_text(f'newmtl {MODEL}\nKd 1 1 1\nKs 0.12 0.12 0.12\nNs 24\nmap_Kd {MODEL}.png\n',encoding='ascii')
    (OUT / f'{MODEL}_mat.ini').write_text(
        '[Shader]\nPath=Marmoset/Bumped Specular IBL\n\n'
        '[Properties]\n_Color=Color,{*}808080ff\n_SpecColor=Color,{*}42484cff\n'
        '_SpecInt=Float,0.2\n_Shininess=Float,6.5\n_Fresnel=Float,0.25\n\n'
        f'[Textures]\n_MainTex=vessels/models/{MODEL}.png\n',
        encoding='ascii',
    )


if __name__ == '__main__':
    main()
