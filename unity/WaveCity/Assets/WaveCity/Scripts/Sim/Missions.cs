// Wave City - story missions.
using System;
using System.Collections.Generic;

namespace WaveCity.Sim
{
    public sealed partial class Game
    {
        public readonly List<MissionDef> MISSIONS = new List<MissionDef>();

        struct RoadPt { public float x, y; public bool horiz; public V2 V { get { return new V2(x, y); } } }

        RoadPt RoadPoint(V2 from, float minD, float maxD)
        {
            RoadPt best = new RoadPt { x = from.x, y = from.y }; float bs = 1e18f;
            for (int k = 0; k < 80; k++)
            {
                int i = RandI(W.NV), j = RandI(W.NH), d = RandI(4);
                if (!W.HasNb(i, j, d)) continue;
                var p = new RoadPt { x = (W.Icx(i) + W.Icx(i + World.DX[d])) / 2, y = (W.Icy(j) + W.Icy(j + World.DY[d])) / 2, horiz = d % 2 == 0 };
                float dd = Hyp(p.x - from.x, p.y - from.y);
                if (dd >= minD && dd <= maxD) return p;
                float sc = dd < minD ? minD - dd : dd - maxD; if (sc < bs) { bs = sc; best = p; }
            }
            return best;
        }
        static V2 Kerb(RoadPt p) { return p.horiz ? new V2(p.x, p.y + 64) : new V2(p.x + 64, p.y); }
        static float Manh(V2 a, V2 b) { return MathF.Abs(a.x - b.x) + MathF.Abs(a.y - b.y); }

        List<Ped> SpawnGang(Mission m, float x, float y, int n, float rad)
        {
            var o = new List<Ped>();
            for (int k = 0; k < n; k++)
            {
                float px = x, py = y;
                for (int q = 0; q < 12; q++) { px = x + Rand(-rad, rad); py = y + Rand(-rad, rad); if (!World.Solid(W.TileAtP(px, py)) && !Blocked(px, py, 8)) break; }
                var p = MakePed(PedKind.Gang, px, py); p.m = true; m.peds.Add(p); o.Add(p);
            }
            return o;
        }

        static Step Goto(V2 pos, float r, string text) { return new Step { t = StepT.Goto, hasPos = true, pos = pos, r = r, text = text }; }

        void BuildMissions()
        {
            var L = W.L;
            MISSIONS.Add(new MissionDef
            {
                name = "Last Call", who = "Mags", at = "clubM", reward = 500,
                intro = "Another night dancing at Club Tide, and the tips still don't cover rent. One of the regulars, Mags, runs a garage up in Old Harbor and she pays for wheels. Any wheels.",
                build = m =>
                {
                    var g = Goto(L["garage"], 60, "Drive it to Mags' garage in Old Harbor"); g.car = true; g.stop = true;
                    return new List<Step> { new Step { t = StepT.Car, text = "Get a vehicle - walk up to one and press " + inp.actionLabel }, g };
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Hot Delivery", who = "Mags", at = "garage", reward = 900,
                intro = "Mags: \"A parcel is waiting across town. Grab it, then get it to my buyer before it goes cold. Do not open it.\"",
                build = m =>
                {
                    var a = RoadPoint(L["garage"], 900, 1900); var b = RoadPoint(a.V, 1500, 2700);
                    var s2 = Goto(b.V, 55, "Deliver the parcel before the timer runs out"); s2.hasTime = true; s2.time = MathF.Round(Manh(a.V, b.V) / 150 + 18);
                    return new List<Step> { Goto(a.V, 55, "Pick up the parcel"), s2 };
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Fare Game", who = "Mags", at = "garage", reward = 1200,
                intro = "Mags: \"My cab driver quit. Three fares are waiting - any car will do, they are not picky. Stop next to them.\"",
                build = m =>
                {
                    var steps = new List<Step> { new Step { t = StepT.Car, text = "Get a vehicle" } }; V2 prev = L["garage"];
                    for (int k = 0; k < 3; k++)
                    {
                        var a = RoadPoint(prev, 600, 1300); var b = RoadPoint(a.V, 900, 1900); var kp = Kerb(a);
                        var fare = MakePed(PedKind.Fare, kp.x, kp.y); fare.m = true; m.peds.Add(fare);
                        var s1 = Goto(a.V, 60, "Pick up fare " + (k + 1) + " of 3"); s1.car = true; s1.stop = true; s1.hasTime = true; s1.time = MathF.Round(Manh(prev, a.V) / 140 + 25);
                        s1.failIf = () => fare.dead ? "Your fare is dead" : null; s1.done = () => { fare.gone = true; Sfx("door", .6f); };
                        var s2 = Goto(b.V, 60, "Drop off fare " + (k + 1) + " of 3"); s2.car = true; s2.stop = true; s2.hasTime = true; s2.time = MathF.Round(Manh(a.V, b.V) / 140 + 18);
                        s2.done = () => { money += 150; Note("Fare paid +$150"); };
                        steps.Add(s1); steps.Add(s2); prev = b.V;
                    }
                    return steps;
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Heat Check", who = "DJ Static", at = "static", reward = 1500,
                intro = "DJ Static: \"I just read your name out on pirate radio. Whoops. Two stars of heat incoming - break line of sight until they give up, or roll through a spray shop (S on the map).\"",
                build = m => new List<Step> { new Step { t = StepT.Lose, text = "Lose your wanted level", start = () => { heat = MathF.Max(heat, 2.6f); evadeT = 0; copSpawnT = 0; } } }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Collections", who = "DJ Static", at = "static", reward = 2500,
                intro = "DJ Static: \"The Riptide crew jammed my signal. They hang out in the park up north. Here is a pistol - go and un-jam it.\"",
                build = m =>
                {
                    GiveWeapon(PISTOL, 80); var tg = SpawnGang(m, L["gang"].x, L["gang"].y, 5, 80);
                    return new List<Step> { Goto(L["gang"], 330, "Go to the Riptide hangout in the northern park"), new Step { t = StepT.Kill, pedTargets = tg, text = "Take out the Riptide crew" } };
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Tail Lights", who = "DJ Static", at = "static", reward = 3000,
                intro = "DJ Static: \"Street sprint, live on air. Hit every checkpoint before the clock dies and the pot is yours.\"",
                build = m =>
                {
                    var steps = new List<Step> { new Step { t = StepT.Car, text = "Get a vehicle" } };
                    int i, j, d = -1; W.NearestNode(L["static"].x, L["static"].y, out i, out j);
                    float total = 0; var prev = new V2(W.Icx(i), W.Icy(j)); var pts = new List<V2>();
                    for (int k = 0; k < 12; k++)
                    {
                        var o = new List<int>(); for (int n = 0; n < 4; n++) if (W.HasNb(i, j, n) && (d < 0 || n != (d + 2) % 4)) o.Add(n);
                        d = o.Contains(0) && Rand() < .5f ? 0 : o[RandI(o.Count)]; i += World.DX[d]; j += World.DY[d];
                        var p = new V2(W.Icx(i), W.Icy(j)); total += Manh(prev, p); prev = p; pts.Add(p);
                    }
                    for (int k = 0; k < pts.Count; k++)
                    {
                        var s = Goto(pts[k], 80, "Checkpoint " + (k + 1) + " of 12"); s.car = true;
                        if (k == 0) { s.hasTime = true; s.time = MathF.Round(total / 165 + 14); }
                        if (k + 1 < pts.Count) { s.hasNext = true; s.next = pts[k + 1]; }
                        steps.Add(s);
                    }
                    return steps;
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "Scrap Value", who = "The Tide", at = "tide", reward = 4000,
                intro = "The Tide: \"Riptide moves product in three magenta vans. Take this shotgun. I want all three burning - shoot them or ram them.\"",
                build = m =>
                {
                    GiveWeapon(SHOTGUN, 40); var vans = new List<Car>(); V2 prev = L["tide"];
                    for (int k = 0; k < 3; k++)
                    {
                        var a = RoadPoint(prev, 900, 1900); var kp = Kerb(a); var kk = a.horiz ? new V2(kp.x, kp.y + 8) : new V2(kp.x + 8, kp.y);
                        var v = MakeCar("van", kk.x, kk.y, a.horiz ? 0 : MathF.PI / 2, Driver.None); v.color = 0xc2389b; v.m = true; v.parked = false; m.cars.Add(v); vans.Add(v);
                        SpawnGang(m, kk.x + (a.horiz ? 60 : 0), kk.y + (a.horiz ? 0 : 60), 2, 26); prev = a.V;
                    }
                    return new List<Step> { new Step { t = StepT.Destroy, carTargets = vans, textFn = () => "Destroy the Riptide vans (" + vans.FindAll(v => v.dead).Count + "/3)" } };
                }
            });
            MISSIONS.Add(new MissionDef
            {
                name = "The Big Wave", who = "The Tide", at = "tide", reward = 50000,
                intro = "The Tide: \"One last job. First Wave Bank, Neon Heights. Walk in, crack the vault, walk out rich. The whole city will come down on you. Wear this vest.\"",
                build = m =>
                {
                    P.armor = 100;
                    var s1 = Goto(L["bank"], 34, "Go to the First Wave Bank on foot"); s1.foot = true;
                    var s2 = new Step { t = StepT.Hold, hasPos = true, pos = L["bank"], r = 60, secs = 9, text = "Cracking the vault - stay close!" };
                    s2.start = () => { heat = MathF.Max(heat, 3.3f); evadeT = 0; copSpawnT = 0; };
                    s2.done = () => { heat = MathF.Max(heat, 4.3f); Note("Vault cracked. Run!"); };
                    return new List<Step> { s1, s2, new Step { t = StepT.Lose, text = "Lose the cops" }, Goto(L["safe"], 50, "Get back to the safehouse") };
                }
            });
        }

        public void StartMission(int idx)
        {
            var def = MISSIONS[idx]; var m = new Mission { def = def, idx = idx };
            mission = m; m.steps = def.build(m);
            SetBanner(def.name, "A job for " + def.who, 0xf2c94c); brief = new Timed { text = def.intro, t = 9 }; Sfx("pick", 1);
            NextStep(m);
        }

        void NextStep(Mission m)
        {
            if (m.si >= 0 && m.si < m.steps.Count && m.steps[m.si].done != null) m.steps[m.si].done();
            m.si++;
            if (m.si >= m.steps.Count) { PassMission(m); return; }
            var s = m.steps[m.si];
            if (s.hasTime) { m.timer = s.time; m.hasTimer = true; }
            if (s.start != null) s.start();
            if (m.si > 0) Sfx("pick", .7f);
        }

        void EndMission(Mission m)
        {
            foreach (var c in m.cars) c.m = false;
            foreach (var p in m.peds) { p.m = false; if (p.kind == PedKind.Fare || p.dead) p.gone = true; }
            mission = null; armed = false;
        }

        void PassMission(Mission m)
        {
            EndMission(m); money += m.def.reward; story = m.idx + 1;
            SetBanner("MISSION PASSED", "+$" + m.def.reward.ToString("N0", System.Globalization.CultureInfo.InvariantCulture), 0xf2c94c); Sfx("pass", 1); Save();
            if (story >= MISSIONS.Count && !ended) { ended = true; Save(); endT = 4.5f; }
        }

        void FailMission(string why, bool quiet = false)
        {
            var m = mission; if (m == null) return;
            EndMission(m);
            if (!quiet) { SetBanner("MISSION FAILED", why, 0xe5484d); Sfx("fail", 1); } else brief = new Timed { text = "Mission failed: " + why, t = 6 };
        }

        void MissionUpdate(float dt)
        {
            if (endT > 0) { endT -= dt; if (endT <= 0 && mode == "play") showEnd = true; }
            var m = mission;
            if (m == null)
            {
                if (story < MISSIONS.Count && mode == "play")
                {
                    var at = W.L[MISSIONS[story].at]; float d = Hyp(at.x - P.x, at.y - P.y);
                    if (d > 75) armed = true; // must step away from a marker before it can trigger again
                    else if (armed && d < 30 && (P.car == null || P.car.Speed < 70) && Stars == 0) StartMission(story);
                }
                return;
            }
            var s = m.steps[m.si];
            if (s.failIf != null) { string f = s.failIf(); if (f != null) { FailMission(f); return; } }
            if (m.hasTimer) { m.timer -= dt; if (m.timer <= 0) { FailMission("Out of time"); return; } }
            bool inR = s.hasPos && Hyp(P.x - s.pos.x, P.y - s.pos.y) < s.r;
            switch (s.t)
            {
                case StepT.Car: if (P.car != null) NextStep(m); break;
                case StepT.Goto: if (inR && (!s.car || P.car != null) && (!s.foot || P.car == null) && (!s.stop || P.car == null || P.car.Speed < 45)) NextStep(m); break;
                case StepT.Hold: s.prog = Clamp(s.prog + (inR && P.car == null ? dt : -dt * .5f), 0, s.secs); if (s.prog >= s.secs) NextStep(m); break;
                case StepT.Kill: if (s.pedTargets.TrueForAll(p => p.dead)) NextStep(m); break;
                case StepT.Destroy: if (s.carTargets.TrueForAll(c => c.dead)) NextStep(m); break;
                case StepT.Lose: if (Stars == 0) NextStep(m); break;
            }
        }

        public Step CurrentStep { get { return mission != null && mission.si >= 0 && mission.si < mission.steps.Count ? mission.steps[mission.si] : null; } }

        readonly List<Target> targetBuf = new List<Target>();
        /// <summary>World positions the HUD should point at (mission start, objective, or live targets).</summary>
        public List<Target> MissionTargets()
        {
            targetBuf.Clear();
            var m = mission;
            if (m == null)
            {
                if (story < MISSIONS.Count) { var at = W.L[MISSIONS[story].at]; targetBuf.Add(new Target { x = at.x, y = at.y, start = true }); }
                return targetBuf;
            }
            var s = CurrentStep; if (s == null) return targetBuf;
            if (s.hasPos) targetBuf.Add(new Target { x = s.pos.x, y = s.pos.y });
            else if (s.pedTargets != null) { foreach (var p in s.pedTargets) if (!p.dead) targetBuf.Add(new Target { x = p.x, y = p.y }); }
            else if (s.carTargets != null) { foreach (var c in s.carTargets) if (!c.dead) targetBuf.Add(new Target { x = c.x, y = c.y }); }
            return targetBuf;
        }
    }
}
