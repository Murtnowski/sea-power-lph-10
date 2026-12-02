"""Visible aft fittings from Navy photograph NH 107676 and Baker's 1972 plan."""

from math import cos, pi, sin


TUB_X = 11.0
TUB_Z = -87.4
TUB_RADIUS = 3.45
TUB_FLOOR = 10.56
TUB_RIM = 11.78
GALLERY_DECK = 10.62


def _circle(x, z, height, radius, sides=32):
    return [
        (x + radius * cos(2 * pi * i / sides), height, z + radius * sin(2 * pi * i / sides))
        for i in range(sides)
    ]


def _ring_wall(mesh, bottom, top, center_x, center_z, color, direction=1):
    for i, lower_left in enumerate(bottom):
        j = (i + 1) % len(bottom)
        nx = direction * (top[i][0] + top[j][0] - 2 * center_x)
        nz = direction * (top[i][2] + top[j][2] - 2 * center_z)
        mesh.face([lower_left, bottom[j], top[j], top[i]], color, (nx, 0, nz))


def _corner_sponson(mesh, sign):
    x = sign * TUB_X
    floor = _circle(x, TUB_Z, TUB_FLOOR, TUB_RADIUS)
    heel = _circle(sign * 8.45, -86.45, 7.92, .65)
    _ring_wall(mesh, heel, floor, x, TUB_Z, 'hull_dark')
    mesh.face(heel, 'hull_dark', (0, -1, 0))
    mesh.face(floor, 'walkway', (0, 1, 0))

    outer = _circle(x, TUB_Z, TUB_RIM, TUB_RADIUS)
    inner_floor = _circle(x, TUB_Z, TUB_FLOOR, TUB_RADIUS - .18)
    inner = _circle(x, TUB_Z, TUB_RIM, TUB_RADIUS - .18)
    _ring_wall(mesh, floor, outer, x, TUB_Z, 'hull_light')
    _ring_wall(mesh, inner_floor, inner, x, TUB_Z, 'steel_dark', -1)
    for i, point in enumerate(outer):
        j = (i + 1) % len(outer)
        mesh.face([point, outer[j], inner[j], inner[i]], 'steel_light', (0, 1, 0))

    # The active gun/launcher is a native, fit-switched submodel.


def _gallery_support(mesh, x, aft, transom_z):
    left, right = x - .11, x + .11
    top_y = GALLERY_DECK - .15
    low_y = GALLERY_DECK - 1.13
    yz = [(top_y, aft), (top_y, transom_z(top_y) + .10), (low_y, transom_z(low_y) + .08)]
    west = [(left, y, z) for y, z in yz]
    east = [(right, y, z) for y, z in yz]
    mesh.face(west, 'steel_dark', (-1, 0, 0))
    mesh.face(east, 'steel_dark', (1, 0, 0))
    mesh.face([west[0], east[0], east[2], west[2]], 'hull_dark', (0, -1, -1))


def _gallery_hatch(mesh, x, half_width, height, transom_z):
    y0 = GALLERY_DECK + .14
    y1 = y0 + height

    def panel(left, right, bottom, top, offset, color):
        corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
        mesh.face([(px, py, transom_z(py) - offset) for px, py in corners], color, (0, 0, -1))

    panel(x - half_width, x + half_width, y0, y1, .045, 'hull_dark')
    panel(x - half_width + .10, x + half_width - .10, y0 + .11, y1 - .11, .064, 'steel')
    for hinge_y in (y0 + .39, y1 - .40):
        panel(x - half_width + .01, x - half_width + .23, hinge_y - .08, hinge_y + .08, .078, 'steel_dark')
    handle_x = x + half_width - .27
    mesh.bar((handle_x, y0 + .86, transom_z(y0 + .86) - .085),
             (handle_x, y0 + 1.08, transom_z(y0 + 1.08) - .085), .034, 'steel_light', 5)


def _stern_gallery(mesh, railing, transom_z):
    stern = transom_z(GALLERY_DECK)
    fore = stern + .42
    aft = stern - 1.18
    port, starboard = -7.5, 1.65
    footprint = [(port, fore), (port, aft + .22), (port + .27, aft),
                 (starboard - .27, aft), (starboard, aft + .22), (starboard, fore)]
    mesh.slab(footprint, GALLERY_DECK - .21, GALLERY_DECK, 'steel_dark', 'walkway')
    for x in (-6.88, -5.46, -4.04, -2.62, -1.20, .22, 1.15):
        _gallery_support(mesh, x, aft + .13, transom_z)
    railing(mesh, [(x, GALLERY_DECK, z) for x, z in footprint], height=.91, spacing=1.45)

    _gallery_hatch(mesh, -4.36, 1.14, 2.45, transom_z)
    _gallery_hatch(mesh, .10, .53, 1.94, transom_z)
    for x in (-6.75, .97):
        mesh.bar((x, GALLERY_DECK + .09, stern - .49),
                 (x, GALLERY_DECK + .39, stern - .49), .10, 'steel_dark', 8)
        mesh.bar((x - .18, GALLERY_DECK + .40, stern - .49),
                 (x + .18, GALLERY_DECK + .40, stern - .49), .083, 'steel_light', 8)
    # A shallow canted safety net follows the junction of the stern and flight deck.
    upper_stern = transom_z(13.77)
    for x0, x1 in ((-9.45, -1.04), (1.04, 9.45)):
        inner = (13.77, upper_stern + .025)
        outer = (13.96, upper_stern - .61)
        for i in range(9):
            x = x0 + (x1 - x0) * i / 8
            mesh.bar((x, inner[0], inner[1]), (x, outer[0], outer[1]), .031, 'steel_dark', 4)
        for t in (0, .33, .66, 1):
            y = inner[0] + (outer[0] - inner[0]) * t
            z = inner[1] + (outer[1] - inner[1]) * t
            mesh.bar((x0, y, z), (x1, y, z), .018, 'steel_light', 4)


def _stern_staff(mesh):
    base = (0, 14.01, -90.41)
    tip = (0, 18.5, -91.83)
    mesh.bar((0, 13.86, -90.41), base, .19, 'steel_dark', 8)
    mesh.bar(base, tip, .066, 'steel_light', 8, .035)
    mesh.bar((0, 15.45, -90.87), (0, 14.04, -88.92), .044, 'steel_light', 6)
    mesh.bar((.10, 14.02, -90.24), (.10, 18.47, -91.74), .014, 'steel_dark', 4)

    for x, z in ((-10.45, -78.4), (10.65, -85.35)):
        mesh.bar((x, 13.68, z), (x, 14.18, z), .098, 'steel_dark', 6)
        mesh.bar((x, 14.15, z), (x, 17.95, z), .031, 'steel_light', 6, .012)


def _mooring_bitts(mesh, transom_z):
    floor = 5.625
    z = transom_z(floor) + .88
    for sign in (-1, 1):
        for reach in (4.42, 4.94):
            x = sign * reach
            mesh.bar((x, floor, z), (x, floor + .08, z), .22, 'steel_dark', 10)
            mesh.bar((x, floor + .06, z), (x, floor + .62, z), .11, 'steel', 10)
            mesh.bar((x, floor + .60, z), (x, floor + .71, z), .16, 'steel_dark', 10)


def build_stern_fittings(mesh, railing, transom_z):
    """Add the sponsons, stern gallery, rails, and staff to the current hull mesh."""
    for sign in (-1, 1):
        _corner_sponson(mesh, sign)
    _stern_gallery(mesh, railing, transom_z)
    _stern_staff(mesh)
    _mooring_bitts(mesh, transom_z)
