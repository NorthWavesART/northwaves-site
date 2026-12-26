// Wave City - visual counterparts of the simulated entities (cars, people, pickups, markers, effects).
using System.Collections.Generic;
using UnityEngine;
using WaveCity.Sim;

namespace WaveCity
{
    public sealed class CarView
    {
        public readonly GameObject go; public readonly string type;
        readonly Transform tr; readonly Part3[] wheels = new Part3[4]; readonly float wheelR;
        readonly Renderer[] rends; readonly List<Renderer> barRends = new List<Renderer>();
        readonly Transform lightFl, lightRl;
        int color = -1; float spin, steer, gy, roll; bool barOn, init;

        public CarView(string type, Transform parent)
        {
            this.type = type;
            go = ModelLib.Spawn("veh_" + type, parent);
            tr = go.transform;
            string[] wn = { "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr" };
            for (int i = 0; i < 4; i++) wheels[i] = new Part3(tr, wn[i]);
            wheelR = wheels[0].Ok ? Mathf.Max(.2f, wheels[0].LocalPos.y) : .33f;
            rends = go.GetComponentsInChildren<Renderer>(true);
            var bar = ModelLib.Find(tr, "lightbar");
            if (bar != null) barRends.AddRange(bar.GetComponentsInChildren<Renderer>(true));
            lightFl = ModelLib.Find(tr, "light_fl"); lightRl = ModelLib.Find(tr, "light_rl");
            if (barRends.Count > 0) SetBar(false, false);
        }

        public Vector3 HeadlightPos { get { return lightFl != null ? tr.TransformPoint(new Vector3(0, tr.InverseTransformPoint(lightFl.position).y, tr.InverseTransformPoint(lightFl.position).z)) : tr.position + tr.forward * 2 + Vector3.up * .7f; } }

        void SetPaint(int rgb)
        {
            color = rgb;
            var paint = MaterialLib.Tinted("paint", rgb);
            foreach (var r in rends)
            {
                var sm = r.sharedMaterials; bool ch = false;
                for (int i = 0; i < sm.Length; i++) if (sm[i] != null && sm[i].name == "paint") { sm[i] = paint; ch = true; }
                if (ch) r.sharedMaterials = sm;
            }
        }

        void SetBar(bool on, bool phase)
        {
            foreach (var r in barRends)
            {
                var sm = r.sharedMaterials; bool ch = false;
                for (int i = 0; i < sm.Length; i++)
                {
                    if (sm[i] == null) continue;
                    string n = sm[i].name; int at = n.IndexOf('@'); if (at > 0) n = n.Substring(0, at);
                    if (n == "light_red") { sm[i] = MaterialLib.Lamp(n, on && phase); ch = true; }
                    else if (n == "light_blue") { sm[i] = MaterialLib.Lamp(n, on && !phase); ch = true; }
                }
                if (ch) r.sharedMaterials = sm;
            }
        }

        public void Sync(Car c, World w, float dt, float time)
        {
            if (color != c.color) SetPaint(c.color);
            float fx = Mathf.Cos(c.a), fy = Mathf.Sin(c.a), vf = c.vx * fx + c.vy * fy, vl = -c.vx * fy + c.vy * fx;
            float tg = w.GroundH(c.x, c.y) * Geo.S;
            gy = init ? Mathf.Lerp(gy, tg, Mathf.Min(1, dt * 14)) : tg;
            roll = init ? Mathf.Lerp(roll, Mathf.Clamp(vl * .06f, -5, 5), Mathf.Min(1, dt * 8)) : 0; init = true;
            tr.position = Geo.Pos(c.x, c.y) + Vector3.up * gy;
            tr.rotation = Geo.Rot(c.a) * Quaternion.Euler(0, 0, -roll);
            spin = (spin + vf * Geo.S * dt / wheelR * Mathf.Rad2Deg) % 360f;
            steer = Mathf.Lerp(steer, c.inp.steer * 28, Mathf.Min(1, dt * 10));
            var sp = Quaternion.AngleAxis(spin, Vector3.right);
            var st = Quaternion.AngleAxis(steer, Vector3.up) * sp;
            wheels[0].Set(st); wheels[1].Set(st); wheels[2].Set(sp); wheels[3].Set(sp);
            if (barRends.Count > 0)
            {
                bool on = c.driver == Driver.Cop && !c.dead, ph = ((int)(time * 5) & 1) == 0;
                if (on || barOn) { SetBar(on, ph); barOn = on; }
            }
        }
    }

    public sealed class PedView
    {
        public readonly GameObject go; readonly Transform tr;
        readonly Part3 hips, torso, head, armL, armR, foreL, foreR, legL, legR, shinL, shinR, cap, vest;
        readonly Transform handR; readonly Renderer[] rends;
        readonly GameObject[] guns = new GameObject[4];
        float speed, fall, gy; Vector3 last; bool init; int look = -1;
        static readonly int[] SKINS = { 0xe8b896, 0xd49a6a, 0xa86f48, 0x7a4a2c, 0xf0c8a8 };
        static readonly int[] PANTS = { 0x2c3e55, 0x3a3a3f, 0x5a4632, 0x1f2a38, 0x6b6f76, 0x2f4a3a };
        static readonly string[] GUN_MODELS = { null, "wpn_pistol", "wpn_smg", "wpn_shotgun" };

        public readonly string model;
        /// <summary>Character models built in Blender; the first is the player and the police.</summary>
        public static readonly string[] MODELS = { "ped", "ped_m2", "ped_m3", "ped_m4", "ped_f1", "ped_f2", "ped_f3" };
        /// <summary>Which model a person gets: stable per id so nobody changes body when re-entering view.</summary>
        public static string ModelFor(int id, bool uniform, bool maleOnly)
        {
            if (uniform) return MODELS[0];
            int k = (id < 0 ? -id : id) * 7 + 3;
            return maleOnly ? MODELS[k % 4] : MODELS[k % MODELS.Length];
        }

        public PedView(Transform parent, string model = "ped")
        {
            this.model = model;
            go = ModelLib.Spawn(model, parent);
            tr = go.transform;
            hips = new Part3(tr, "hips"); torso = new Part3(tr, "torso"); head = new Part3(tr, "head");
            armL = new Part3(tr, "arm_l"); armR = new Part3(tr, "arm_r"); foreL = new Part3(tr, "forearm_l"); foreR = new Part3(tr, "forearm_r");
            legL = new Part3(tr, "leg_l"); legR = new Part3(tr, "leg_r"); shinL = new Part3(tr, "shin_l"); shinR = new Part3(tr, "shin_r");
            cap = new Part3(tr, "cap"); vest = new Part3(tr, "vest");
            handR = ModelLib.Find(tr, "hand_r"); if (handR == null) handR = foreR.t;
            rends = go.GetComponentsInChildren<Renderer>(true);
        }

        void Tint(string mat, int rgb)
        {
            var m = MaterialLib.Tinted(mat, rgb);
            foreach (var r in rends)
            {
                var sm = r.sharedMaterials; bool ch = false;
                for (int i = 0; i < sm.Length; i++) if (sm[i] != null && sm[i].name == mat) { sm[i] = m; ch = true; }
                if (ch) r.sharedMaterials = sm;
            }
        }

        /// <summary>Colours and accessories. Called when the view is (re)assigned to a person.</summary>
        public void Dress(int id, int shirt, int hair, bool isCap, bool isVest, int pants = -1, int skin = -1)
        {
            int key = id * 4 + (isCap ? 1 : 0) + (isVest ? 2 : 0);
            if (key == look) return; look = key;
            Tint("shirt", shirt); Tint("hair", hair);
            Tint("pants", pants >= 0 ? pants : isCap ? 0x1a2238 : PANTS[(id * 7) % PANTS.Length]);
            Tint("skin", skin >= 0 ? skin : SKINS[(id * 13) % SKINS.Length]);
            cap.Show(isCap); vest.Show(isVest);
            init = false; fall = 0;
        }

        void Gun(int n)
        {
            for (int i = 1; i < 4; i++)
            {
                if (i != n) { if (guns[i] != null && guns[i].activeSelf) guns[i].SetActive(false); continue; }
                if (guns[i] == null) guns[i] = ModelLib.Spawn(GUN_MODELS[i], tr, null, false);
                if (!guns[i].activeSelf) guns[i].SetActive(true);
            }
        }

        public void Sync(float x, float y, float a, float walk, bool dead, int gun, bool aiming, float punchT, World w, float dt)
        {
            var pos = Geo.Pos(x, y);
            float tg = w.GroundH(x, y) * Geo.S;
            gy = init ? Mathf.Lerp(gy, tg, Mathf.Min(1, dt * 14)) : tg;
            float sp = init && dt > 0 ? (pos - last).magnitude / dt : 0;
            speed = init ? Mathf.Lerp(speed, sp, Mathf.Min(1, dt * 10)) : 0; last = pos; init = true;
            fall = Mathf.MoveTowards(fall, dead ? 1 : 0, dt * 3.2f);
            float k = Mathf.Clamp01(speed / 14f), run = Mathf.Clamp01((speed - 16f) / 8f);
            float bob = Mathf.Abs(Mathf.Sin(walk)) * .035f * k;
            tr.position = pos + Vector3.up * (gy + bob * (1 - fall) + .12f * fall);
            tr.rotation = Geo.Rot(a) * Quaternion.Euler(-88f * fall + (6 + 8 * run) * k * (1 - fall), 0, 0);
            float amp = (34 + 14 * run) * k * (1 - fall), s = Mathf.Sin(walk), c = Mathf.Cos(walk);
            var lL = Quaternion.AngleAxis(-s * amp, Vector3.right); var lR = Quaternion.AngleAxis(s * amp, Vector3.right);
            legL.Set(lL); legR.Set(lR);
            shinL.Set(lL * Quaternion.AngleAxis(Mathf.Max(0, -c) * amp * 1.3f, Vector3.right));
            shinR.Set(lR * Quaternion.AngleAxis(Mathf.Max(0, c) * amp * 1.3f, Vector3.right));
            var aL = Quaternion.AngleAxis(s * amp * .8f, Vector3.right) * Quaternion.AngleAxis(-4, Vector3.forward);
            armL.Set(aL); foreL.Set(aL * Quaternion.AngleAxis(-12 - 40 * run * k, Vector3.right));
            Quaternion aR;
            bool armed = gun > 0 && !dead;
            if (punchT > 0) aR = Quaternion.AngleAxis(-95, Vector3.right);
            else if (armed && aiming) aR = Quaternion.AngleAxis(-86, Vector3.right);
            else aR = Quaternion.AngleAxis(-s * amp * .8f, Vector3.right) * Quaternion.AngleAxis(4, Vector3.forward);
            armR.Set(aR); foreR.Set(punchT > 0 || (armed && aiming) ? aR : aR * Quaternion.AngleAxis(-12 - 40 * run * k, Vector3.right));
            Gun(armed ? gun : 0);
            if (armed && guns[gun] != null && handR != null)
            {
                var g = guns[gun].transform; g.position = handR.position;
                g.rotation = aiming ? tr.rotation : tr.rotation * aR * Quaternion.Euler(90, 0, 0);
            }
        }
    }

    /// <summary>Pickups, mission markers, particles, tracers.</summary>
    public sealed class WorldFx
    {
        readonly Transform root; readonly World w;
        readonly Dictionary<Pickup, GameObject> pickupViews = new Dictionary<Pickup, GameObject>();
        readonly List<Pickup> gonePk = new List<Pickup>();
        readonly List<GameObject> rings = new List<GameObject>(), arrows = new List<GameObject>(), shopRings = new List<GameObject>();
        readonly ParticleSystem ps, psDecal; ParticleSystem.Particle[] buf = new ParticleSystem.Particle[512], bufD = new ParticleSystem.Particle[64];
        readonly List<LineRenderer> lines = new List<LineRenderer>();
        readonly Dictionary<int, Material> markMats = new Dictionary<int, Material>();

        public WorldFx(Transform root, World w, Game g)
        {
            this.root = root; this.w = w;
            ps = MakePs("Particles", ParticleSystemRenderMode.Billboard, 512);
            psDecal = MakePs("Decals", ParticleSystemRenderMode.HorizontalBillboard, 64);
            for (int i = 0; i < 24; i++)
            {
                var go = new GameObject("Tracer"); go.transform.SetParent(root, false);
                var lr = go.AddComponent<LineRenderer>(); lr.sharedMaterial = MaterialLib.Fx(); lr.positionCount = 2; lr.useWorldSpace = true;
                lr.startWidth = .05f; lr.endWidth = .03f; lr.startColor = new Color(1, .95f, .7f, .9f); lr.endColor = new Color(1, .9f, .6f, .35f);
                lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; lr.enabled = false; lines.Add(lr);
            }
            foreach (var s in g.shops)
            {
                if (s.k == "police") continue;
                var r = ModelLib.Spawn("prop_marker", root, n => MarkMat(s.col), false);
                r.transform.position = Geo.Pos(s.pos.x, s.pos.y, w.GroundH(s.pos.x, s.pos.y)) + Vector3.up * .02f;
                r.transform.localScale = new Vector3(s.k == "spray" ? 4f : 2.4f, .5f, s.k == "spray" ? 4f : 2.4f);
                shopRings.Add(r);
            }
        }

        ParticleSystem MakePs(string name, ParticleSystemRenderMode mode, int max)
        {
            var go = new GameObject(name); go.transform.SetParent(root, false);
            var p = go.AddComponent<ParticleSystem>();
            var main = p.main; main.loop = true; main.playOnAwake = true; main.maxParticles = max; main.simulationSpace = ParticleSystemSimulationSpace.World; main.startSpeed = 0; main.startLifetime = 1000;
            var em = p.emission; em.enabled = false;
            var sh = p.shape; sh.enabled = false;
            var r = go.GetComponent<ParticleSystemRenderer>(); r.renderMode = mode; r.sharedMaterial = MaterialLib.Fx();
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false;
            p.Play();
            return p;
        }

        Material MarkMat(int rgb)
        {
            Material m;
            if (markMats.TryGetValue(rgb, out m)) return m;
            m = new Material(MaterialLib.Fx()); m.color = Geo.Col(rgb, .55f); m.name = "marker";
            markMats[rgb] = m; return m;
        }

        static void SetMat(GameObject go, Material m) { foreach (var r in go.GetComponentsInChildren<Renderer>(true)) { var sm = r.sharedMaterials; for (int i = 0; i < sm.Length; i++) sm[i] = m; r.sharedMaterials = sm; } }

        public void Sync(Game g, float time)
        {
            // pickups
            foreach (var k in g.pickups)
            {
                GameObject v;
                if (!pickupViews.TryGetValue(k, out v)) { v = ModelLib.Spawn("prop_" + k.kind, root, null, false); pickupViews[k] = v; }
                bool vis = k.hideT <= 0 && !k.gone;
                if (v.activeSelf != vis) v.SetActive(vis);
                if (vis)
                {
                    v.transform.position = Geo.Pos(k.x, k.y, w.GroundH(k.x, k.y)) + Vector3.up * (.55f + Mathf.Sin(time * 2.2f + k.x) * .08f);
                    v.transform.rotation = Quaternion.Euler(0, time * 90f + k.y, 0);
                }
            }
            gonePk.Clear();
            foreach (var kv in pickupViews) if (kv.Key.gone || !g.pickups.Contains(kv.Key)) gonePk.Add(kv.Key);
            foreach (var k in gonePk) { Object.Destroy(pickupViews[k]); pickupViews.Remove(k); }

            // mission markers
            var tg = g.mode == "title" ? null : g.MissionTargets(); var step = g.CurrentStep; int n = tg != null ? tg.Count : 0;
            for (int i = 0; i < Mathf.Max(n, rings.Count); i++)
            {
                if (i >= rings.Count) { rings.Add(ModelLib.Spawn("prop_marker", root, null, false)); arrows.Add(ModelLib.Spawn("prop_arrow", root, null, false)); }
                bool on = i < n; rings[i].SetActive(on); arrows[i].SetActive(on);
                if (!on) continue;
                var t = tg[i]; bool live = step != null && !step.hasPos; int col = t.start ? 0xf2c94c : live ? 0xe5484d : 0x3cc4c0;
                var m = MarkMat(col); SetMat(rings[i], m); SetMat(arrows[i], m);
                float r = t.start ? 3f : live ? 1.2f : Mathf.Max(2f, step != null ? step.r * Geo.S * .8f : 3f);
                var p = Geo.Pos(t.x, t.y, w.GroundH(t.x, t.y));
                rings[i].transform.position = p + Vector3.up * .03f;
                rings[i].transform.localScale = new Vector3(r, live ? .3f : 1.6f + Mathf.Sin(time * 3) * .15f, r);
                arrows[i].transform.position = p + Vector3.up * ((live ? 2.6f : 4.2f) + Mathf.Sin(time * 3) * .25f);
                arrows[i].transform.rotation = Quaternion.Euler(0, time * 120f, 0);
            }

            // particles
            int np = 0, nd = 0;
            foreach (var p in g.parts)
            {
                float k = Mathf.Clamp01(p.life / p.max); var col = Geo.Col(p.col);
                if (p.type == 'd')
                {
                    if (nd >= bufD.Length) continue;
                    col.a = .55f * Mathf.Clamp01(p.life / 3f);
                    bufD[nd].position = Geo.Pos(p.x, p.y, w.GroundH(p.x, p.y)) + Vector3.up * .03f; bufD[nd].startColor = col; bufD[nd].startSize = p.size * Geo.S * 2;
                    bufD[nd].remainingLifetime = 100; bufD[nd].startLifetime = 100; nd++; continue;
                }
                if (np >= buf.Length) continue;
                float h = p.type == 's' ? .8f + (1 - k) * 4f : p.type == 'f' ? .7f + (1 - k) * 1.6f : 1f;
                col.a = p.type == 's' ? .5f * k : p.type == 'f' ? k : Mathf.Min(1, k * 2);
                buf[np].position = Geo.Pos(p.x, p.y) + Vector3.up * h; buf[np].startColor = col;
                buf[np].startSize = p.size * Geo.S * (p.type == 's' ? 2.2f + (1 - k) * 2 : p.type == 'f' ? 1.6f : 1.2f);
                buf[np].remainingLifetime = 100; buf[np].startLifetime = 100; np++;
            }
            ps.SetParticles(buf, np); psDecal.SetParticles(bufD, nd);

            // tracers
            for (int i = 0; i < lines.Count; i++)
            {
                bool on = i < g.tracers.Count; lines[i].enabled = on;
                if (!on) continue;
                var t = g.tracers[g.tracers.Count - 1 - i];
                lines[i].SetPosition(0, Geo.Pos(t.x1, t.y1) + Vector3.up * 1.35f); lines[i].SetPosition(1, Geo.Pos(t.x2, t.y2) + Vector3.up * 1.2f);
            }
        }
    }
}
