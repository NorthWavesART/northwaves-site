// Wave City - realistic people. Skinned characters (Microsoft Rocketbox, MIT licence, converted in
// Blender by Blender/wc_people.py) driven by motion capture baked to model-space bone rotations.
using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using WaveCity.Sim;

namespace WaveCity
{
    public sealed class PersonDef { public string name, role; public bool female; public float pelvisH; public Quaternion[] restInv; }

    public sealed class Clip
    {
        public string name; public int frames; public float fps, stride;
        public Vector3[] pelvis;          // x, height ratio, z per frame (holder space)
        public Quaternion[] rot;          // frames * body bones, holder space
        public Quaternion[] fingers;
        public float Length { get { return frames / fps; } }
    }

    /// <summary>Loads people.txt and people_anim.bytes.</summary>
    public static class PeopleLib
    {
        public static string[] Body = new string[0], Fingers = new string[0];
        public static readonly Dictionary<string, PersonDef> Defs = new Dictionary<string, PersonDef>();
        public static readonly Dictionary<string, Clip> Clips = new Dictionary<string, Clip>();
        static readonly Dictionary<string, List<string>> roles = new Dictionary<string, List<string>>();

        /// <summary>Blender model space (x right, y forward, z up) to holder space (x right, y up, z forward).</summary>
        public static Quaternion FromBlender(float w, float x, float y, float z) { return new Quaternion(-x, -z, -y, w); }

        public static void Load()
        {
            Defs.Clear(); Clips.Clear(); roles.Clear();
            var ta = Resources.Load<TextAsset>("Data/people"); var an = Resources.Load<TextAsset>("Data/people_anim");
            if (ta == null || an == null) { Debug.LogError("Wave City: people data is missing (Resources/Data/people*)."); return; }
            ParseTable(ta.text); ParseClips(an.bytes);
        }

        public static void ParseTable(string text)
        {
            PersonDef d = null;
            foreach (var raw in text.Replace("\r", "").Split('\n'))
            {
                if (raw.StartsWith("BODY ")) Body = raw.Substring(5).Split('|');
                else if (raw.StartsWith("FINGERS ")) Fingers = raw.Substring(8).Split('|');
                else if (raw.StartsWith("NPC "))
                {
                    var p = raw.Split(' ');
                    d = new PersonDef { name = p[1], role = p[2], female = p[3] == "f", pelvisH = float.Parse(p[4], CultureInfo.InvariantCulture) };
                    Defs[d.name] = d; List<string> l; if (!roles.TryGetValue(d.role, out l)) roles[d.role] = l = new List<string>(); l.Add(d.name);
                }
                else if (raw.StartsWith("REST ") && d != null)
                {
                    var p = raw.Split(' '); d.restInv = new Quaternion[(p.Length - 1) / 4];
                    for (int i = 0; i < d.restInv.Length; i++)
                    {
                        float w = F(p[1 + i * 4]), x = F(p[2 + i * 4]), y = F(p[3 + i * 4]), z = F(p[4 + i * 4]);
                        d.restInv[i] = Quaternion.Inverse(FromBlender(w, x, y, z));
                    }
                }
            }
        }
        static float F(string s) { return float.Parse(s, CultureInfo.InvariantCulture); }

        public static void ParseClips(byte[] b)
        {
            int o = 4, n = BitConverter.ToInt32(b, o), bones = BitConverter.ToInt32(b, o + 4); o += 8;
            for (int c = 0; c < n; c++)
            {
                int l = BitConverter.ToInt32(b, o); o += 4;
                var k = new Clip { name = System.Text.Encoding.ASCII.GetString(b, o, l) }; o += l;
                k.frames = BitConverter.ToInt32(b, o); k.fps = BitConverter.ToSingle(b, o + 4); k.stride = BitConverter.ToSingle(b, o + 8); o += 12;
                k.pelvis = new Vector3[k.frames]; k.rot = new Quaternion[k.frames * bones]; k.fingers = new Quaternion[Fingers.Length];
                for (int f = 0; f < k.frames; f++)
                {
                    k.pelvis[f] = new Vector3(BitConverter.ToSingle(b, o), BitConverter.ToSingle(b, o + 8), BitConverter.ToSingle(b, o + 4)); o += 12;
                    for (int i = 0; i < bones; i++) k.rot[f * bones + i] = Q(b, ref o);
                }
                for (int i = 0; i < k.fingers.Length; i++) k.fingers[i] = Q(b, ref o);
                Clips[k.name] = k;
            }
        }
        static Quaternion Q(byte[] b, ref int o)
        {
            float w = BitConverter.ToInt16(b, o) / 32767f, x = BitConverter.ToInt16(b, o + 2) / 32767f, y = BitConverter.ToInt16(b, o + 4) / 32767f, z = BitConverter.ToInt16(b, o + 6) / 32767f; o += 8;
            return FromBlender(w, x, y, z);
        }

        /// <summary>Which character a person gets: stable per id, so nobody changes body when re-entering view.</summary>
        public static string For(int id, string role)
        {
            List<string> l; if (!roles.TryGetValue(role, out l) || l.Count == 0) return "hero";
            uint h = (uint)id * 2654435761u; return l[(int)((h >> 8) % (uint)l.Count)];
        }
    }

    /// <summary>One visible person: the skinned model, its animation state and the gun in the hand.</summary>
    public sealed class PedView
    {
        public readonly GameObject go; public readonly string model;
        readonly Transform tr; readonly PersonDef def; readonly SkinnedMeshRenderer skin;
        readonly Transform[] bones; readonly Quaternion[] rest, pose; // rest: bone rotation in holder space as imported
        readonly Clip idle, walk, run, fast;
        readonly GameObject[] guns = new GameObject[4];
        static readonly string[] GUN_MODELS = { null, "wpn_pistol", "wpn_smg", "wpn_shotgun" };
        readonly int iUaL, iFaL, iHaL, iUaR, iFaR, iHaR; readonly Vector3 armDirL, armDirR;
        float speed, fall, gy, phase, idleT, aim, punch; Vector3 last; bool init;

        public PedView(Transform parent, string name)
        {
            model = name; go = ModelLib.Spawn("npc_" + name, parent); tr = go.transform;
            foreach (var a in go.GetComponentsInChildren<Animator>(true)) UnityEngine.Object.Destroy(a);
            foreach (var a in go.GetComponentsInChildren<Animation>(true)) UnityEngine.Object.Destroy(a);
            skin = go.GetComponentInChildren<SkinnedMeshRenderer>(true);
            if (!PeopleLib.Defs.TryGetValue(name, out def)) def = new PersonDef { name = name, pelvisH = .92f, restInv = new Quaternion[0] };
            string s = def.female ? "f" : "m";
            PeopleLib.Clips.TryGetValue(s + "_idle", out idle); PeopleLib.Clips.TryGetValue(s + "_run", out run); PeopleLib.Clips.TryGetValue(s + "_fast", out fast);
            if (name != "hero" || !PeopleLib.Clips.TryGetValue("hero_walk", out walk)) PeopleLib.Clips.TryGetValue(s + "_walk", out walk);
            int n = PeopleLib.Body.Length; bones = new Transform[n]; rest = new Quaternion[n]; pose = new Quaternion[n];
            var inv = Quaternion.Inverse(tr.rotation); int missing = 0;
            for (int i = 0; i < n; i++)
            {
                bones[i] = ModelLib.Find(tr, PeopleLib.Body[i]);
                if (bones[i] == null) missing++; else rest[i] = inv * bones[i].rotation;
            }
            if (missing > 0 || skin == null) Debug.LogWarning("Wave City: npc_" + name + " imported without " + (skin == null ? "a skinned mesh" : missing + " bones") + ". Run Wave City > Set up project.");
            iUaL = Ix("L UpperArm"); iFaL = Ix("L Forearm"); iHaL = Ix("L Hand"); iUaR = Ix("R UpperArm"); iFaR = Ix("R Forearm"); iHaR = Ix("R Hand");
            armDirL = Dir(iUaL, iHaL, Vector3.left); armDirR = Dir(iUaR, iHaR, Vector3.right);
            if (idle != null && def.restInv.Length >= n + PeopleLib.Fingers.Length)
            {   // relaxed fingers: posed once, then carried by the hands
                var ft = new Transform[PeopleLib.Fingers.Length]; var fr = new Quaternion[ft.Length];
                for (int i = 0; i < ft.Length; i++) { ft[i] = ModelLib.Find(tr, PeopleLib.Fingers[i]); if (ft[i] != null) fr[i] = inv * ft[i].rotation; }
                for (int i = 0; i < n; i++) if (bones[i] != null) bones[i].rotation = tr.rotation * (idle.rot[i] * def.restInv[i]) * rest[i];
                for (int i = 0; i < ft.Length; i++) if (ft[i] != null) ft[i].rotation = tr.rotation * (idle.fingers[i] * def.restInv[n + i]) * fr[i];
            }
        }

        static int Ix(string b) { return Array.IndexOf(PeopleLib.Body, "Bip01 " + b); }
        Vector3 Dir(int a, int b, Vector3 dflt)
        {
            if (a < 0 || b < 0 || bones[a] == null || bones[b] == null) return dflt;
            return (Quaternion.Inverse(tr.rotation) * (bones[b].position - bones[a].position)).normalized;
        }

        /// <summary>Called when the view is taken from the pool for another person.</summary>
        public void Assign(int id) { init = false; fall = 0; aim = 0; punch = 0; idleT = (id * 37 % 100) * .1f; phase = (id * 61 % 100) * .01f; }

        void Gun(int n)
        {
            for (int i = 1; i < 4; i++)
            {
                if (i != n) { if (guns[i] != null && guns[i].activeSelf) guns[i].SetActive(false); continue; }
                if (guns[i] == null) guns[i] = ModelLib.Spawn(GUN_MODELS[i], tr, null, false);
                if (!guns[i].activeSelf) guns[i].SetActive(true);
            }
        }

        /// <summary>Adds a clip's pose with weight w relative to what is already in pose (progressive blend).</summary>
        void Mix(Clip c, float t01, float w, ref Vector3 pel)
        {
            if (c == null || w <= 0) return;
            float f = Mathf.Repeat(t01, 1) * c.frames; int a = Mathf.Min((int)f, c.frames - 1), b = (a + 1) % c.frames; float k = f - a; int n = bones.Length;
            for (int i = 0; i < n; i++)
            {
                var q = Quaternion.Slerp(c.rot[a * n + i], c.rot[b * n + i], k);
                pose[i] = w >= 1 ? q : Quaternion.Slerp(pose[i], q, w);
            }
            var p = Vector3.Lerp(c.pelvis[a], c.pelvis[b], k); pel = w >= 1 ? p : Vector3.Lerp(pel, p, w);
        }

        public void Sync(float x, float y, float a, bool dead, int gun, bool aiming, float punchT, World w, float dt)
        {
            var pos = Geo.Pos(x, y); float tg = w.GroundH(x, y) * Geo.S;
            gy = init ? Mathf.Lerp(gy, tg, Mathf.Min(1, dt * 14)) : tg;
            float sp = init && dt > 0 ? Mathf.Min(12, (pos - last).magnitude / dt) : 0;
            speed = init ? Mathf.Lerp(speed, sp, Mathf.Min(1, dt * 9)) : 0; last = pos; init = true;
            fall = Mathf.MoveTowards(fall, dead ? 1 : 0, dt * 2.6f);
            float drop = fall * fall;                                                  // accelerates like a real fall
            tr.position = pos + Vector3.up * (gy + .10f * drop);
            tr.rotation = Geo.Rot(a) * Quaternion.Euler(-88f * drop, 0, 0);
            bool armed = gun > 0 && !dead;
            aim = Mathf.MoveTowards(aim, armed && aiming ? 1 : 0, dt * 7); punch = Mathf.MoveTowards(punch, punchT > 0 && !dead ? 1 : 0, dt * 12);
            Gun(armed ? gun : 0);

            float ww = Mathf.Clamp01((speed - .15f) / .9f), rw = Mathf.Clamp01((speed - 2.1f) / 1.3f), fw = Mathf.Clamp01((speed - 4.6f) / 1.6f);
            float stride = Mathf.Lerp(walk != null ? walk.stride : 1.3f, run != null ? run.stride : 2.1f, rw);
            if (fast != null) stride = Mathf.Lerp(stride, fast.stride, fw);
            if (!dead) { phase = Mathf.Repeat(phase + Mathf.Min(2.7f, speed / Mathf.Max(.5f, stride)) * dt, 1); idleT += dt; }
            if (idle == null || def.restInv.Length < bones.Length) return;
            if (skin != null && !skin.isVisible && !armed) return;                      // off screen: keep the clock, skip the bones

            Vector3 pel = Vector3.up;
            Mix(idle, idleT / idle.Length, 1, ref pel); Mix(walk, phase, ww, ref pel); Mix(run, phase, rw * ww, ref pel); Mix(fast, phase, fw * rw, ref pel);
            for (int i = 0; i < pose.Length; i++) pose[i] = pose[i] * def.restInv[i];     // now rotations away from the rest pose
            if (aim > 0 || punch > 0)
            {
                // straight arm to the front, thumb up; the left hand supports the gun
                var r = Quaternion.AngleAxis(-65, Vector3.forward) * Quaternion.FromToRotation(armDirR, Vector3.forward);
                float k = Mathf.SmoothStep(0, 1, Mathf.Max(aim, punch));
                Arm(iUaR, iFaR, iHaR, r, k);
                if (aim > 0)
                {
                    var to = new Vector3(gun >= 2 ? .42f : .52f, -.02f, 1).normalized;
                    Arm(iUaL, iFaL, iHaL, Quaternion.AngleAxis(65, to) * Quaternion.FromToRotation(armDirL, to), Mathf.SmoothStep(0, 1, aim));
                }
            }
            if (fall > 0)
            {   // arms fly out while falling
                pose[iUaL] = Quaternion.Slerp(pose[iUaL], Quaternion.identity, fall); pose[iUaR] = Quaternion.Slerp(pose[iUaR], Quaternion.identity, fall);
                pose[iFaL] = Quaternion.Slerp(pose[iFaL], Quaternion.identity, fall); pose[iFaR] = Quaternion.Slerp(pose[iFaR], Quaternion.identity, fall);
            }
            var hr = tr.rotation;
            for (int i = 0; i < bones.Length; i++) if (bones[i] != null) bones[i].rotation = hr * pose[i] * rest[i];
            if (bones[0] != null) bones[0].position = tr.TransformPoint(new Vector3(pel.x, pel.y * def.pelvisH, pel.z));
            if (armed && guns[gun] != null && bones[iHaR] != null)
            {
                var aimRot = Quaternion.AngleAxis(-65, Vector3.forward) * Quaternion.FromToRotation(armDirR, Vector3.forward);
                var g = guns[gun].transform;
                g.position = bones[iHaR].position + hr * (pose[iHaR] * armDirR) * .085f;
                g.rotation = hr * pose[iHaR] * Quaternion.Inverse(aimRot);
            }
        }

        void Arm(int ua, int fa, int ha, Quaternion q, float k)
        {
            pose[ua] = Quaternion.Slerp(pose[ua], q, k); pose[fa] = Quaternion.Slerp(pose[fa], q, k); pose[ha] = Quaternion.Slerp(pose[ha], q, k);
        }
    }
}
