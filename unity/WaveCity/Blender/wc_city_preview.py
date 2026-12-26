"""City preview renders (aerial + street level with a few cars and pedestrians)."""
import math, os

def run(what, setup, camera, render, append_model, open_blend):
    open_blend('wavecity_city.blend')
    sc = setup((1600, 900), 64)
    if not what or 'city' in what:
        camera(sc, (-120, -700, 330), (290, -300, 0), 30); render(sc, 'preview_city.png')
    if not what or 'street' in what:
        # around the junction of the 6th vertical and 6th horizontal road (Neon Heights)
        cx, cy = 283.2, -283.2
        cars = [('veh_taxi', cx - 22, cy - 2.4, -90), ('veh_sedan', cx - 34, cy - 2.4, -90), ('veh_police', cx - 16, cy + 2.4, 90),
                ('veh_van', cx - 44, cy + 2.4, 90), ('veh_sports', cx + 2.4, cy - 20, 0), ('veh_truck', cx - 2.4, cy + 26, 180)]
        cols = {'veh_taxi': (0.95, 0.76, 0.19), 'veh_sedan': (0.18, 0.53, 0.76), 'veh_police': (0.96, 0.96, 0.97), 'veh_van': (0.09, 0.63, 0.52),
                'veh_sports': (0.90, 0.49, 0.13), 'veh_truck': (0.75, 0.22, 0.17)}
        for n, x, y, r in cars:
            append_model('wavecity_vehicles.blend', n, (x, y, 0), math.radians(r), paint={'paint': cols[n]})
        for k, (x, y, r) in enumerate([(cx - 12, cy - 6.3, 80), (cx - 19, cy - 7.0, -100), (cx - 26, cy + 6.2, 200), (cx - 9, cy + 6.6, 30)]):
            append_model('wavecity_characters_props.blend', 'ped', (x, y, 0.16), math.radians(r), paint={'shirt': [(0.83, 0.33, 0.33), (0.35, 0.70, 0.41), (0.88, 0.75, 0.31), (0.6, 0.42, 0.83)][k]}, hide=('cap', 'vest'))
        camera(sc, (cx - 30, cy - 5.6, 2.3), (cx + 5, cy + 1.5, 3.5), 24); render(sc, 'preview_street.png')
        if 'extra' in what:
            camera(sc, (cx - 9, cy - 9, 7), (cx + 3, cy + 3, 1.0), 24); render(sc, os.path.join(os.environ.get('WC_SCRATCH', '.'), 'junction.png'))
