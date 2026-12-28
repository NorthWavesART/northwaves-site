// Wave City - the static scene: Blender-built city, sun, sky, fog, street lights, traffic signals, camera.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using WaveCity.Sim;

namespace WaveCity
{
    public sealed class CityView
    {
        public readonly Light sun; public readonly Camera cam; public readonly Transform root;
        readonly World w; readonly Material sky; readonly Light[] lampLights = new Light[6]; readonly Light headLight;
        readonly List<SignalView> signalPool = new List<SignalView>();
        float envT, sigT; int envKey = -1;

        sealed class SignalView { public GameObject go; public Renderer r, y, g; public int idx = -1; public char state; }

        public CityView(Transform root, World w, Camera cam)
        {
            this.root = root; this.w = w; this.cam = cam;
            var city = ModelLib.Spawn("city", root);
            foreach (var r in city.GetComponentsInChildren<Renderer>(true)) r.receiveShadows = true;

            var sgo = new GameObject("Sun"); sgo.transform.SetParent(root, false);
            sun = sgo.AddComponent<Light>(); sun.type = LightType.Directional; sun.shadows = LightShadows.Soft; sun.shadowStrength = .85f; sun.shadowBias = .04f; sun.shadowNormalBias = .5f;
            RenderSettings.sun = sun;

            var ss = Shader.Find("Skybox/Procedural");
            if (ss != null) { sky = new Material(ss); sky.SetFloat("_SunSize", .035f); sky.SetFloat("_SunSizeConvergence", 6); RenderSettings.skybox = sky; }
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.fog = true; RenderSettings.fogMode = FogMode.Linear; RenderSettings.fogStartDistance = 45; RenderSettings.fogEndDistance = 230;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;

            for (int i = 0; i < lampLights.Length; i++)
            {
                var go = new GameObject("LampLight"); go.transform.SetParent(root, false);
                var l = go.AddComponent<Light>(); l.type = LightType.Point; l.range = 16; l.color = new Color(1f, .82f, .56f); l.shadows = LightShadows.None; l.enabled = false;
                lampLights[i] = l;
            }
            var hgo = new GameObject("Headlights"); hgo.transform.SetParent(root, false);
            headLight = hgo.AddComponent<Light>(); headLight.type = LightType.Spot; headLight.range = 38; headLight.spotAngle = 70; headLight.color = new Color(1f, .96f, .86f); headLight.shadows = LightShadows.None; headLight.enabled = false;

            int n = Mathf.Min(48, w.signals.Count);
            for (int i = 0; i < n; i++)
            {
                var go = ModelLib.Spawn("prop_signal", root, null, false); go.SetActive(false);
                var sv = new SignalView { go = go };
                var tr = ModelLib.Find(go.transform, "red"); if (tr != null) sv.r = tr.GetComponentInChildren<Renderer>();
                tr = ModelLib.Find(go.transform, "yellow"); if (tr != null) sv.y = tr.GetComponentInChildren<Renderer>();
                tr = ModelLib.Find(go.transform, "green"); if (tr != null) sv.g = tr.GetComponentInChildren<Renderer>();
                signalPool.Add(sv);
            }
        }

        static float Smooth(float a, float b, float v) { float t = Mathf.Clamp01((v - a) / (b - a)); return t * t * (3 - 2 * t); }
        static void Lamp(Renderer r, string name, bool on) { if (r != null) r.sharedMaterial = MaterialLib.Lamp(name, on); }

        readonly List<KeyValuePair<float, int>> near = new List<KeyValuePair<float, int>>();

        public void Sync(Game g, CarView playerCar, float dt)
        {
            // sun, sky, fog and ambient follow the clock (1 real second = 1 game minute)
            float h = g.clock / 60f, t = Mathf.PI * (h - 6) / 14f, s = Mathf.Sin(t);
            float dayF = Smooth(-.12f, .22f, s), dusk = Mathf.Clamp01(1 - Mathf.Abs(s - .05f) / .3f), night = g.NightAmount();
            var dir = new Vector3(Mathf.Cos(t) * .8f, Mathf.Max(.06f, s) , .45f).normalized;
            var moon = new Vector3(-.4f, .8f, -.3f).normalized;
            bool day = dayF > .12f;
            sun.transform.rotation = Quaternion.LookRotation(-(day ? dir : moon));
            var warm = Color.Lerp(new Color(1f, .97f, .9f), new Color(1f, .62f, .36f), dusk * .8f);
            sun.color = day ? warm : new Color(.55f, .65f, 1f);
            sun.intensity = day ? 1.35f * dayF : .16f;
            var top = Color.Lerp(new Color(.02f, .03f, .09f), new Color(.30f, .52f, .86f), dayF);
            var hor = Color.Lerp(Color.Lerp(new Color(.05f, .07f, .15f), new Color(.66f, .79f, .91f), dayF), new Color(1f, .58f, .36f), dusk * .65f);
            RenderSettings.ambientSkyColor = top * Mathf.Lerp(.55f, .85f, dayF) + new Color(.03f, .03f, .05f);
            RenderSettings.ambientEquatorColor = hor * Mathf.Lerp(.35f, .55f, dayF);
            RenderSettings.ambientGroundColor = new Color(.20f, .19f, .17f) * Mathf.Lerp(.25f, .8f, dayF);
            RenderSettings.fogColor = hor * Mathf.Lerp(.5f, 1f, dayF);
            if (sky != null)
            {
                sky.SetFloat("_Exposure", Mathf.Lerp(.12f, 1.25f, dayF)); sky.SetFloat("_AtmosphereThickness", Mathf.Lerp(.7f, 1.05f, dayF) + dusk * .5f);
                sky.SetColor("_SkyTint", Color.Lerp(new Color(.25f, .3f, .5f), new Color(.5f, .5f, .5f), dayF)); sky.SetColor("_GroundColor", hor * .6f);
            }
            MaterialLib.SetNight(night);
            int key = Mathf.RoundToInt(dayF * 20) + Mathf.RoundToInt(dusk * 10) * 100;
            envT -= dt;
            if (key != envKey && envT <= 0) { envKey = key; envT = 2f; DynamicGI.UpdateEnvironment(); }

            // the few street lamps nearest the camera get real point lights at night
            var cp = cam.transform.position;
            bool lampsOn = night > .05f;
            sigT -= dt;
            if (sigT <= 0)
            {
                sigT = .25f;
                if (lampsOn)
                {
                    near.Clear();
                    var fw = cam.transform.forward; var c2 = cp + new Vector3(fw.x, 0, fw.z).normalized * 14;
                    for (int i = 0; i < w.lamps.Count; i++)
                    {
                        var l = w.lamps[i]; float dx = l.x * Geo.S - c2.x, dz = -l.y * Geo.S - c2.z, d = dx * dx + dz * dz;
                        if (d < 70 * 70) near.Add(new KeyValuePair<float, int>(d, i));
                    }
                    near.Sort((a, b) => a.Key.CompareTo(b.Key));
                    for (int i = 0; i < lampLights.Length; i++)
                    {
                        bool on = i < near.Count; lampLights[i].enabled = on;
                        if (on) { var l = w.lamps[near[i].Value]; lampLights[i].transform.position = new Vector3(l.x * Geo.S, l.h - .3f, -l.y * Geo.S); }
                    }
                }
                else foreach (var l in lampLights) l.enabled = false;

                // traffic signal heads: only the nearest ones exist as objects
                near.Clear();
                for (int i = 0; i < w.signals.Count; i++)
                {
                    var sg = w.signals[i]; float dx = sg.x * Geo.S - cp.x, dz = -sg.y * Geo.S - cp.z, d = dx * dx + dz * dz;
                    if (d < 170 * 170) near.Add(new KeyValuePair<float, int>(d, i));
                }
                near.Sort((a, b) => a.Key.CompareTo(b.Key));
                for (int i = 0; i < signalPool.Count; i++)
                {
                    var sv = signalPool[i]; bool on = i < near.Count;
                    if (sv.go.activeSelf != on) sv.go.SetActive(on);
                    if (!on) { sv.idx = -1; continue; }
                    int idx = near[i].Value;
                    if (sv.idx != idx)
                    {
                        sv.idx = idx; sv.state = ' '; var sg = w.signals[idx];
                        sv.go.transform.position = new Vector3(sg.x * Geo.S, sg.h, -sg.y * Geo.S);
                        sv.go.transform.rotation = Geo.Rot(sg.a + Mathf.PI); // lamps face the traffic they control
                    }
                }
            }
            foreach (var l in lampLights) if (l.enabled) l.intensity = night * (MaterialLib.IsUrp ? 25f : 2.2f);
            foreach (var sv in signalPool)
            {
                if (sv.idx < 0) continue;
                var sg = w.signals[sv.idx]; char st = g.LightState(sg.i, sg.j, sg.d % 2 == 0);
                if (st == sv.state) continue; sv.state = st;
                Lamp(sv.r, "red", st == 'r'); Lamp(sv.y, "yellow", st == 'y'); Lamp(sv.g, "green", st == 'g');
            }

            // headlights of the car the player drives
            bool hl = playerCar != null && night > .1f;
            headLight.enabled = hl;
            if (hl) { headLight.intensity = night * (MaterialLib.IsUrp ? 60f : 3.2f); headLight.transform.position = playerCar.HeadlightPos; headLight.transform.rotation = playerCar.go.transform.rotation * Quaternion.Euler(8, 0, 0); }
        }
    }

    /// <summary>Third-person chase camera, ported from the web version (sim px units internally).</summary>
    public sealed class CameraRig
    {
        public float yaw = Mathf.PI / 2, pitch = .32f, dist = 60;
        readonly Camera cam; float gh;
        public CameraRig(Camera cam) { this.cam = cam; }

        public void Snap(Game g) { yaw = g.P.a; dist = 60; gh = g.W.GroundH(g.P.x, g.P.y); }

        public void Sync(Game g, float dt)
        {
            var P = g.P; var W = g.W; bool title = g.mode == "title";
            float sp = P.car != null ? P.car.Speed : 0, tyaw = title ? g.t * .07f + Time.unscaledTime * .05f : P.car != null ? P.car.a : P.a;
            yaw += Game.Wrap(tyaw - yaw) * Mathf.Min(1, dt * (title ? 2 : P.car != null ? 4.5f : 16));
            float cy = Mathf.Cos(yaw), sy = Mathf.Sin(yaw), D = title ? 300 : P.car != null ? 92 + sp * .07f : 66;
            gh = Mathf.Lerp(gh, W.GroundH(P.x, P.y), Mathf.Min(1, dt * 10));
            float d = D;
            if (!title) for (float t = 8; t <= D; t += 5) if (W.TileAtP(P.x - cy * t, P.y - sy * t) == World.BLDG) { d = Mathf.Max(6, t - 9); break; }
            dist = d < dist ? d : dist + (d - dist) * Mathf.Min(1, dt * 4);
            float k = dist / D, hgt = (title ? 190 : P.car != null ? 38 : 33) * (.45f + pitch * 1.7f) * (.5f + .5f * k) + (1 - k) * 34;
            float cx = P.x - cy * dist, cyp = P.y - sy * dist;
            if (P.car == null && !title) { float ox = -sy * 9 * k, oy = cy * 9 * k; if (W.TileAtP(cx + ox * 1.6f, cyp + oy * 1.6f) != World.BLDG) { cx += ox; cyp += oy; } }
            float sh = g.shake * .25f * Geo.S;
            var pos = Geo.Pos(cx, cyp, gh + hgt) + new Vector3(Random.Range(-sh, sh), Random.Range(-sh, sh), Random.Range(-sh, sh));
            var look = Geo.Pos(P.x + cy * (title ? 0 : 80), P.y + sy * (title ? 0 : 80), gh + (title ? 20 : P.car != null ? 11 : 18));
            cam.transform.position = pos;
            cam.transform.rotation = Quaternion.LookRotation(look - pos, Vector3.up);
            float fov = 58 + Mathf.Min(14, sp * .035f);
            cam.fieldOfView = Mathf.Lerp(cam.fieldOfView, fov, Mathf.Min(1, dt * 4));
            g.camX = cx; g.camY = cyp; g.camFx = cy; g.camFy = sy;
        }
    }
}
