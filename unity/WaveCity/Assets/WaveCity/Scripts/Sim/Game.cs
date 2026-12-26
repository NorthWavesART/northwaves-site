// Wave City - the game simulation: vehicles, traffic, pedestrians, police, weapons, player.
// Pure C# (no UnityEngine), so it can be unit-tested outside the editor.
// Units: sim px (1 px = 0.1 m), seconds, radians (angle 0 = east, grows clockwise on the map).
using System;
using System.Collections.Generic;

namespace WaveCity.Sim
{
    public sealed partial class Game
    {
        public const float TAU = MathF.PI * 2;
        public const int FIST = 0, PISTOL = 1, SMG = 2, SHOTGUN = 3;

        public static readonly Weap[] WEAP =
        {
            new Weap("fist", "Fists", .4f, 28, 25, 0, 0, 1),
            new Weap("pistol", "Pistol", .28f, 420, 34, 8, .03f, 1),
            new Weap("smg", "SMG", .09f, 380, 20, 5, .08f, 1),
            new Weap("shotgun", "Shotgun", .75f, 230, 22, 7, .16f, 6),
        };

        public static readonly Dictionary<string, Spec> SPECS = new Dictionary<string, Spec>
        {
            { "compact", new Spec("compact", "Pebble", 38, 20, 300, 300, 2.9f, .8f) },
            { "sedan", new Spec("sedan", "Harbor", 44, 21, 340, 300, 2.6f, 1) },
            { "sports", new Spec("sports", "Vanta GT", 44, 21, 460, 430, 2.8f, .9f) },
            { "van", new Spec("van", "Packmule", 50, 24, 270, 230, 2.2f, 1.5f) },
            { "truck", new Spec("truck", "Longhaul", 60, 26, 240, 190, 1.9f, 2.2f) },
            { "taxi", new Spec("taxi", "Cab", 44, 21, 340, 310, 2.6f, 1) },
            { "police", new Spec("police", "Patrol", 45, 21, 420, 420, 2.8f, 1.1f) },
            { "swat", new Spec("swat", "Bulwark", 54, 25, 330, 300, 2.2f, 2) },
        };

        public static readonly int[] CAR_COLS = { 0xc0392b, 0x2e86c1, 0x27ae60, 0x8e44ad, 0xd4d7dc, 0x2c3e50, 0xe67e22, 0x16a085, 0x7f8c8d, 0xf1e9da, 0x922b21, 0x1f618d };
        static readonly int[] SHIRTS = { 0xd35454, 0x4a90d9, 0x58b368, 0xe0c050, 0x9b6bd3, 0xe08a3c, 0xdcdcdc, 0x3c4a5c, 0xd977a8, 0x6fc7c0 };
        static readonly int[] HAIRS = { 0x2b1d14, 0x111111, 0x6b4a2b, 0xc9a26b, 0x8a8a8a, 0xa5412a };
        static readonly string[] TRAF = { "compact", "compact", "compact", "sedan", "sedan", "sedan", "sedan", "sports", "van", "van", "truck", "taxi", "taxi", "police" };
        static readonly string[] LOTCARS = { "compact", "sedan", "sedan", "sports", "van", "truck" };

        // ---- world + state
        public readonly World W;
        public readonly Player P = new Player();
        public readonly InputState inp = new InputState();
        public List<Car> cars = new List<Car>();
        public List<Ped> peds = new List<Ped>();
        public List<Pickup> pickups = new List<Pickup>();
        public List<Part> parts = new List<Part>();
        public List<Tracer> tracers = new List<Tracer>();
        public readonly List<SfxEvent> sfxQueue = new List<SfxEvent>();
        public readonly List<Shop> shops = new List<Shop>();
        public readonly List<int> tokens = new List<int>();

        public string mode = "title";          // title | play | dead
        public float t, clock = 540, heat, evadeT, copSpawnT, trafT, pedT, zoneT, deadT, gunHeatT, sprayT, endT, shake;
        public int money = 500, story, kills;
        public bool ended, armed = true, showEnd, shopOpen, lowSpec;
        public Mission mission;
        public Banner banner; public Timed brief, note;
        public string zone = "", zoneKey = "", prompt = "", deadKind = "";
        public bool respawned;                 // set for one frame when the player is moved to hospital / police

        // camera info from the view (used to keep spawns out of sight)
        public float camX, camY, camFx = 1, camFy;

        // save hooks, set by the host
        public Func<string> loadRaw; public Action<string> saveRaw;

        readonly Random rnd;
        int idc = 1;
        bool warm;

        public Game(World world, int seed = 0)
        {
            W = world; rnd = seed == 0 ? new Random() : new Random(seed);
            shops.Add(new Shop { k = "safe", pos = W.L["safe"], label = "H", col = 0xf07a2a, name = "Safehouse" });
            shops.Add(new Shop { k = "hosp", pos = W.L["hospital"], label = "+", col = 0xff6b6b, name = "Hospital" });
            shops.Add(new Shop { k = "gun", pos = W.L["gun1"], label = "A", col = 0xe9e9e9, name = "Gun shop" });
            shops.Add(new Shop { k = "gun", pos = W.L["gun2"], label = "A", col = 0xe9e9e9, name = "Gun shop" });
            shops.Add(new Shop { k = "spray", pos = W.L["spray1"], label = "S", col = 0x57d38c, name = "Spray shop" });
            shops.Add(new Shop { k = "spray", pos = W.L["spray2"], label = "S", col = 0x57d38c, name = "Spray shop" });
            shops.Add(new Shop { k = "police", pos = W.L["police"], label = "P", col = 0x5b8cff, name = "Police HQ" });
            BuildMissions();
            NewWorld(false);
        }

        // ---- helpers
        public static float Clamp(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
        public static float Hyp(float x, float y) { return MathF.Sqrt(x * x + y * y); }
        public static float Wrap(float a) { a = (a + MathF.PI) % TAU; if (a < 0) a += TAU; return a - MathF.PI; }
        float Rand() { return (float)rnd.NextDouble(); }
        float Rand(float a) { return (float)rnd.NextDouble() * a; }
        float Rand(float a, float b) { return a + (float)rnd.NextDouble() * (b - a); }
        int RandI(int n) { return rnd.Next(n); }
        int RIr(int a, int b) { return a + rnd.Next(b - a + 1); }
        T Pick<T>(T[] a) { return a[rnd.Next(a.Length)]; }

        public int Stars { get { return Math.Min(5, (int)MathF.Floor(heat)); } }
        public void AddHeat(float v, float min = 0)
        {
            int before = Stars; heat = MathF.Min(5.99f, MathF.Max(heat + v, min));
            if (Stars > before) evadeT = 0;
        }
        public void Sfx(string type, float vol = 1) { if (sfxQueue.Count < 32) sfxQueue.Add(new SfxEvent { type = type, vol = vol }); }
        public void SetBanner(string text, string sub, int col) { banner = new Banner { text = text, sub = sub ?? "", col = col }; }
        public void Note(string text) { note = new Timed { text = text, t = 3.2f }; }

        public bool OnScreen(float x, float y, float m = 0)
        {
            float dx = x - camX, dy = y - camY, d = Hyp(dx, dy);
            if (d < 220 + m) return true;
            return dx * camFx + dy * camFy > .2f * d && d < 1300 + m;
        }

        // ---- save / load
        public void Save()
        {
            if (saveRaw == null) return;
            var sb = new System.Text.StringBuilder();
            sb.Append("v=1;money=").Append(money).Append(";story=").Append(story).Append(";maxHp=").Append((int)P.maxHp)
              .Append(";clock=").Append((int)clock).Append(";kills=").Append(kills).Append(";ended=").Append(ended ? 1 : 0);
            sb.Append(";own=");
            for (int i = 0; i < 4; i++) sb.Append(P.own[i] ? '1' : '0');
            sb.Append(";ammo=").Append(P.ammo[1]).Append(',').Append(P.ammo[2]).Append(',').Append(P.ammo[3]);
            sb.Append(";tokens=").Append(string.Join(",", tokens));
            saveRaw(sb.ToString());
        }

        public bool HasSave() { return ParseSave() != null; }

        Dictionary<string, string> ParseSave()
        {
            string raw = loadRaw != null ? loadRaw() : null;
            if (string.IsNullOrEmpty(raw)) return null;
            var d = new Dictionary<string, string>();
            foreach (var kv in raw.Split(';')) { int e = kv.IndexOf('='); if (e > 0) d[kv.Substring(0, e)] = kv.Substring(e + 1); }
            string v; return d.TryGetValue("v", out v) && v == "1" ? d : null;
        }

        static int PI(Dictionary<string, string> d, string k, int def)
        {
            string s; int v; return d.TryGetValue(k, out s) && int.TryParse(s, out v) ? v : def;
        }

        public void ResetPickups()
        {
            pickups = new List<Pickup>();
            foreach (var f in W.fixedPickups)
            {
                if (f.kind == "token" && tokens.Contains(f.idx)) continue;
                pickups.Add(new Pickup { kind = f.kind, x = f.x, y = f.y, idx = f.idx, isFixed = true });
            }
        }

        public void NewWorld(bool fromSave)
        {
            cars = new List<Car>(); peds = new List<Ped>(); parts = new List<Part>(); tracers = new List<Tracer>();
            foreach (var b in W.blocks) { b.active = false; foreach (var sp in b.spots) sp.car = null; }
            armed = true; endT = 0; t = 0; clock = 540; money = 500; heat = 0; evadeT = 0; story = 0; mission = null; tokens.Clear();
            banner = null; brief = null; zoneKey = ""; prompt = ""; kills = 0; ended = false; note = null; showEnd = false; shopOpen = false;
            var safe = fromSave ? W.L["safe"] : W.L["tide"];   // a new story begins outside Club Tide
            P.x = safe.x; P.y = safe.y; P.a = MathF.PI / 2; P.hp = 100; P.maxHp = 100; P.armor = 0; P.car = null; P.cur = FIST; P.cool = 0; P.bustT = 0; P.dead = false;
            for (int i = 0; i < 4; i++) { P.own[i] = i == 0; P.ammo[i] = 0; }
            var s = fromSave ? ParseSave() : null;
            if (s != null)
            {
                money = PI(s, "money", 500); story = Math.Max(0, Math.Min(99, PI(s, "story", 0))); clock = PI(s, "clock", 540); kills = PI(s, "kills", 0); ended = PI(s, "ended", 0) == 1;
                P.maxHp = PI(s, "maxHp", 100); P.hp = P.maxHp;
                string o; if (s.TryGetValue("own", out o)) for (int i = 1; i < 4 && i < o.Length; i++) P.own[i] = o[i] == '1';
                string am; if (s.TryGetValue("ammo", out am)) { var q = am.Split(','); for (int i = 0; i < 3 && i < q.Length; i++) { int v; if (int.TryParse(q[i], out v)) P.ammo[i + 1] = v; } }
                string tk; if (s.TryGetValue("tokens", out tk)) foreach (var q in tk.Split(',')) { int v; if (int.TryParse(q, out v) && !tokens.Contains(v)) tokens.Add(v); }
            }
            ResetPickups();
            respawned = true;
        }

        public void Begin(bool fromSave)
        {
            NewWorld(fromSave); mode = "play";
            if (!fromSave) brief = new Timed { text = "Welcome to Wave City. Walk into the yellow marker to take your first job.", t = 9 };
        }

        // ---- entities
        public Car MakeCar(string type, float x, float y, float a, Driver driver)
        {
            var c = new Car { id = idc++, x = x, y = y, a = a, type = type, spec = SPECS[type], driver = driver };
            c.color = type == "taxi" ? 0xf2c230 : type == "police" ? 0xf4f4f6 : type == "swat" ? 0x23262e : Pick(CAR_COLS);
            cars.Add(c); return c;
        }

        public Ped MakePed(PedKind kind, float x, float y, bool swat = false)
        {
            var p = new Ped { id = idc++, kind = kind, swat = swat, x = x, y = y, a = Rand(TAU), speed = Rand(42, 70), dir = RandI(4), cool = Rand(.3f, 1), walk = Rand(10) };
            p.hp = kind == PedKind.Cop ? (swat ? 160 : 100) : kind == PedKind.Gang ? 90 : 60;
            p.shirt = kind == PedKind.Cop ? (swat ? 0x1c1e26 : 0x274690) : kind == PedKind.Gang ? 0xc2389b : Pick(SHIRTS);
            p.hair = kind == PedKind.Cop ? 0x10131c : Pick(HAIRS);
            peds.Add(p); return p;
        }

        public void AddPart(float x, float y, float vx, float vy, float life, float size, int col, char type = 'p')
        {
            if (parts.Count < 500) parts.Add(new Part { x = x, y = y, vx = vx, vy = vy, life = life, max = life, size = size, col = col, type = type });
        }

        // ---- collision helpers
        public bool PushOut(float px, float py, float r, out float odx, out float ody)
        {
            const int T = World.T;
            float x = px, y = py; bool hit = false;
            int x0 = (int)MathF.Floor((x - r) / T), x1 = (int)MathF.Floor((x + r) / T), y0 = (int)MathF.Floor((y - r) / T), y1 = (int)MathF.Floor((y + r) / T);
            for (int ty = y0; ty <= y1; ty++) for (int tx = x0; tx <= x1; tx++)
            {
                if (!World.Solid(W.TileAt(tx, ty))) continue;
                float cx = Clamp(x, tx * T, tx * T + T), cy = Clamp(y, ty * T, ty * T + T), dx = x - cx, dy = y - cy, d2 = dx * dx + dy * dy;
                if (d2 >= r * r) continue;
                hit = true;
                if (d2 > 1e-8f) { float d = MathF.Sqrt(d2), p = r - d; x += dx / d * p; y += dy / d * p; }
                else
                {
                    float l = x - tx * T, rr = tx * T + T - x, u = y - ty * T, dn = ty * T + T - y, m = MathF.Min(MathF.Min(l, rr), MathF.Min(u, dn));
                    if (m == l) x = tx * T - r; else if (m == rr) x = tx * T + T + r; else if (m == u) y = ty * T - r; else y = ty * T + T + r;
                }
            }
            odx = x - px; ody = y - py; return hit;
        }
        bool Blocked(float x, float y, float r) { float a, b; return PushOut(x, y, r, out a, out b); }

        public bool LOS(float x1, float y1, float x2, float y2)
        {
            float d = Hyp(x2 - x1, y2 - y1); int n = (int)MathF.Ceiling(d / 16);
            for (int i = 1; i < n; i++) { float k = (float)i / n; if (W.TileAtP(x1 + (x2 - x1) * k, y1 + (y2 - y1) * k) == World.BLDG) return false; }
            return true;
        }

        // ---- vehicles
        static readonly float[] OFF3 = new float[3];
        void CarPhysics(Car c, float dt)
        {
            var s = c.spec; var i = c.inp;
            float fx = MathF.Cos(c.a), fy = MathF.Sin(c.a), vf = c.vx * fx + c.vy * fy;
            c.a += i.steer * s.turn * Clamp(vf / 110, -1, 1) * (1 - .3f * MathF.Min(1, MathF.Abs(vf) / s.max)) * dt;
            fx = MathF.Cos(c.a); fy = MathF.Sin(c.a);
            float rx = -fy, ry = fx;
            vf = c.vx * fx + c.vy * fy; float vl = c.vx * rx + c.vy * ry;
            float top = s.max * (c.hp < 30 ? .6f : 1);
            if (i.thr > 0) { if (vf < top) vf += s.acc * i.thr * dt; }
            else if (i.thr < 0) { if (vf > -s.max * .35f) vf += s.acc * .7f * i.thr * dt; }
            float br = (i.brake > 0 ? 520 * i.brake : 0) + (i.hb ? 300 : 0) + (i.thr == 0 ? 70 : 0);
            if (br > 0) { float b = br * dt; vf = MathF.Abs(vf) <= b ? 0 : vf - MathF.Sign(vf) * b; }
            vf -= vf * .25f * dt;
            vl *= MathF.Exp(-(i.hb ? 1.6f : 7) * dt);
            c.vx = fx * vf + rx * vl; c.vy = fy * vf + ry * vl;
            c.x += c.vx * dt; c.y += c.vy * dt;
            float r = s.W / 2, off = s.L / 2 - r, nx = 0, ny = 0, tq = 0; bool hit = false;
            for (int k = 0; k < 3; k++)
            {
                float o = k == 0 ? off : k == 1 ? 0 : -off, dx, dy;
                if (PushOut(c.x + fx * o, c.y + fy * o, r, out dx, out dy)) { c.x += dx; c.y += dy; nx += dx; ny += dy; tq += o * (fx * dy - fy * dx); hit = true; }
            }
            if (hit)
            {
                float l = Hyp(nx, ny);
                if (l > 1e-6f) { nx /= l; ny /= l; float vn = c.vx * nx + c.vy * ny; if (vn < 0) { c.vx -= 1.25f * vn * nx; c.vy -= 1.25f * vn * ny; Impact(c, -vn, false); } }
                c.a += Clamp(tq * .0015f, -.06f, .06f);
            }
        }

        void Impact(Car c, float spd, bool byPlayer)
        {
            if (spd < 130) return;
            DamageCar(c, (spd - 130) * .07f, byPlayer);
            if (OnScreen(c.x, c.y)) { Sfx("crash", Clamp(spd / 400, .2f, 1)); for (int k = 0; k < 5; k++) AddPart(c.x, c.y, Rand(-90, 90), Rand(-90, 90), .3f, 2, 0xffd27a); }
        }

        public void DamageCar(Car c, float d, bool byPlayer)
        {
            if (c.dead) return;
            c.hp -= d; if (byPlayer) c.byPlayer = true;
            if (c.hp <= 0 && c.burnT <= 0) c.burnT = 3;
            if (byPlayer && c.driver == Driver.AI && c.ai != null) c.ai.panic = 6;
            if (byPlayer && c.driver == Driver.Cop) AddHeat(.25f, 2);
            if (c.hp < 35 && (c.driver == Driver.AI || c.driver == Driver.Cop)) EjectDriver(c, true);
        }

        V2 SidePos(Car c, int k) // 0 left, 1 right, 2 back, 3 front
        {
            float fx = MathF.Cos(c.a), fy = MathF.Sin(c.a), w = c.spec.W / 2 + 11, l = c.spec.L / 2 + 11;
            return k == 0 ? new V2(c.x + fy * w, c.y - fx * w) : k == 1 ? new V2(c.x - fy * w, c.y + fx * w) : k == 2 ? new V2(c.x - fx * l, c.y - fy * l) : new V2(c.x + fx * l, c.y + fy * l);
        }

        bool FreeSide(Car c, out V2 pos)
        {
            for (int k = 0; k < 4; k++) { var p = SidePos(c, k); if (!World.Solid(W.TileAtP(p.x, p.y)) && !Blocked(p.x, p.y, 7)) { pos = p; return true; } }
            pos = new V2(c.x, c.y); return false;
        }

        void EjectDriver(Car c, bool flee)
        {
            V2 pos; FreeSide(c, out pos);
            if (c.driver == Driver.Cop) { var p = MakePed(PedKind.Cop, pos.x, pos.y, c.type == "swat"); p.speed = 165; }
            else if (c.driver == Driver.AI) { var p = MakePed(PedKind.Civ, pos.x, pos.y); if (flee) { p.fleeT = 8; p.fa = Rand(TAU); } }
            c.driver = Driver.None; c.ai = null;
        }

        static readonly int[] FIRE_COLS = { 0xffb347, 0xff7a2a, 0xffe08a, 0x555555 };
        static readonly int[] BURN_COLS = { 0xff7a2a, 0xffb347, 0x444444 };
        void Explode(float x, float y, bool byPlayer)
        {
            Sfx("boom", OnScreen(x, y, 300) ? 1 : .3f);
            for (int k = 0; k < 26; k++) { float a = Rand(TAU), s = Rand(40, 260); AddPart(x, y, MathF.Cos(a) * s, MathF.Sin(a) * s, Rand(.4f, .9f), Rand(5, 12), Pick(FIRE_COLS), 'f'); }
            for (int k = 0; k < 10; k++) AddPart(x + Rand(-20, 20), y + Rand(-20, 20), Rand(-20, 20), Rand(-50, -10), Rand(1, 2.2f), Rand(10, 18), 0x333333, 's');
            AddPart(x, y, 0, 0, 30, 34, 0x0f0f0f, 'd');
            const float R = 115;
            foreach (var p in peds.ToArray()) { if (p.dead) continue; float d = Hyp(p.x - x, p.y - y); if (d < R) HurtPed(p, 140 * (1 - d / R), byPlayer, true, x, y); }
            if (P.car == null && mode == "play") { float d = Hyp(P.x - x, P.y - y); if (d < R) HurtPlayer(90 * (1 - d / R)); }
            foreach (var c in cars) { if (c.dead) continue; float d = Hyp(c.x - x, c.y - y); if (d < R && d > 1) { DamageCar(c, 70 * (1 - d / R), byPlayer); c.vx += (c.x - x) / d * 120; c.vy += (c.y - y) / d * 120; } }
            shake = MathF.Max(shake, OnScreen(x, y) ? 10 : 0);
        }

        void CarCar(Car a, Car b)
        {
            float D = Hyp(a.x - b.x, a.y - b.y);
            if (D > (a.spec.L + b.spec.L) / 2 + 4) return;
            float ra = a.spec.W / 2, rb = b.spec.W / 2, oa = a.spec.L / 2 - ra, ob = b.spec.L / 2 - rb;
            float afx = MathF.Cos(a.a), afy = MathF.Sin(a.a), bfx = MathF.Cos(b.a), bfy = MathF.Sin(b.a);
            float wa = 1 / (a.spec.mass * (a.dead ? 2 : 1)), wb = 1 / (b.spec.mass * (b.dead ? 2 : 1));
            for (int iu = 0; iu < 3; iu++) for (int iv = 0; iv < 3; iv++)
            {
                float u = iu == 0 ? oa : iu == 1 ? 0 : -oa, v = iv == 0 ? ob : iv == 1 ? 0 : -ob;
                float dx = (a.x + afx * u) - (b.x + bfx * v), dy = (a.y + afy * u) - (b.y + bfy * v), d = Hyp(dx, dy), min = ra + rb;
                if (d >= min || d < .001f) continue;
                float nx = dx / d, ny = dy / d, ov = min - d, sa = wa / (wa + wb), sb = wb / (wa + wb);
                a.x += nx * ov * sa; a.y += ny * ov * sa; b.x -= nx * ov * sb; b.y -= ny * ov * sb;
                float vn = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny;
                if (vn < 0)
                {
                    float j = -1.3f * vn / (wa + wb);
                    a.vx += nx * j * wa; a.vy += ny * j * wa; b.vx -= nx * j * wb; b.vy -= ny * j * wb;
                    bool pl = a.driver == Driver.Player || b.driver == Driver.Player;
                    Impact(a, -vn * .8f, pl && b.driver == Driver.Player); Impact(b, -vn * .8f, pl && a.driver == Driver.Player);
                    if (pl && vn < -150) { var o = a.driver == Driver.Player ? b : a; if (o.driver == Driver.Cop) AddHeat(.5f, 1); else if (o.driver == Driver.AI) AddHeat(.12f); }
                }
            }
        }

        // ---- driving AI
        /// <summary>'g', 'y' or 'r' for the east-west or north-south approach of a node.</summary>
        public char LightState(int i, int j, bool axisEW)
        {
            float ph = (t + ((i + j) % 2) * 10) % 20;
            if (axisEW) return ph >= 10 && ph < 18 ? 'g' : ph >= 18 ? 'y' : 'r';
            return ph < 8 ? 'g' : ph < 10 ? 'y' : 'r';
        }

        readonly List<int> opts = new List<int>();
        void Arrive(Car c, bool chase)
        {
            var ai = c.ai; opts.Clear();
            for (int d = 0; d < 4; d++) { if (!W.HasNb(ai.ni, ai.nj, d)) continue; if (ai.d >= 0 && d == (ai.d + 2) % 4) continue; opts.Add(d); }
            if (opts.Count == 0) opts.Add((ai.d + 2) % 4);
            int nd = opts[0];
            if (chase)
            {
                float bd = 1e18f;
                foreach (int d in opts) { float dd = Hyp(W.Icx(ai.ni + World.DX[d]) - P.x, W.Icy(ai.nj + World.DY[d]) - P.y) + Rand(30); if (dd < bd) { bd = dd; nd = d; } }
            }
            else
            {
                float sum = 0; foreach (int d in opts) sum += d == ai.d ? 3 : 1;
                float r = Rand(sum);
                foreach (int d in opts) { r -= d == ai.d ? 3 : 1; if (r <= 0) { nd = d; break; } }
            }
            var e = W.ExitPt(ai.ni, ai.nj, nd);
            ai.wp.Add(new Wp { x = e.x, y = e.y, k = 'x', d = nd });
            ai.turn = nd != ai.d;
            ai.ni += World.DX[nd]; ai.nj += World.DY[nd]; ai.d = nd;
            var n = W.EntryPt(ai.ni, ai.nj, nd);
            ai.wp.Add(new Wp { x = n.x, y = n.y, k = 'e', d = nd });
        }

        bool BlockedAhead(Car c)
        {
            float fx = MathF.Cos(c.a), fy = MathF.Sin(c.a), look = 30 + c.Speed * .5f + c.spec.L / 2;
            foreach (var o in cars)
            {
                if (o == c || o.gone) continue;
                float rx = o.x - c.x, ry = o.y - c.y; if (MathF.Abs(rx) > 300 || MathF.Abs(ry) > 300) continue;
                float f = rx * fx + ry * fy;
                if (f > 0 && f < look + o.spec.L / 2 && MathF.Abs(-rx * fy + ry * fx) < (c.spec.W + o.spec.W) / 2 + 1) return true;
            }
            float half = c.spec.W / 2 + 9;
            foreach (var p in peds)
            {
                if (p.dead) continue;
                float rx = p.x - c.x, ry = p.y - c.y, f = rx * fx + ry * fy;
                if (f > 0 && f < look && MathF.Abs(-rx * fy + ry * fx) < half) return true;
            }
            if (P.car == null && mode == "play")
            {
                float rx = P.x - c.x, ry = P.y - c.y, f = rx * fx + ry * fy;
                if (f > 0 && f < look && MathF.Abs(-rx * fy + ry * fx) < half) return true;
            }
            return false;
        }

        void GraphDrive(Car c, float dt, bool chase)
        {
            var ai = c.ai; var inp = c.inp;
            if (ai.wp.Count == 0)
            {
                if (!ai.hasNode) { W.NearestNode(c.x, c.y, out ai.ni, out ai.nj); ai.hasNode = true; ai.d = -1; ai.wp.Add(new Wp { x = W.Icx(ai.ni), y = W.Icy(ai.nj), k = 'c', d = -1 }); }
                else Arrive(c, chase);
            }
            var wp = ai.wp[0]; float dx = wp.x - c.x, dy = wp.y - c.y, dist = Hyp(dx, dy);
            bool passed = wp.d >= 0 && dx * World.DX[wp.d] + dy * World.DY[wp.d] < 0;
            if (dist < (wp.k == 'c' ? 44 : 28) || passed)
            {
                ai.wp.RemoveAt(0); if (ai.wp.Count == 0) Arrive(c, chase);
                wp = ai.wp[0]; dx = wp.x - c.x; dy = wp.y - c.y; dist = Hyp(dx, dy);
            }
            float fx = MathF.Cos(c.a), fy = MathF.Sin(c.a), v = c.vx * fx + c.vy * fy;
            float steer = Clamp(Wrap(MathF.Atan2(dy, dx) - c.a) * 2.2f, -1, 1);
            float tgt = chase ? c.spec.max * .85f : ai.panic > 0 ? c.spec.max * .8f : ai.cruise;
            if (wp.k == 'x' && ai.turn) tgt = MathF.Min(tgt, chase ? 170 : 95);
            if (wp.k == 'e' && dist < 110) tgt = MathF.Min(tgt, chase ? 210 : 120);
            if (wp.k == 'c') tgt = MathF.Min(tgt, 130);
            if (ai.panic > 0) ai.panic -= dt;
            bool stop = false;
            if (!chase && !(ai.panic > 0))
            {
                if (wp.k == 'e' && dist > 8 && dist < 40 + v * v / 900 && LightState(ai.ni, ai.nj, wp.d % 2 == 0) != 'g') stop = true;
                if (ai.pushT > 0) { ai.pushT -= dt; tgt = MathF.Min(tgt, 60); }
                else if (BlockedAhead(c)) { stop = true; ai.waitT += dt; if (ai.waitT > 4) { ai.waitT = 0; ai.pushT = 1.5f; } }
                else ai.waitT = MathF.Max(0, ai.waitT - dt * 2);
            }
            inp.hb = false; inp.steer = steer; inp.thr = 0; inp.brake = 0;
            if (stop) inp.brake = 1;
            else if (v < tgt - 5) inp.thr = chase ? 1 : .6f;
            else if (v > tgt + 25) inp.brake = .6f;
            if (ai.revT > 0) { ai.revT -= dt; inp.thr = -1; inp.brake = 0; inp.steer = -steer; }
            else if (!stop && MathF.Abs(v) < 12) { ai.stuckT += dt; if (ai.stuckT > 1.3f) { ai.revT = .9f; ai.stuckT = 0; } }
            else ai.stuckT = 0;
        }

        struct SpawnPt { public float x, y, a; public int ni, nj, d; }

        AI NewAI(SpawnPt sp)
        {
            var ai = new AI { ni = sp.ni, nj = sp.nj, d = sp.d, hasNode = true, cruise = Rand(120, 170) };
            var e = W.EntryPt(sp.ni, sp.nj, sp.d);
            ai.wp.Add(new Wp { x = e.x, y = e.y, k = 'e', d = sp.d });
            return ai;
        }

        void CopCarAI(Car c, float dt)
        {
            var ai = c.ai; var inp = c.inp; float dx = P.x - c.x, dy = P.y - c.y, d = Hyp(dx, dy);
            bool los = d < 380 && LOS(c.x, c.y, P.x, P.y);
            bool slowP = P.car == null || P.car.Speed < 50;
            if (!los) { GraphDrive(c, dt, true); return; }
            ai.wp.Clear(); ai.hasNode = false;
            float v = c.vx * MathF.Cos(c.a) + c.vy * MathF.Sin(c.a);
            inp.hb = false; inp.thr = 0; inp.brake = 0;
            if (slowP && d < 150)
            {
                inp.brake = 1; inp.steer = 0;
                if (MathF.Abs(v) < 40)
                { // deploy officers
                    bool swat = c.type == "swat";
                    for (int k = 0; k < 2; k++) { var s = SidePos(c, k); if (!Blocked(s.x, s.y, 7)) { var p = MakePed(PedKind.Cop, s.x, s.y, swat); p.speed = 165; } }
                    c.driver = Driver.None; c.ai = null;
                }
                return;
            }
            float lead = P.car != null ? .3f : 0, tx = P.x + (P.car != null ? P.car.vx : 0) * lead, ty = P.y + (P.car != null ? P.car.vy : 0) * lead;
            float diff = Wrap(MathF.Atan2(ty - c.y, tx - c.x) - c.a);
            inp.steer = Clamp(diff * 2.5f, -1, 1); inp.thr = 1;
            if (MathF.Abs(diff) > 1.2f && v > 180) { inp.thr = 0; inp.brake = .7f; }
            if (ai.revT > 0) { ai.revT -= dt; inp.thr = -1; inp.steer = -inp.steer; }
            else if (MathF.Abs(v) < 12) { ai.stuckT += dt; if (ai.stuckT > 1.2f) { ai.revT = .9f; ai.stuckT = 0; } }
            else ai.stuckT = 0;
        }

        bool SpawnOnRoad(float minD, float maxD, out SpawnPt sp)
        {
            sp = new SpawnPt();
            const int T = World.T;
            for (int k = 0; k < 24; k++)
            {
                int i = RandI(W.NV), j = RandI(W.NH), d = RandI(4);
                if (!W.HasNb(i, j, d)) continue;
                float dc = Hyp(W.Icx(i) - P.x, W.Icy(j) - P.y); if (dc < minD - 300 || dc > maxD + 300) continue;
                var e = W.ExitPt(i, j, d); int ni = i + World.DX[d], nj = j + World.DY[d];
                float seg = MathF.Abs(W.Icx(ni) - W.Icx(i)) + MathF.Abs(W.Icy(nj) - W.Icy(j)) - 2 * (T + 10) - 40, adv = Rand(0, MathF.Max(0, seg));
                float x = e.x + World.DX[d] * adv, y = e.y + World.DY[d] * adv, dp = Hyp(x - P.x, y - P.y);
                if (dp < minD || dp > maxD || (!warm && OnScreen(x, y, 70))) continue;
                bool near = false; foreach (var c in cars) if (MathF.Abs(c.x - x) < 80 && MathF.Abs(c.y - y) < 80) { near = true; break; }
                if (near) continue;
                sp = new SpawnPt { x = x, y = y, a = d * MathF.PI / 2, ni = ni, nj = nj, d = d };
                return true;
            }
            return false;
        }

        void TrafficManager(float dt)
        {
            trafT -= dt;
            if (trafT <= 0)
            {
                trafT = warm ? .02f : .25f;
                int n = 0; foreach (var c in cars) if (c.driver == Driver.AI) n++;
                if (n < (lowSpec ? 24 : 38) && cars.Count < 100)
                {
                    SpawnPt sp;
                    if (warm ? SpawnOnRoad(160, 1500, out sp) : SpawnOnRoad(300, 1500, out sp))
                    {
                        var c = MakeCar(Pick(TRAF), sp.x, sp.y, sp.a, Driver.AI); c.ai = NewAI(sp);
                        c.vx = MathF.Cos(sp.a) * 100; c.vy = MathF.Sin(sp.a) * 100;
                    }
                }
            }
            foreach (var c in cars)
            {
                if (c.m || c == P.car) continue;
                float d = Hyp(c.x - P.x, c.y - P.y);
                if (c.dead) { if ((c.deadT > 40 && !OnScreen(c.x, c.y, 80)) || d > 1300) c.gone = true; }
                else if (c.parked) { /* handled by LotManager */ }
                else if (d > 1900 || (c.driver == Driver.None && d > 1700)) c.gone = true;
            }
        }

        void LotManager()
        {
            foreach (var b in W.blocks)
            {
                if (b.spots.Count == 0) continue;
                float d = Hyp(b.cx - P.x, b.cy - P.y);
                if (!b.active && d < 1500 && d > 300 && !OnScreen(b.cx, b.cy, 100))
                {
                    b.active = true;
                    foreach (var sp in b.spots)
                    {
                        if (cars.Count > (lowSpec ? 50 : 85)) break;
                        var c = MakeCar(Pick(LOTCARS), sp.x, sp.y, sp.a, Driver.None); c.parked = true; sp.car = c;
                    }
                }
                else if (b.active && d > 1950)
                {
                    b.active = false;
                    foreach (var sp in b.spots) { if (sp.car != null && sp.car.parked && sp.car != P.car) sp.car.gone = true; sp.car = null; }
                }
            }
        }

        // ---- pedestrians
        public void HurtPed(Ped p, float dmg, bool byPlayer, bool hasSrc = false, float sx = 0, float sy = 0)
        {
            if (p.dead) return;
            if (!hasSrc) { sx = P.x; sy = P.y; }
            p.hp -= dmg;
            for (int k = 0; k < 3; k++) AddPart(p.x, p.y, Rand(-40, 40), Rand(-40, 40), .35f, 2.2f, 0xa01818);
            if (p.hp <= 0)
            {
                p.dead = true; p.deadT = 0;
                AddPart(p.x, p.y, 0, 0, 25, 11, 0x780a0a, 'd');
                if (p.kind != PedKind.Fare && Rand() < .7f)
                    pickups.Add(new Pickup { kind = "cash", x = p.x + Rand(-8, 8), y = p.y + Rand(-8, 8), amt = p.kind == PedKind.Gang ? RIr(60, 160) : RIr(8, 55), life = 40, hasLife = true });
                if (byPlayer) { kills++; if (p.kind == PedKind.Cop) AddHeat(1.3f, 3); else if (p.kind == PedKind.Civ || p.kind == PedKind.Fare) AddHeat(.7f); }
            }
            else if (byPlayer)
            {
                if (p.kind == PedKind.Cop) AddHeat(.6f, 2); else if (p.kind == PedKind.Civ) AddHeat(.15f);
            }
            if (p.kind == PedKind.Gang) foreach (var q in peds) if (q.kind == PedKind.Gang && Hyp(q.x - p.x, q.y - p.y) < 500) q.aggro = true;
            if (p.kind == PedKind.Civ && !p.dead) { p.fleeT = 7; p.fa = MathF.Atan2(p.y - sy, p.x - sx) + Rand(-.5f, .5f); }
        }

        public void HurtPlayer(float d)
        {
            if (mode != "play") return;
            if (P.armor > 0) { float a = MathF.Min(P.armor, d); P.armor -= a; d -= a; }
            P.hp -= d; P.hurtT = .35f;
            if (P.hp <= 0) { P.hp = 0; Die("WASTED"); }
        }

        void Scare(float x, float y, float r)
        {
            foreach (var p in peds)
                if (!p.dead && p.kind == PedKind.Civ && MathF.Abs(p.x - x) < r && MathF.Abs(p.y - y) < r)
                { p.fleeT = MathF.Max(p.fleeT, Rand(4, 7)); p.fa = MathF.Atan2(p.y - y, p.x - x) + Rand(-.6f, .6f); }
        }

        readonly int[] optX = new int[8], optY = new int[8], optD = new int[8]; readonly float[] optW = new float[8];
        void ChooseTarget(Ped p)
        {
            const int T = World.T;
            int tx = (int)MathF.Floor(p.x / T), ty = (int)MathF.Floor(p.y / T), n = 0;
            for (int d = 0; d < 4; d++)
            {
                int dx = World.DX[d], dy = World.DY[d]; byte nt = W.TileAt(tx + dx, ty + dy);
                float bas = d == p.dir ? 6 : d == (p.dir + 2) % 4 ? .2f : 2;
                if (World.PedOK(nt)) { optX[n] = tx + dx; optY[n] = ty + dy; optD[n] = d; optW[n] = nt == World.GRASS || nt == World.SAND ? bas * .15f : bas; n++; }
                else if (nt == World.ROAD)
                {
                    for (int k = 2; k <= 3; k++) if (World.PedOK(W.TileAt(tx + dx * k, ty + dy * k)))
                    { optX[n] = tx + dx * k; optY[n] = ty + dy * k; optD[n] = d; optW[n] = W.TileAt(tx, ty) == World.ROAD ? 8 : bas * .12f; n++; break; }
                }
            }
            p.hasTgt = true;
            if (n == 0) { p.tgx = p.x + Rand(-30, 30); p.tgy = p.y + Rand(-30, 30); return; }
            float sum = 0; for (int k = 0; k < n; k++) sum += optW[k];
            float r = Rand(sum); int o = 0;
            for (int k = 0; k < n; k++) { r -= optW[k]; if (r <= 0) { o = k; break; } }
            p.dir = optD[o]; p.tgx = (optX[o] + .5f) * T + Rand(-13, 13); p.tgy = (optY[o] + .5f) * T + Rand(-13, 13);
        }

        void NpcShoot(Ped p, float dmg, float err, float range)
        {
            float a = MathF.Atan2(P.y - p.y, P.x - p.x) + Rand(-err, err);
            FireShot(p.x + MathF.Cos(a) * 9, p.y + MathF.Sin(a) * 9, a, range, dmg, dmg * .5f, p);
            if (OnScreen(p.x, p.y, 100)) Sfx("shot", .5f);
        }

        void PedUpdate(Ped p, float dt)
        {
            if (p.dead) { p.deadT += dt; if (p.deadT > 15 && !p.m) p.gone = true; return; }
            float mx = 0, my = 0, face = 0; bool hasFace = false;
            int st = Stars; float dx = P.x - p.x, dy = P.y - p.y, d = Hyp(dx, dy);
            bool hostile = (p.kind == PedKind.Cop && st > 0) || (p.kind == PedKind.Gang && p.aggro);
            if (p.kind == PedKind.Fare) { face = MathF.Atan2(dy, dx); hasFace = true; }
            else if (hostile && mode == "play")
            {
                bool los = d < 520 && LOS(p.x, p.y, P.x, P.y); float ang = MathF.Atan2(dy, dx);
                face = ang; hasFace = true; p.cool -= dt;
                bool cop = p.kind == PedKind.Cop, shootOK = !cop || st >= 2; float keep = cop ? (st >= 2 ? 150 : 16) : 200;
                float spd = cop ? (st >= 3 ? 185 : 165) : 120;
                if (p.sideT > 0) { p.sideT -= dt; mx = MathF.Cos(p.sideA) * spd; my = MathF.Sin(p.sideA) * spd; }
                else if (d > keep || !los) { mx = MathF.Cos(ang) * spd; my = MathF.Sin(ang) * spd; }
                if (shootOK && los && d < (cop ? 300 : 340) && p.cool <= 0)
                {
                    if (p.swat) { p.cool = .22f; NpcShoot(p, 6, .13f, 340); }
                    else { p.cool = cop ? .8f : .65f; NpcShoot(p, cop ? 7 : 8, cop ? .1f : .12f, 340); }
                }
                if (cop && st <= 2 && ((P.car == null && d < 24) || (P.car != null && d < 40 && P.car.Speed < 30))) P.bustT += dt * 2;
            }
            else if (p.kind == PedKind.Gang)
            {
                if (d < 300 && mode == "play" && LOS(p.x, p.y, P.x, P.y)) p.aggro = true;
            }
            else if (p.fleeT > 0)
            {
                p.fleeT -= dt; mx = MathF.Cos(p.fa) * 150; my = MathF.Sin(p.fa) * 150;
                if (p.stuck > .35f) { p.fa += (Rand() < .5f ? 1 : -1) * MathF.PI / 2; p.stuck = 0; }
            }
            else
            {
                if (!p.hasTgt || p.stuck > 1.5f || Hyp(p.tgx - p.x, p.tgy - p.y) < 6) { ChooseTarget(p); p.stuck = 0; }
                float a = MathF.Atan2(p.tgy - p.y, p.tgx - p.x); mx = MathF.Cos(a) * p.speed; my = MathF.Sin(a) * p.speed;
            }
            mx += p.kx; my += p.ky; float damp = MathF.Exp(-6 * dt); p.kx *= damp; p.ky *= damp;
            float ox = p.x, oy = p.y, want = Hyp(mx, my) * dt;
            p.x += mx * dt; p.y += my * dt;
            float rdx, rdy; if (PushOut(p.x, p.y, p.r, out rdx, out rdy)) { p.x += rdx; p.y += rdy; }
            float moved = Hyp(p.x - ox, p.y - oy);
            if (want > .2f && moved < want * .45f)
            {
                p.stuck += dt;
                if (hostile && p.stuck > .5f && p.sideT <= 0) { p.sideT = .7f; p.sideA = MathF.Atan2(dy, dx) + (Rand() < .5f ? 1 : -1) * MathF.PI / 2; p.stuck = 0; }
            }
            else p.stuck = MathF.Max(0, p.stuck - dt);
            if (!hasFace && moved > .05f) { face = MathF.Atan2(p.y - oy, p.x - ox); hasFace = true; }
            if (hasFace) p.a += Wrap(face - p.a) * MathF.Min(1, dt * 10);
            p.walk += moved * .22f;
        }

        void PedCar(float dt)
        {
            var pedArr = peds.ToArray();
            foreach (var c in cars)
            {
                if (c.gone) continue;
                float sp = c.Speed, fx = MathF.Cos(c.a), fy = MathF.Sin(c.a), r = c.spec.W / 2, off = c.spec.L / 2 - r, reach = c.spec.L / 2 + 12;
                foreach (var e in pedArr)
                {
                    if (e.dead || e.gone) continue;
                    if (MathF.Abs(e.x - c.x) > reach || MathF.Abs(e.y - c.y) > reach) continue;
                    for (int k = 0; k < 3; k++)
                    {
                        float o = k == 0 ? off : k == 1 ? 0 : -off;
                        float dx = e.x - (c.x + fx * o), dy = e.y - (c.y + fy * o), d = Hyp(dx, dy), min = r + e.r;
                        if (d >= min) continue;
                        float nx = d > .01f ? dx / d : 1, ny = d > .01f ? dy / d : 0;
                        e.x += nx * (min - d); e.y += ny * (min - d);
                        bool closing = (c.vx * nx + c.vy * ny) > 0;
                        if (sp > 75 && closing && !c.dead)
                        {
                            e.kx = c.vx * .9f; e.ky = c.vy * .9f; bool pl = c.driver == Driver.Player;
                            HurtPed(e, sp * .45f, pl, true, c.x, c.y);
                            if (pl && !e.dead && e.kind == PedKind.Civ) AddHeat(.1f);
                            if (OnScreen(e.x, e.y)) Sfx("thud", .6f);
                        }
                        break;
                    }
                }
                if (P.car == null && mode == "play" && MathF.Abs(P.x - c.x) <= reach && MathF.Abs(P.y - c.y) <= reach)
                {
                    for (int k = 0; k < 3; k++)
                    {
                        float o = k == 0 ? off : k == 1 ? 0 : -off;
                        float dx = P.x - (c.x + fx * o), dy = P.y - (c.y + fy * o), d = Hyp(dx, dy), min = r + P.r;
                        if (d >= min) continue;
                        float nx = d > .01f ? dx / d : 1, ny = d > .01f ? dy / d : 0;
                        P.x += nx * (min - d); P.y += ny * (min - d);
                        if (sp > 75 && (c.vx * nx + c.vy * ny) > 0 && !c.dead) HurtPlayer(sp * .22f);
                        break;
                    }
                }
            }
        }

        void PedManager(float dt)
        {
            pedT -= dt;
            if (pedT <= 0)
            {
                pedT = warm ? .01f : .15f;
                int n = 0; foreach (var p in peds) if (p.kind == PedKind.Civ && !p.dead) n++;
                if (n < (lowSpec ? 32 : 56)) for (int k = 0; k < 8; k++)
                {
                    float a = Rand(TAU), r = warm ? Rand(90, 1400) : Rand(300, 1450), x = P.x + MathF.Cos(a) * r, y = P.y + MathF.Sin(a) * r; byte tt = W.TileAtP(x, y);
                    if ((tt == World.WALK || tt == World.PARK || tt == World.PLAZA) && (warm || !OnScreen(x, y, -350))) { MakePed(PedKind.Civ, x, y); break; }
                }
            }
            foreach (var p in peds) { if (p.m) continue; float d = Hyp(p.x - P.x, p.y - P.y); if (d > (p.kind == PedKind.Cop ? 900 : 1650)) p.gone = true; }
        }

        // ---- police
        void CopManager(float dt)
        {
            int st = Stars;
            if (heat > 0 && heat < 1) heat = MathF.Max(0, heat - .03f * dt);
            if (st == 0)
            {
                foreach (var c in cars) if (c.driver == Driver.Cop) { c.driver = Driver.AI; if (c.ai != null) { c.ai.wp.Clear(); c.ai.hasNode = false; } }
                evadeT = 0; return;
            }
            int active = 0, foot = 0; bool seen = false;
            foreach (var c in cars)
            {
                if (c.dead) continue;
                if ((c.type == "police" || c.type == "swat") && c.driver == Driver.AI && Hyp(c.x - P.x, c.y - P.y) < 700) c.driver = Driver.Cop;
                if (c.driver == Driver.Cop) { active++; float d = Hyp(c.x - P.x, c.y - P.y); if (d < 480 && LOS(c.x, c.y, P.x, P.y)) seen = true; }
            }
            foreach (var p in peds) if (p.kind == PedKind.Cop && !p.dead) { foot++; float d = Hyp(p.x - P.x, p.y - P.y); if (d < 480 && LOS(p.x, p.y, P.x, P.y)) seen = true; }
            copSpawnT -= dt;
            if (copSpawnT <= 0 && active + (foot + 1) / 2 < st + 1 && cars.Count < 95)
            {
                SpawnPt sp;
                if (SpawnOnRoad(350, 1500, out sp))
                {
                    var c = MakeCar(st >= 4 && Rand() < .45f ? "swat" : "police", sp.x, sp.y, sp.a, Driver.Cop); c.ai = NewAI(sp);
                    copSpawnT = MathF.Max(1.2f, 3.5f - st * .5f);
                }
            }
            if (seen) evadeT = 0;
            else { evadeT += dt; if (evadeT > 9 + st * 4) { heat = 0; evadeT = 0; Note("You lost the cops"); } }
        }

        // ---- weapons
        readonly List<Ped> nearP = new List<Ped>(); readonly List<Car> nearC = new List<Car>();
        /// <summary>Hitscan shot. owner == null means the player fired.</summary>
        void FireShot(float sx, float sy, float ang, float range, float dmg, float carDmg, Ped owner)
        {
            float dx = MathF.Cos(ang), dy = MathF.Sin(ang); bool byP = owner == null;
            float hitT = range;
            nearP.Clear(); nearC.Clear();
            foreach (var p in peds) if (!p.dead && p != owner && MathF.Abs(p.x - sx) < range + 20 && MathF.Abs(p.y - sy) < range + 20 && (byP || owner.kind != p.kind)) nearP.Add(p);
            foreach (var c in cars) if (!c.gone && MathF.Abs(c.x - sx) < range + 40 && MathF.Abs(c.y - sy) < range + 40) nearC.Add(c);
            bool done = false;
            for (float k = 6; k < range && !done; k += 6)
            {
                float x = sx + dx * k, y = sy + dy * k;
                if (W.TileAtP(x, y) == World.BLDG) { hitT = k; AddPart(x, y, -dx * 40, -dy * 40, .2f, 2, 0xdddddd); break; }
                foreach (var p in nearP) if (!p.dead && MathF.Abs(p.x - x) < 8 && MathF.Abs(p.y - y) < 8) { HurtPed(p, dmg, byP, true, sx, sy); hitT = k; done = true; break; }
                if (done) break;
                if (!byP && P.car == null && mode == "play" && MathF.Abs(P.x - x) < 8 && MathF.Abs(P.y - y) < 8) { HurtPlayer(dmg); hitT = k; break; }
                foreach (var c in nearC)
                {
                    float rx = x - c.x, ry = y - c.y; if (MathF.Abs(rx) > 34 || MathF.Abs(ry) > 34) continue;
                    float ca = MathF.Cos(c.a), sa = MathF.Sin(c.a), lx = rx * ca + ry * sa, ly = -rx * sa + ry * ca;
                    if (MathF.Abs(lx) < c.spec.L / 2 && MathF.Abs(ly) < c.spec.W / 2)
                    {
                        if (byP && c == P.car) continue;
                        DamageCar(c, carDmg, byP); if (c == P.car && !byP) HurtPlayer(dmg * .35f);
                        AddPart(x, y, -dx * 60, -dy * 60, .2f, 2, 0xffd27a); hitT = k; done = true; break;
                    }
                }
            }
            tracers.Add(new Tracer { x1 = sx, y1 = sy, x2 = sx + dx * hitT, y2 = sy + dy * hitT, life = .07f });
        }

        void PlayerAttack()
        {
            var w = WEAP[P.cur];
            if (P.cur != FIST && P.ammo[P.cur] <= 0) { P.cur = FIST; return; }
            P.cool = w.rate;
            if (P.cur == FIST)
            {
                P.punchT = .18f; Sfx("thud", .3f);
                foreach (var p in peds.ToArray())
                {
                    if (p.dead) continue; float dx = p.x - P.x, dy = p.y - P.y, d = Hyp(dx, dy);
                    if (d < w.range && MathF.Abs(Wrap(MathF.Atan2(dy, dx) - P.a)) < 1.1f) { p.kx = MathF.Cos(P.a) * 160; p.ky = MathF.Sin(P.a) * 160; HurtPed(p, w.dmg, true); }
                }
                return;
            }
            P.ammo[P.cur]--;
            float mx = P.x + MathF.Cos(P.a) * 12, my = P.y + MathF.Sin(P.a) * 12;
            for (int k = 0; k < w.pellets; k++) FireShot(mx, my, P.a + Rand(-w.spread, w.spread), w.range, w.dmg, w.carDmg, null);
            AddPart(mx, my, 0, 0, .06f, 7, 0xffe9a0, 'f');
            Sfx("shot", 1); Scare(P.x, P.y, 380);
            if (gunHeatT <= 0)
            {
                gunHeatT = 1;
                foreach (var p in peds) if (!p.dead && (p.kind == PedKind.Civ || p.kind == PedKind.Cop) && Hyp(p.x - P.x, p.y - P.y) < 300) { AddHeat(.14f); break; }
            }
        }

        public void SwitchWeapon(int dir)
        {
            int i = P.cur;
            for (int k = 0; k < 4; k++) { i = (i + dir + 4) % 4; if (P.own[i] && (i == FIST || P.ammo[i] > 0)) { P.cur = i; return; } }
        }
        public void SelectWeapon(int n) { if (n >= 0 && n < 4 && P.own[n] && (n == FIST || P.ammo[n] > 0)) P.cur = n; }
        public void GiveWeapon(int n, int ammo) { P.own[n] = true; P.ammo[n] += ammo; P.cur = n; }

        // ---- player
        Car NearestCar(float maxD)
        {
            Car best = null; float bd = maxD;
            foreach (var c in cars) { if (c.dead || c.gone || c.burnT > 0) continue; float d = Hyp(c.x - P.x, c.y - P.y) - c.spec.L / 2; if (d < bd) { bd = d; best = c; } }
            return best;
        }
        Shop NearShop() { foreach (var s in shops) if (s.k != "police" && Hyp(s.pos.x - P.x, s.pos.y - P.y) < 30) return s; return null; }
        bool Hostile(Ped p) { return (p.kind == PedKind.Cop && Stars > 0) || (p.kind == PedKind.Gang && p.aggro); }

        /// <summary>Enter / exit vehicle, or use the shop the player stands on.</summary>
        public void Action()
        {
            if (mode != "play") return;
            if (P.car != null)
            {
                var c = P.car;
                if (c.Speed > 150 && c.burnT <= 0) { Note("Slow down to get out"); return; }
                V2 pos; if (!FreeSide(c, out pos)) { Note("No room to get out"); return; }
                if (c.Speed > 90) HurtPlayer(8);
                c.driver = Driver.None; P.car = null; P.x = pos.x; P.y = pos.y; Sfx("door", .6f); return;
            }
            var n = NearestCar(26); var shop = NearShop();
            if (n != null)
            {
                if (n.driver == Driver.AI || n.driver == Driver.Cop) { bool cop = n.driver == Driver.Cop; EjectDriver(n, true); if (cop) AddHeat(1, 2); else AddHeat(.4f); Scare(n.x, n.y, 200); }
                n.driver = Driver.Player; n.ai = null; n.parked = false; P.car = n; zone = n.spec.name; zoneT = 2.5f; Sfx("door", .6f); return;
            }
            if (shop != null) UseShop(shop);
        }

        void PlayerUpdate(float dt)
        {
            P.cool -= dt; P.hurtT -= dt; P.punchT -= dt; gunHeatT -= dt; sprayT -= dt;
            P.bustT = MathF.Max(0, P.bustT - dt);
            prompt = "";
            string kk = inp.actionLabel + ": ";
            if (P.car != null)
            {
                var c = P.car; var ci = c.inp; float vf = c.vx * MathF.Cos(c.a) + c.vy * MathF.Sin(c.a);
                ci.thr = 0; ci.brake = 0; ci.hb = inp.handbrake;
                ci.steer = Clamp(inp.moveX, -1, 1);
                if (inp.moveY > .2f) ci.thr = MathF.Min(1, inp.moveY * 1.3f);
                else if (inp.moveY < -.2f) { if (vf > 25) ci.brake = 1; else ci.thr = -MathF.Min(1, -inp.moveY * 1.3f); }
                if (inp.gas) { ci.thr = 1; ci.brake = 0; }
                if (inp.brake) { if (vf > 25) { ci.brake = 1; ci.thr = 0; } else { ci.thr = -1; ci.brake = 0; } }
                if (c.burnT > 0) prompt = "GET OUT! (" + inp.actionLabel + ")";
                foreach (var s in shops)
                    if (s.k == "spray" && Hyp(s.pos.x - c.x, s.pos.y - c.y) < 40 && c.Speed < 80 && sprayT <= 0)
                    {
                        sprayT = 4;
                        if (money < 200) Note("Spray shop costs $200");
                        else { money -= 200; c.color = Pick(CAR_COLS); c.hp = 100; c.burnT = 0; heat = 0; evadeT = 0; Note("New paint. Wanted level cleared."); Sfx("pick", 1); }
                    }
            }
            else
            {
                float f = inp.moveY, r = inp.moveX;
                if (inp.stickTurns) { P.a = Wrap(P.a + inp.moveX * 2.4f * dt); r = 0; }
                float mx = MathF.Cos(P.a) * f - MathF.Sin(P.a) * r, my = MathF.Sin(P.a) * f + MathF.Cos(P.a) * r;
                float m = Hyp(mx, my), sp = inp.sprint || (inp.stickTurns && m > .9f) ? 235 : 150;
                if (m > 0) { float k = MathF.Min(1, m) / m; P.x += mx * k * sp * dt; P.y += my * k * sp * dt; P.walk += sp * dt * .22f; }
                float dx, dy; if (PushOut(P.x, P.y, P.r, out dx, out dy)) { P.x += dx; P.y += dy; }
                if (inp.autoAim)
                {
                    Ped tgt = null; float bd = WEAP[P.cur].range + 30;
                    foreach (var p in peds) { if (p.dead || !Hostile(p)) continue; float d = Hyp(p.x - P.x, p.y - P.y); if (d < bd && LOS(P.x, P.y, p.x, p.y)) { bd = d; tgt = p; } }
                    if (tgt != null) P.a = MathF.Atan2(tgt.y - P.y, tgt.x - P.x);
                    if (inp.fire && P.cur == FIST && P.cool > .3f)
                    {
                        bool threat = false; foreach (var p in peds) if (!p.dead && Hostile(p) && Hyp(p.x - P.x, p.y - P.y) < 300) { threat = true; break; }
                        if (threat) foreach (int n in new[] { SMG, SHOTGUN, PISTOL }) if (P.own[n] && P.ammo[n] > 0) { P.cur = n; break; }
                    }
                }
                if (inp.fire && P.cool <= 0) PlayerAttack();
                var c = NearestCar(26); var shop = NearShop();
                if (c != null) prompt = kk + (c.driver != Driver.None ? "jack " : "enter ") + c.spec.name;
                else if (shop != null) prompt = kk + (shop.k == "safe" ? "Save game & rest" : shop.k == "hosp" ? "Patch up ($100)" : shop.name);
            }
            if (P.bustT > 1.8f) Die("BUSTED");
            foreach (var k in pickups)
            {
                if (k.hideT > 0 || k.gone) continue;
                if (Hyp(k.x - P.x, k.y - P.y) > (P.car != null ? 26 : 18)) continue;
                if (k.kind == "cash") { money += k.amt; k.gone = true; Sfx("pick", .6f); }
                else if (k.kind == "health") { if (P.hp >= P.maxHp) continue; P.hp = P.maxHp; k.hideT = 90; Sfx("pick", 1); }
                else if (k.kind == "armor") { if (P.armor >= 100) continue; P.armor = 100; k.hideT = 120; Sfx("pick", 1); }
                else if (k.kind == "token")
                {
                    k.gone = true; tokens.Add(k.idx); money += 250; Sfx("pass", 1);
                    if (tokens.Count >= 20) { money += 10000; P.maxHp = 150; P.hp = 150; SetBanner("ALL WAVE TOKENS", "+$10,000 and max health up", 0x3cc4c0); }
                    else Note("Wave token " + tokens.Count + "/20  +$250");
                    Save();
                }
            }
        }

        void Die(string kind)
        {
            if (mode != "play") return;
            mode = "dead"; deadKind = kind; deadT = 0; prompt = ""; P.dead = kind == "WASTED";
            if (P.car != null) { P.car.driver = Driver.None; P.car.inp.thr = 0; P.car = null; }
            if (mission != null) FailMission(kind == "WASTED" ? "You got wasted" : "You got busted", true);
            SetBanner(kind, "", kind == "WASTED" ? 0xe5484d : 0x5b8cff); Sfx("fail", 1);
        }

        void DeadUpdate(float dt)
        {
            deadT += dt;
            if (deadT < 3.4f) return;
            bool busted = deadKind == "BUSTED"; var at = busted ? W.L["police"] : W.L["hospital"];
            P.x = at.x; P.y = at.y + 4; P.dead = false; P.hp = P.maxHp; P.armor = 0; P.bustT = 0; heat = 0; evadeT = 0;
            money = Math.Max(0, money - Math.Min(1000, money / 10));
            if (busted) { for (int i = 1; i < 4; i++) { P.own[i] = false; P.ammo[i] = 0; } P.cur = FIST; }
            clock = (clock + 360) % 1440;
            foreach (var p in peds) if (p.kind == PedKind.Cop && !p.m) p.gone = true;
            foreach (var c in cars) if (c.driver == Driver.Cop) c.gone = true;
            mode = "play"; respawned = true;
            Note(busted ? "The cops took your weapons." : "Patched up at the hospital.");
        }

        // ---- shops
        public static readonly GunItem[] GUN_ITEMS =
        {
            new GunItem { weapon = PISTOL, label = "Pistol", sub = "60 rounds", price = 300, ammo = 60, refill = 100 },
            new GunItem { weapon = SMG, label = "SMG", sub = "150 rounds", price = 1200, ammo = 150, refill = 300 },
            new GunItem { weapon = SHOTGUN, label = "Shotgun", sub = "30 shells", price = 1800, ammo = 30, refill = 350 },
            new GunItem { weapon = -1, label = "Body armor", sub = "full plate", price = 500 },
        };

        void UseShop(Shop s)
        {
            if (s.k == "safe") { P.hp = P.maxHp; Save(); Note("Game saved."); Sfx("pick", 1); }
            else if (s.k == "hosp")
            {
                if (P.hp >= P.maxHp) Note("You are fine.");
                else if (money < 100) Note("Not enough cash.");
                else { money -= 100; P.hp = P.maxHp; Note("Patched up."); Sfx("pick", 1); }
            }
            else if (s.k == "gun") shopOpen = true;
        }

        public int ItemPrice(int i) { var it = GUN_ITEMS[i]; return it.weapon >= 0 && P.own[it.weapon] ? it.refill : it.price; }
        public bool CanBuy(int i) { var it = GUN_ITEMS[i]; return money >= ItemPrice(i) && !(it.weapon < 0 && P.armor >= 100); }
        public bool Buy(int i)
        {
            if (!CanBuy(i)) return false;
            var it = GUN_ITEMS[i]; int price = ItemPrice(i);
            if (it.weapon < 0) P.armor = 100; else GiveWeapon(it.weapon, it.ammo);
            money -= price; Sfx("pick", 1); return true;
        }

        // ---- main update
        public void Update(float dt)
        {
            t += dt; clock = (clock + dt) % 1440; warm = t < 2.5f; respawned = false;
            if (mode == "play") PlayerUpdate(dt); else if (mode == "dead") DeadUpdate(dt);
            for (int n = 0; n < cars.Count; n++)
            {
                var c = cars[n];
                if (c.gone) continue;
                if (c.dead) { c.deadT += dt; c.inp.thr = 0; c.inp.steer = 0; c.inp.brake = 1; }
                else if (c.driver == Driver.AI && c.ai != null) GraphDrive(c, dt, false);
                else if (c.driver == Driver.Cop && c.ai != null) CopCarAI(c, dt);
                else if (c.driver != Driver.Player) { c.inp.thr = 0; c.inp.steer = 0; c.inp.hb = false; c.inp.brake = .5f; }
                CarPhysics(c, dt);
                if (!c.dead)
                {
                    if (c.hp < 40)
                    {
                        c.smoke -= dt;
                        if (c.smoke <= 0 && OnScreen(c.x, c.y, 60))
                        {
                            c.smoke = .08f; var f = SidePos(c, 3);
                            AddPart(f.x - MathF.Cos(c.a) * 16, f.y - MathF.Sin(c.a) * 16, Rand(-12, 12), Rand(-30, -8), 1, Rand(5, 9), c.burnT > 0 ? Pick(BURN_COLS) : 0x555555, c.burnT > 0 ? 'f' : 's');
                        }
                    }
                    if (c.burnT > 0)
                    {
                        c.burnT -= dt;
                        if (c.burnT <= 0)
                        {
                            c.dead = true; c.hp = 0; bool wasP = P.car == c;
                            if (wasP) { c.driver = Driver.None; P.car = null; } else if (c.driver != Driver.None) { c.driver = Driver.None; c.ai = null; }
                            Explode(c.x, c.y, c.byPlayer); if (wasP) HurtPlayer(999); c.color = 0x1b1b1d;
                        }
                    }
                }
            }
            for (int i = 0; i < cars.Count; i++)
            {
                var a = cars[i]; if (a.gone) continue;
                for (int j = i + 1; j < cars.Count; j++) { var b = cars[j]; if (!b.gone && MathF.Abs(a.x - b.x) < 70 && MathF.Abs(a.y - b.y) < 70) CarCar(a, b); }
            }
            if (P.car != null) { P.x = P.car.x; P.y = P.car.y; P.a = P.car.a; }
            for (int n = 0; n < peds.Count; n++) if (!peds[n].gone) PedUpdate(peds[n], dt);
            PedCar(dt);
            CopManager(dt); TrafficManager(dt); PedManager(dt); LotManager();
            foreach (var k in pickups) { if (k.hideT > 0) k.hideT -= dt; if (k.hasLife) { k.life -= dt; if (k.life <= 0) k.gone = true; } }
            MissionUpdate(dt);
            foreach (var p in parts) { p.life -= dt; if (p.type != 'd') { p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= .96f; p.vy *= .96f; } }
            for (int n = 0; n < tracers.Count; n++) { var tr = tracers[n]; tr.life -= dt; tracers[n] = tr; }
            cars.RemoveAll(c => c.gone); peds.RemoveAll(p => p.gone); pickups.RemoveAll(p => p.gone);
            parts.RemoveAll(p => p.life <= 0); tracers.RemoveAll(q => q.life <= 0);
            string zk = W.DistrictKey(P.x, P.y); if (zk != zoneKey) { zoneKey = zk; zone = World.DistrictName(zk); zoneT = 3; }
            if (zoneT > 0) zoneT -= dt;
            if (banner != null) { banner.t += dt; if (banner.t > 4) banner = null; }
            if (brief != null) { brief.t -= dt; if (brief.t <= 0) brief = null; }
            if (note != null) { note.t -= dt; if (note.t <= 0) note = null; }
            shake = MathF.Max(0, shake - dt * 30);
        }

        public float NightAmount()
        {
            float h = clock / 60;
            if (h >= 20 || h < 5) return 1; if (h >= 18) return (h - 18) / 2; if (h < 7) return 1 - (h - 5) / 2; return 0;
        }
    }
}
