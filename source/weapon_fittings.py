"""Common early-1970s weapon sponsons and fit-switched director platforms.

Dimensions are a photo-based reconstruction, not installation drawings.
Native Austin/Tarawa weapon meshes are attached by the vessel INI.
"""

from math import cos, pi, sin

FORWARD_STATIONS = ((14.2, 14.30, 30.50), (14.2, 15.55, 23.20))
DIRECTOR_STATIONS = ((11.0, 17.15, 20.30), (7.95, 20.70, -12.15))


def ring(x, z, radius, sides=40):
    return [(x + radius * cos(2*pi*i/sides),
             z + radius * sin(2*pi*i/sides)) for i in range(sides)]


def wall(mesh, outline, bottom, top, center, color, reverse=False):
    cx, cz = center
    for i, (x, z) in enumerate(outline):
        nx, nz = outline[(i+1) % len(outline)]
        normal = (x+nx-2*cx, 0, z+nz-2*cz)
        if reverse:
            normal = tuple(-v for v in normal)
        mesh.face([(x,bottom,z), (nx,bottom,nz), (nx,top,nz), (x,top,z)], color, normal)


def forward_tub(mesh, station, index):
    x, floor, z = station
    radius = 3.15
    outer, inner = ring(x,z,radius), ring(x,z,radius-.16)
    mesh.slab(outer, 13.90, floor, 'hull_light', 'walkway')
    for i, (px,pz) in enumerate(outer):
        j = (i+1) % len(outer)
        qx,qz = outer[j]
        mx,mz = (px+qx)/2, (pz+qz)/2
        # Open the inboard passage between the two stepped gun platforms.
        opening = 12.4 < mx < 13.85 and (mz < z-2.4 if index == 0 else mz > z+2.4)
        if opening:
            continue
        ix,iz = inner[i]
        jx,jz = inner[j]
        top = floor + 1.04
        mesh.face([(px,floor,pz),(qx,floor,qz),(qx,top,qz),(px,top,pz)], 'hull_light', (mx-x,0,mz-z))
        mesh.face([(ix,floor,iz),(jx,floor,jz),(jx,top,jz),(ix,top,iz)], 'steel_dark', (x-mx,0,z-mz))
        mesh.face([(px,top,pz),(qx,top,qz),(jx,top,jz),(ix,top,iz)], 'steel_light', (0,1,0))
    for dz, edge_x in ((-1.92,16.65),(0,17.10),(1.92,16.65)):
        a, b, c = (12.72,11.54,z+dz), (12.72,13.91,z+dz), (edge_x,13.91,z+dz)
        # Solid triangular knees terminate under the platform instead of floating.
        front = [(px,py,pz-.09) for px,py,pz in (a,b,c)]
        back = [(px,py,pz+.09) for px,py,pz in (a,b,c)]
        mesh.face(front, 'hull_dark', (0,0,-1))
        mesh.face(back, 'hull_dark', (0,0,1))
        for n in range(3):
            m = (n+1) % 3
            mesh.face([front[n],front[m],back[m],back[n]], 'steel_dark', None)


def passage(mesh, railing):
    x0,x1,z0,z1,y0,y1 = 12.7,13.5,27.9,25.85,14.30,15.55
    for i in range(7):
        lowz = z0 + (z1-z0)*i/7
        highz = z0 + (z1-z0)*(i+1)/7
        height = y0 + (y1-y0)*(i+1)/7
        mesh.box(x0,x1,height-.14,height,highz,lowz,'steel_dark','walkway')
    for x in (x0,x1):
        mesh.bar((x,y0-.12,z0),(x,y1-.12,z1),.075,'steel_dark',6)
        railing(mesh,[(x,y0,z0),(x,y1,z1)],height=.80,spacing=.7)


def director_platforms(mesh, railing):
    forward,aft = DIRECTOR_STATIONS
    mesh.object('tripoli_mk115_platform_forward', forward)
    mesh.box(9.70,12.30,16.95,17.15,19.10,21.36,'steel_light','walkway')
    # Two struts meet the existing lower gallery; the platform stays with the fit.
    for z in (19.35,21.10):
        mesh.bar((10.25,16.18,z),(12.02,16.95,z),.075,'steel_dark',6)
    railing(mesh,[(12.30,17.15,19.10),(12.30,17.15,21.36)],height=.85,spacing=1.2)
    mesh.object('tripoli_mk115_platform_aft', aft)
    mesh.slab(ring(aft[0],aft[2],.92),20.63,20.70,'steel_light','walkway')
    mesh.object('hull')


def build_weapon_fittings(mesh, railing):
    mesh.object('hull')
    for index,station in enumerate(FORWARD_STATIONS):
        forward_tub(mesh,station,index)
    passage(mesh,railing)
    director_platforms(mesh,railing)
