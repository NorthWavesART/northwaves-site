"""The material table (single source of truth, written to Data/materials.txt)."""
from wc_common import defmat, hexc

DIST = {
    'neon':    dict(name='Neon Heights', cols=['#5b6b7d', '#4d5a6b', '#6f7f8f', '#7b8794'], fl=(3, 7), style='office'),
    'harbor':  dict(name='Old Harbor',   cols=['#7a6a58', '#8a7b6a', '#59606a', '#70757c'], fl=(1, 2), style='brick'),
    'pine':    dict(name='Pinewater',    cols=['#b5694f', '#a8553f', '#c2876a', '#b99273'], fl=(1, 3), style='brick'),
    'tide':    dict(name='Tideline',     cols=['#d9cdb4', '#c9b38f', '#b8c4c2', '#cfa98a'], fl=(1, 3), style='stucco'),
    'foundry': dict(name='Foundry Row',  cols=['#7c6f73', '#8b7d6b', '#66707a', '#9a8674'], fl=(1, 4), style='stucco'),
}
SPECIAL_COL = {'bank': ('#cdbf8a', 'office'), 'hospital': ('#e8e8ea', 'stucco'), 'police': ('#3d5f96', 'stucco'), 'safe': ('#f07a2a', 'brick')}

def lighten(h, k=1.25):
    r, g, b, a = hexc(h)
    return (min(1, r * k), min(1, g * k), min(1, b * k), 1.0)

def define_all():
    # ---- vehicles
    defmat('paint', '#c0392b', 0.35, 0.82, flags=['tint'])
    defmat('glass', (0.07, 0.10, 0.13, 0.55), 0.0, 0.95, flags=['transparent'])
    defmat('tire', '#141416', 0.0, 0.25)
    defmat('rim', '#b9bdc4', 0.9, 0.75)
    defmat('chrome', '#d8dbe0', 1.0, 0.9)
    defmat('trim', '#1b1c1f', 0.0, 0.4)
    defmat('light_head', '#f3f1e4', 0.0, 0.9, emis=(1.0, 0.96, 0.82), flags=['night'])
    defmat('light_tail', '#8e1414', 0.0, 0.85, emis=(1.0, 0.10, 0.08), flags=['night'])
    defmat('interior', '#17181b', 0.0, 0.2)
    defmat('plate', '#e9e6d8', 0.0, 0.4)
    defmat('cargo', '#d9dadd', 0.1, 0.5)
    defmat('taxi_sign', '#f6d24a', 0.0, 0.6, emis=(1.0, 0.82, 0.25), flags=['emissive'])
    defmat('light_red', '#d21f1f', 0.0, 0.9, emis=(1.0, 0.08, 0.08), flags=['emissive'])
    defmat('light_blue', '#1f4fd2', 0.0, 0.9, emis=(0.10, 0.30, 1.0), flags=['emissive'])
    # ---- characters
    defmat('skin', '#d9a47c', 0.0, 0.35, flags=['tint'])
    defmat('shirt', '#4a90d9', 0.0, 0.2, flags=['tint'])
    defmat('pants', '#2f3a4c', 0.0, 0.2, flags=['tint'])
    defmat('shoes', '#1d1b1a', 0.0, 0.35)
    defmat('hair', '#2b1d14', 0.0, 0.3, flags=['tint'])
    defmat('cap', '#10131c', 0.0, 0.3)
    defmat('vest', '#1c1e26', 0.0, 0.25)
    defmat('eye', '#16130f', 0.0, 0.6)
    defmat('eye_white', '#e9e6e0', 0.0, 0.75)
    defmat('iris', '#4a3423', 0.0, 0.8)
    defmat('lips', '#a8605a', 0.0, 0.45)
    defmat('sole', '#d8d4cc', 0.0, 0.3)
    defmat('belt', '#1b1512', 0.0, 0.4)
    defmat('shirt_in', '#e6e4de', 0.0, 0.2)
    # ---- props
    defmat('red', '#5a1010', 0.0, 0.8, emis=(1.0, 0.12, 0.08), flags=['emissive'])
    defmat('yellow', '#5a4a10', 0.0, 0.8, emis=(1.0, 0.78, 0.10), flags=['emissive'])
    defmat('green', '#0f4a22', 0.0, 0.8, emis=(0.15, 1.0, 0.35), flags=['emissive'])
    defmat('cash', '#4fae62', 0.0, 0.3, emis=(0.10, 0.35, 0.14), flags=['emissive'])
    defmat('cash_band', '#f1ead2', 0.0, 0.3)
    defmat('health_box', '#f2f2f2', 0.0, 0.5)
    defmat('health_cross', '#e5383b', 0.0, 0.5, emis=(0.9, 0.12, 0.12), flags=['emissive'])
    defmat('armor', '#3f6fb5', 0.6, 0.7, emis=(0.05, 0.12, 0.3), flags=['emissive'])
    defmat('token', '#3cc4c0', 0.7, 0.85, emis=(0.10, 0.55, 0.52), flags=['emissive'])
    defmat('marker', (0.95, 0.79, 0.30, 0.45), 0.0, 0.0, emis=(0.95, 0.79, 0.30), flags=['transparent', 'tint', 'unlit'])
    defmat('arrow', (0.95, 0.79, 0.30, 1.0), 0.0, 0.3, emis=(0.95, 0.79, 0.30), flags=['tint', 'unlit'])
    defmat('gun_metal', '#2a2c30', 0.8, 0.6)
    defmat('gun_grip', '#4a3323', 0.0, 0.3)
    # ---- city
    defmat('asphalt', '#ffffff', 0.0, 0.18, tex='asphalt')
    defmat('road_line', '#e6e6e0', 0.0, 0.3)
    defmat('road_line_y', '#e0b93a', 0.0, 0.3)
    defmat('pave', '#ffffff', 0.0, 0.15, tex='pave')
    defmat('plaza', '#ffffff', 0.0, 0.25, tex='plaza')
    defmat('lot', '#ffffff', 0.0, 0.15, tex='lot')
    defmat('grass', '#ffffff', 0.0, 0.05, tex='grass')
    defmat('sand', '#ffffff', 0.0, 0.08, tex='sand')
    defmat('water', '#ffffff', 0.0, 0.92, tex='water')
    defmat('kerb', '#9c9c96', 0.0, 0.15, tex='concrete')
    defmat('concrete', '#ffffff', 0.0, 0.12, tex='concrete')
    defmat('roof', '#ffffff', 0.0, 0.1, tex='roof')
    defmat('roof_tile', '#ffffff', 0.0, 0.2, tex='roof_tile')
    defmat('pole', '#2b2e33', 0.6, 0.5)
    defmat('metal_light', '#b4b8bd', 0.7, 0.55)
    defmat('lamp_bulb', '#e9e4d2', 0.0, 0.7, emis=(1.0, 0.90, 0.68), flags=['night'])
    defmat('trunk', '#5a4230', 0.0, 0.1)
    defmat('leaves_a', '#3f7d33', 0.0, 0.1)
    defmat('leaves_b', '#5c9a3c', 0.0, 0.1)
    defmat('leaves_c', '#2c5f3a', 0.0, 0.1)
    defmat('wood', '#ffffff', 0.0, 0.2, tex='wood')
    defmat('sign', '#fff3c4', 0.0, 0.5, emis=(1.0, 0.92, 0.62), flags=['emissive'])
    defmat('sign_board', '#15181d', 0.0, 0.4)
    defmat('shopfront', '#ffffff', 0.0, 0.45, emis=(1, 1, 1), tex='shopfront', etex='shopfront_e', flags=['night'])
    for dk, D in DIST.items():
        for k, c in enumerate(D['cols']):
            defmat('fac_%s_%d' % (dk, k), lighten(c, 1.12), 0.0, 0.35 if D['style'] == 'office' else 0.12, emis=(1, 1, 1),
                   tex='facade_' + D['style'], etex='facade_%s_e' % D['style'], flags=['night'])
    for k, (c, st) in SPECIAL_COL.items():
        defmat('fac_' + k, lighten(c, 1.1), 0.0, 0.3, emis=(1, 1, 1), tex='facade_' + st, etex='facade_%s_e' % st, flags=['night'])
