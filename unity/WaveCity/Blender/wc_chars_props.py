"""Pedestrian (rigid parts) and small props."""
import math
from wc_common import MB, make_root, export_fbx, stash, tri_count, empty

def part(root, name, build, origin=(0, 0, 0), parent=None, smooth=40):
    mb = MB(); build(mb)
    return mb.to_object(name, parent or root, origin, smooth=smooth, weld=True, recalc=True)

def limb(mb, top, bot, r0, r1, mat, n=8, sx=1.0, sy=1.0):
    mb.frustum(bot, top, r1, r0, n, mat, sx=sx, sy=sy)

def build_ped():
    root = make_root('ped')
    SH_X, SH_Z, EL_Z, HAND_Z = 0.235, 1.43, 1.14, 0.80
    HIP_X, HIP_Z, KNEE_Z = 0.095, 0.92, 0.50
    def hips(mb):
        mb.frustum((0, 0, 0.86), (0, 0, 1.04), 0.168, 0.182, 10, 'pants', sx=1.0, sy=0.66)
    def torso(mb):
        mb.frustum((0, 0, 1.02), (0, 0, 1.26), 0.185, 0.215, 10, 'shirt', sx=1.0, sy=0.60)
        mb.frustum((0, 0, 1.26), (0, 0, 1.46), 0.215, 0.20, 10, 'shirt', sx=1.0, sy=0.62)
        mb.frustum((0, 0, 1.46), (0, 0, 1.50), 0.20, 0.10, 10, 'shirt', sx=1.0, sy=0.62)
        mb.frustum((0, 0, 1.49), (0, 0, 1.56), 0.055, 0.052, 8, 'skin')
    def head(mb):
        mb.sphere((0, 0.005, 1.655), 0.098, 0.112, 0.125, 12, 8, 'skin')
        mb.box(-0.012, 0.105, 1.625, 0.012, 0.130, 1.66, 'skin')                 # nose
        for sx in (-1, 1):
            mb.box(sx * 0.040 - 0.014, 0.098, 1.672, sx * 0.040 + 0.014, 0.110, 1.690, 'eye')
            mb.sphere((sx * 0.099, 0.0, 1.655), 0.014, 0.022, 0.032, 6, 4, 'skin')  # ears
        mb.box(-0.028, 0.100, 1.598, 0.028, 0.108, 1.607, 'eye')                 # mouth
    def hair(mb):
        mb.sphere((0, -0.008, 1.668), 0.106, 0.122, 0.128, 12, 6, 'hair', zmin=0.18)
        mb.sphere((0, -0.035, 1.640), 0.104, 0.100, 0.115, 12, 5, 'hair', zmin=-0.55, zmax=0.6)
    def cap(mb):
        mb.frustum((0, -0.005, 1.735), (0, -0.005, 1.80), 0.118, 0.128, 12, 'cap', sy=1.12)
        mb.frustum((0, -0.005, 1.80), (0, -0.005, 1.815), 0.128, 0.10, 12, 'cap', sy=1.12)
        mb.box(-0.085, 0.09, 1.735, 0.085, 0.20, 1.748, 'cap')
        mb.box(-0.02, 0.118, 1.762, 0.02, 0.135, 1.79, 'rim')
    def vest(mb):
        mb.frustum((0, 0, 1.05), (0, 0, 1.27), 0.20, 0.232, 10, 'vest', sx=1.0, sy=0.66)
        mb.frustum((0, 0, 1.27), (0, 0, 1.45), 0.232, 0.205, 10, 'vest', sx=1.0, sy=0.68)
        mb.box(-0.09, 0.150, 1.31, 0.09, 0.158, 1.37, 'rim')
    part(root, 'hips', hips, (0, 0, 0.94))
    part(root, 'torso', torso, (0, 0, 1.04))
    part(root, 'head', head, (0, 0, 1.52))
    part(root, 'hair', hair, (0, 0, 1.52))
    part(root, 'cap', cap, (0, 0, 1.52))
    part(root, 'vest', vest, (0, 0, 1.04))
    hands = []
    for side, sx in (('l', -1), ('r', 1)):
        x = sx * SH_X
        def arm(mb):
            mb.sphere((x, 0, SH_Z), 0.062, 0.062, 0.062, 8, 5, 'shirt')
            limb(mb, (x, 0, SH_Z), (x, 0, EL_Z + 0.02), 0.056, 0.046, 'shirt')
        def fore(mb):
            limb(mb, (x, 0, EL_Z + 0.03), (x, 0.005, 0.90), 0.044, 0.034, 'skin')
            mb.sphere((x, 0.012, 0.85), 0.030, 0.045, 0.060, 8, 5, 'skin')
        a = part(root, 'arm_' + side, arm, (x, 0, SH_Z))
        fa = part(root, 'forearm_' + side, fore, (x, 0, EL_Z), parent=a)
        hands.append(('hand_' + side, fa))
        hx = sx * HIP_X
        def leg(mb):
            limb(mb, (hx, 0, HIP_Z + 0.02), (hx, 0, KNEE_Z), 0.090, 0.066, 'pants')
        def shin(mb):
            limb(mb, (hx, 0, KNEE_Z + 0.02), (hx, 0, 0.07), 0.064, 0.048, 'pants')
            mb.box(hx - 0.048, -0.075, 0.0, hx + 0.048, 0.10, 0.075, 'shoes')
            mb.frustum((hx, 0.10, 0.034), (hx, 0.165, 0.030), 0.047, 0.036, 8, 'shoes', axis='y', sy=1.0, sx=0.72)
        l = part(root, 'leg_' + side, leg, (hx, 0, HIP_Z))
        part(root, 'shin_' + side, shin, (hx, 0, KNEE_Z), parent=l)
    # the leg/arm child origins are given in root space: convert to parent-relative
    for o in root.children:
        for c in o.children:
            c.location = tuple(c.location[i] - o.location[i] for i in range(3))
    for n, fa in hands:   # grip points (child of the forearm, forearm-local)
        empty(n, (0, 0.012, 0.85 - EL_Z), fa, 0.04)
    return root

# ------------------------------------------------------------------ props
def simple(name, build, smooth=35, children=None):
    root = make_root(name)
    mb = MB(); build(mb)
    mb.to_object('mesh', root, smooth=smooth, weld=True, recalc=True)
    return root

def build_signal():
    root = make_root('prop_signal')
    mb = MB()
    mb.box(-0.17, -0.12, 0.0, 0.17, 0.10, 1.02, 'trim')
    mb.box(-0.21, -0.14, -0.02, 0.21, -0.12, 1.04, 'pole')        # backplate
    mb.frustum((0, -0.02, -0.12), (0, -0.02, 0.0), 0.05, 0.05, 8, 'pole')
    for k in range(3):   # visors
        z = 0.84 - k * 0.32
        mb.box(-0.13, 0.10, z + 0.11, 0.13, 0.24, z + 0.125, 'trim')
    mb.to_object('housing', root, smooth=35, weld=True, recalc=True)
    for k, n in enumerate(('red', 'yellow', 'green')):
        z = 0.84 - k * 0.32
        m = MB()
        m.frustum((0, 0.095, z), (0, 0.125, z), 0.105, 0.095, 14, n, axis='y')
        m.to_object(n, root, origin=(0, 0.10, z), smooth=35, weld=True, recalc=True)
    return root

def b_cash(mb):
    for k in range(3):
        z = 0.02 + k * 0.045
        dx = (k - 1) * 0.02
        mb.box(-0.16 + dx, -0.08, z, 0.16 + dx, 0.08, z + 0.04, 'cash')
        mb.box(-0.035 + dx, -0.082, z - 0.001, 0.035 + dx, 0.082, z + 0.041, 'cash_band')

def b_health(mb):
    mb.box(-0.20, -0.09, 0.0, 0.20, 0.09, 0.28, 'health_box')
    mb.box(-0.06, -0.02, 0.28, 0.06, 0.02, 0.31, 'trim')
    for y0, y1 in ((-0.094, -0.09), (0.09, 0.094)):
        mb.box(-0.03, y0, 0.07, 0.03, y1, 0.21, 'health_cross')
        mb.box(-0.07, y0, 0.11, 0.07, y1, 0.17, 'health_cross')

def b_armor(mb):
    mb.frustum((0, 0, 0.02), (0, 0, 0.22), 0.17, 0.20, 10, 'armor', sy=0.6)
    mb.frustum((0, 0, 0.22), (0, 0, 0.40), 0.20, 0.17, 10, 'armor', sy=0.62)
    for sx in (-1, 1):
        mb.box(sx * 0.11 - 0.04, -0.07, 0.40, sx * 0.11 + 0.04, 0.07, 0.47, 'armor')
    mb.box(-0.10, 0.115, 0.22, 0.10, 0.13, 0.32, 'trim')

def b_token(mb):
    # coin standing on edge (faces +-Y) with a raised wave crest
    mb.frustum((0, -0.025, 0.25), (0, 0.025, 0.25), 0.25, 0.25, 24, 'token', axis='y')
    mb.frustum((0, -0.035, 0.25), (0, 0.035, 0.25), 0.21, 0.21, 24, 'rim', axis='y', caps=True, cap_mat='token')
    n = 24
    pts = [(-0.15 + 0.30 * t / n, 0.235 + 0.055 * math.sin(t / n * math.pi * 3) + 0.03 * t / n) for t in range(n + 1)]
    for y in (0.039, -0.039):
        for a, b in zip(pts[:-1], pts[1:]):
            q = [(a[0], y, a[1] - 0.022), (b[0], y, b[1] - 0.022), (b[0], y, b[1] + 0.022), (a[0], y, a[1] + 0.022)]
            mb.face(q if y < 0 else q[::-1], 'chrome')

def b_marker(mb):
    n = 32
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, z: (math.cos(a), math.sin(a), z)
        u0, u1 = k / n * 8, (k + 1) / n * 8
        mb.face([p(a0, 0), p(a1, 0), p(a1, 1), p(a0, 1)], 'marker', [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
        mb.face([p(a1, 0), p(a0, 0), p(a0, 1), p(a1, 1)], 'marker', [(u1, 0), (u0, 0), (u0, 1), (u1, 1)])

def b_arrow(mb):
    # points down (-Z), tip at z=0, 1 m tall
    mb.frustum((0, 0, 0.0), (0, 0, 0.5), 0.0, 0.32, 4, 'arrow', caps=True)
    mb.frustum((0, 0, 0.5), (0, 0, 1.0), 0.13, 0.13, 4, 'arrow')

def b_pistol(mb):
    mb.box(-0.014, -0.03, 0.0, 0.014, 0.17, 0.034, 'gun_metal')       # slide
    mb.box(-0.013, -0.035, -0.105, 0.013, 0.012, 0.004, 'gun_grip')   # grip
    mb.box(-0.004, 0.02, -0.035, 0.004, 0.06, -0.028, 'gun_metal')    # guard
    mb.box(-0.004, 0.056, -0.035, 0.004, 0.062, 0.0, 'gun_metal')
    mb.box(-0.003, -0.02, 0.034, 0.003, -0.012, 0.042, 'gun_metal')

def b_smg(mb):
    mb.box(-0.02, -0.10, 0.0, 0.02, 0.24, 0.055, 'gun_metal')
    mb.frustum((0, 0.24, 0.03), (0, 0.36, 0.03), 0.012, 0.012, 8, 'gun_metal', axis='y')
    mb.box(-0.015, -0.035, -0.11, 0.015, 0.012, 0.004, 'gun_grip')
    mb.box(-0.012, 0.07, -0.17, 0.012, 0.11, 0.004, 'gun_metal')      # magazine
    mb.box(-0.012, -0.26, 0.012, 0.012, -0.10, 0.04, 'gun_metal')     # stock
    mb.box(-0.014, -0.28, -0.05, 0.014, -0.25, 0.05, 'gun_metal')

def b_shotgun(mb):
    mb.frustum((0, 0.0, 0.03), (0, 0.62, 0.03), 0.016, 0.014, 8, 'gun_metal', axis='y')
    mb.frustum((0, 0.10, 0.0), (0, 0.50, 0.0), 0.014, 0.014, 8, 'gun_metal', axis='y')
    mb.box(-0.022, 0.18, -0.03, 0.022, 0.36, 0.012, 'gun_grip')       # pump
    mb.box(-0.02, -0.06, -0.02, 0.02, 0.12, 0.052, 'gun_metal')       # receiver
    mb.box(-0.014, -0.05, -0.09, 0.014, -0.012, -0.015, 'gun_grip')
    mb.box(-0.016, -0.34, -0.07, 0.016, -0.06, 0.03, 'gun_grip')      # stock

PROPS = [('prop_cash', b_cash), ('prop_health', b_health), ('prop_armor', b_armor), ('prop_token', b_token),
         ('prop_marker', b_marker), ('prop_arrow', b_arrow), ('wpn_pistol', b_pistol), ('wpn_smg', b_smg), ('wpn_shotgun', b_shotgun)]

def build_all(report):
    x = 0.0
    r = build_ped(); export_fbx(r); report.append(('ped', tri_count(r))); stash(r, (0, 0, 0))
    r = build_signal(); export_fbx(r); report.append(('prop_signal', tri_count(r))); stash(r, (1.5, 0, 0))
    x = 3.0
    for name, fn in PROPS:
        r = make_root(name)
        mb = MB(); fn(mb)
        mb.to_object('mesh', r, smooth=35, weld=(name != 'prop_marker'), recalc=(name not in ('prop_marker', 'prop_token')))
        export_fbx(r); report.append((name, tri_count(r))); stash(r, (x, 0, 0)); x += 1.5 if name != 'prop_marker' else 3.0
