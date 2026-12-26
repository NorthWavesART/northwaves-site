// Wave City - static world data (tile map, road graph, buildings, locations).
// Loaded from Resources/Data/city.txt, which is written by Blender/build_assets.py
// together with the city model, so the collision map always matches the geometry.
// Units are "sim pixels" (1 px = 0.1 m); x grows east, y grows south.
using System;
using System.Collections.Generic;
using System.Globalization;

namespace WaveCity.Sim
{
    public struct V2
    {
        public float x, y;
        public V2(float x, float y) { this.x = x; this.y = y; }
    }

    public sealed class Spot { public float x, y, a; public Car car; }

    public sealed class Block
    {
        public int i, j, x0, x1, y0, y1;
        public float cx, cy;
        public string dk, type, special;
        public bool active;
        public readonly List<Spot> spots = new List<Spot>();
    }

    public sealed class Bld { public float x, y, w, h; public int fl; public string dk, label; }
    public struct TreeD { public float x, y, r; }
    public struct FixedPickup { public string kind; public float x, y; public int idx; }
    public struct LampD { public float x, y, h; }
    public struct SignalD { public float x, y, a, h; public int i, j, d; }

    public sealed class World
    {
        public const int T = 48;
        public const byte WATER = 0, SAND = 1, GRASS = 2, ROAD = 3, WALK = 4, BLDG = 5, PARK = 6, LOT = 7, PLAZA = 8;
        public static readonly int[] DX = { 1, 0, -1, 0 };
        public static readonly int[] DY = { 0, 1, 0, -1 };

        public int MW, MH, NV, NH;
        public byte[] map;
        public int[] vx, hy;
        public readonly List<Block> blocks = new List<Block>();
        public readonly List<Bld> buildings = new List<Bld>();
        public readonly List<TreeD> trees = new List<TreeD>();
        public readonly List<FixedPickup> fixedPickups = new List<FixedPickup>();
        public readonly List<LampD> lamps = new List<LampD>();
        public readonly List<SignalD> signals = new List<SignalD>();
        public readonly Dictionary<string, V2> L = new Dictionary<string, V2>();

        public byte TileAt(int tx, int ty) { return (tx < 0 || ty < 0 || tx >= MW || ty >= MH) ? WATER : map[ty * MW + tx]; }
        public byte TileAtP(float x, float y) { return TileAt((int)MathF.Floor(x / T), (int)MathF.Floor(y / T)); }
        public static bool Solid(byte t) { return t == BLDG || t == WATER; }
        public static bool PedOK(byte t) { return t == WALK || t == PARK || t == PLAZA || t == LOT || t == GRASS || t == SAND; }
        public static bool Raised(byte t) { return t != ROAD && t != SAND && t != WATER; }
        /// <summary>Ground height in sim px (kerbs are 1.6 px = 16 cm).</summary>
        public float GroundH(float x, float y) { return Raised(TileAtP(x, y)) ? 1.6f : 0f; }

        public float Icx(int i) { return (vx[i] + 1) * T; }
        public float Icy(int j) { return (hy[j] + 1) * T; }
        public bool HasNb(int i, int j, int d) { int ni = i + DX[d], nj = j + DY[d]; return ni >= 0 && ni < NV && nj >= 0 && nj < NH; }
        public V2 LanePt(int i, int j, int d, int s)
        {
            int dx = DX[d], dy = DY[d];
            return new V2(Icx(i) + s * dx * (T + 10) - dy * T / 2f, Icy(j) + s * dy * (T + 10) + dx * T / 2f);
        }
        public V2 EntryPt(int i, int j, int d) { return LanePt(i, j, d, -1); }
        public V2 ExitPt(int i, int j, int d) { return LanePt(i, j, d, 1); }

        public void NearestNode(float x, float y, out int bi, out int bj)
        {
            bi = 0; bj = 0; float bd = 1e18f;
            for (int i = 0; i < NV; i++) { float d = MathF.Abs(Icx(i) - x); if (d < bd) { bd = d; bi = i; } }
            bd = 1e18f;
            for (int j = 0; j < NH; j++) { float d = MathF.Abs(Icy(j) - y); if (d < bd) { bd = d; bj = j; } }
        }

        public string DistrictKey(float x, float y)
        {
            float u = (x / T - 9) / (MW - 20), v = (y / T - 9) / (MH - 20);
            if (u < 0 || v < 0 || u > 1 || v > 1) return "coast";
            if (MathF.Abs(u - .5f) < .2f && MathF.Abs(v - .5f) < .2f) return "neon";
            if (v < .5f) return u > .5f ? "harbor" : "pine";
            return u > .5f ? "foundry" : "tide";
        }

        public static string DistrictName(string k)
        {
            switch (k)
            {
                case "neon": return "Neon Heights";
                case "harbor": return "Old Harbor";
                case "pine": return "Pinewater";
                case "tide": return "Tideline";
                case "foundry": return "Foundry Row";
                default: return "Wave Coast";
            }
        }

        static float F(string s) { return float.Parse(s, CultureInfo.InvariantCulture); }
        static int I(string s) { return int.Parse(s, CultureInfo.InvariantCulture); }

        public static World Parse(string text)
        {
            var w = new World();
            var lines = text.Replace("\r", "").Split('\n');
            int row = -1;
            for (int n = 0; n < lines.Length; n++)
            {
                string line = lines[n].Trim();
                if (line.Length == 0 || line[0] == '#') continue;
                if (row >= 0 && row < w.MH)
                {
                    if (line.Length < w.MW) throw new FormatException("city.txt: short map row " + row);
                    for (int x = 0; x < w.MW; x++) w.map[row * w.MW + x] = (byte)(line[x] - '0');
                    row++;
                    continue;
                }
                var p = line.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                switch (p[0])
                {
                    case "WAVECITY": case "T": break;
                    case "MAP": w.MW = I(p[1]); w.MH = I(p[2]); w.map = new byte[w.MW * w.MH]; row = 0; break;
                    case "VX": w.NV = I(p[1]); w.vx = new int[w.NV]; for (int k = 0; k < w.NV; k++) w.vx[k] = I(p[2 + k]); break;
                    case "HY": w.NH = I(p[1]); w.hy = new int[w.NH]; for (int k = 0; k < w.NH; k++) w.hy[k] = I(p[2 + k]); break;
                    case "BLOCK":
                        w.blocks.Add(new Block { i = I(p[1]), j = I(p[2]), x0 = I(p[3]), x1 = I(p[4]), y0 = I(p[5]), y1 = I(p[6]), cx = F(p[7]), cy = F(p[8]), dk = p[9], type = p[10], special = p[11] == "-" ? null : p[11] });
                        break;
                    case "SPOT": w.blocks[I(p[1])].spots.Add(new Spot { x = F(p[2]), y = F(p[3]), a = F(p[4]) }); break;
                    case "BLD": w.buildings.Add(new Bld { x = F(p[1]), y = F(p[2]), w = F(p[3]), h = F(p[4]), fl = I(p[5]), dk = p[6], label = p[7] == "-" ? null : p[7] }); break;
                    case "TREE": w.trees.Add(new TreeD { x = F(p[1]), y = F(p[2]), r = F(p[3]) }); break;
                    case "LOC": w.L[p[1]] = new V2(F(p[2]), F(p[3])); break;
                    case "FIXED": w.fixedPickups.Add(new FixedPickup { kind = p[1], x = F(p[2]), y = F(p[3]), idx = I(p[4]) }); break;
                    case "LAMP": w.lamps.Add(new LampD { x = F(p[1]), y = F(p[2]), h = F(p[3]) }); break;
                    case "SIGNAL": w.signals.Add(new SignalD { x = F(p[1]), y = F(p[2]), a = F(p[3]), i = I(p[4]), j = I(p[5]), d = I(p[6]), h = p.Length > 7 ? F(p[7]) : 5.2f }); break;
                }
            }
            if (w.map == null || w.vx == null || w.hy == null) throw new FormatException("city.txt: missing MAP/VX/HY");
            foreach (var k in new[] { "safe", "hospital", "police", "gun1", "gun2", "spray1", "spray2", "bank", "garage", "static", "tide", "gang", "safeM" })
                if (!w.L.ContainsKey(k)) throw new FormatException("city.txt: missing LOC " + k);
            if (!w.L.ContainsKey("clubM"))
            {   // first story marker: a walkable spot beside Club Tide, where a new game begins
                var c = w.L["tide"]; var best = c;
                foreach (var o in new[] { new V2(110, 0), new V2(-110, 0), new V2(0, 110), new V2(0, -110), new V2(60, 0), new V2(0, 60) })
                    if (!Solid(w.TileAtP(c.x + o.x, c.y + o.y))) { best = new V2(c.x + o.x, c.y + o.y); break; }
                w.L["clubM"] = best;
            }
            return w;
        }
    }
}
