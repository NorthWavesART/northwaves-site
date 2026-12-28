// Wave City - loading of the Blender-made models, textures and the material table.
// All materials are built here from Resources/Data/materials.txt by material NAME, so the
// look does not depend on how the FBX importer converted the Blender materials.
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using UnityEngine.Rendering;

namespace WaveCity
{
    /// <summary>Conversions between sim space (px, y south) and Unity space (metres, z north).</summary>
    public static class Geo
    {
        public const float S = 0.1f;
        public static Vector3 Pos(float x, float y, float h = 0) { return new Vector3(x * S, h * S, -y * S); }
        public static Vector3 Dir(float a) { return new Vector3(Mathf.Cos(a), 0, -Mathf.Sin(a)); }
        public static Quaternion Rot(float a) { return Quaternion.LookRotation(Dir(a), Vector3.up); }
        public static Color Col(int rgb, float a = 1) { return new Color(((rgb >> 16) & 255) / 255f, ((rgb >> 8) & 255) / 255f, (rgb & 255) / 255f, a); }
    }

    public sealed class MatDef
    {
        public string name, albedoTex, emissionTex, normalTex;
        public Color color, emission;
        public float metallic, smoothness;
        public bool transparent, tint, night, emissive, unlit, cutout;
    }

    public static class MaterialLib
    {
        public static readonly Dictionary<string, MatDef> Defs = new Dictionary<string, MatDef>();
        static readonly Dictionary<string, Material> cache = new Dictionary<string, Material>();
        static readonly List<KeyValuePair<Material, Color>> nightMats = new List<KeyValuePair<Material, Color>>();
        static readonly Dictionary<string, Texture2D> texCache = new Dictionary<string, Texture2D>();
        static float lastNight = -1;
        static bool urp;

        public static bool IsUrp { get { return urp; } }

        public static void Load()
        {
            Defs.Clear(); cache.Clear(); nightMats.Clear(); texCache.Clear(); lastNight = -1;
            urp = GraphicsSettings.currentRenderPipeline != null && Shader.Find("Universal Render Pipeline/Lit") != null;
            var ta = Resources.Load<TextAsset>("Data/materials");
            if (ta == null) { Debug.LogError("Wave City: Resources/Data/materials.txt is missing."); return; }
            var people = Resources.Load<TextAsset>("Data/people_materials");
            foreach (var raw in (ta.text + "\n" + (people != null ? people.text : "")).Replace("\r", "").Split('\n'))
            {
                string line = raw.Trim();
                if (line.Length == 0 || line[0] == '#') continue;
                var p = line.Split('|');
                if (p.Length < 8) continue;
                var d = new MatDef { name = p[0].Trim() };
                var c = Floats(p[1]); d.color = new Color(c[0], c[1], c[2], c.Length > 3 ? c[3] : 1);
                d.metallic = F(p[2]); d.smoothness = F(p[3]);
                var e = Floats(p[4]); d.emission = new Color(e[0], e[1], e[2], 1);
                d.albedoTex = Dash(p[5]); d.emissionTex = Dash(p[6]);
                foreach (var f in p[7].Split(','))
                    switch (f.Trim()) { case "transparent": d.transparent = true; break; case "cutout": d.cutout = true; break; case "tint": d.tint = true; break; case "night": d.night = true; break; case "emissive": d.emissive = true; break; case "unlit": d.unlit = true; break; }
                if (p.Length > 8) d.normalTex = Dash(p[8]);
                Defs[d.name] = d;
            }
        }

        static float F(string s) { float v; return float.TryParse(s.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out v) ? v : 0; }
        static float[] Floats(string s) { var q = s.Split(','); var r = new float[Mathf.Max(3, q.Length)]; for (int i = 0; i < q.Length; i++) r[i] = F(q[i]); return r; }
        static string Dash(string s) { s = s.Trim(); return s == "-" || s.Length == 0 ? null : s; }

        public static Texture2D Tex(string name)
        {
            if (name == null) return null;
            Texture2D t;
            if (texCache.TryGetValue(name, out t)) return t;
            t = Resources.Load<Texture2D>("Textures/" + name);
            if (t != null) t.anisoLevel = 8; else Debug.LogWarning("Wave City: texture not found: " + name);
            texCache[name] = t; return t;
        }

        /// <summary>Strips importer / Blender suffixes: "paint (Instance)", "paint.001".</summary>
        public static string CleanName(string n)
        {
            int i = n.IndexOf(" (");
            if (i > 0) n = n.Substring(0, i);
            if (n.Length > 4 && n[n.Length - 4] == '.' && char.IsDigit(n[n.Length - 1]) && char.IsDigit(n[n.Length - 2]) && char.IsDigit(n[n.Length - 3])) n = n.Substring(0, n.Length - 4);
            return n;
        }

        public static Material Get(string name)
        {
            name = CleanName(name);
            Material m;
            if (cache.TryGetValue(name, out m)) return m;
            MatDef d;
            if (!Defs.TryGetValue(name, out d)) { d = new MatDef { name = name, color = new Color(.6f, .6f, .6f, 1), smoothness = .3f }; Debug.LogWarning("Wave City: material not in table: " + name); }
            m = Build(d, d.color);
            cache[name] = m; return m;
        }

        /// <summary>A copy of a table material with another base colour (car paint, shirts...). Cached per colour.</summary>
        public static Material Tinted(string name, int rgb)
        {
            string key = name + "#" + rgb;
            Material m;
            if (cache.TryGetValue(key, out m)) return m;
            MatDef d;
            if (!Defs.TryGetValue(name, out d)) d = new MatDef { name = name, smoothness = .4f };
            m = Build(d, Geo.Col(rgb, d.color.a > 0 ? d.color.a : 1));
            cache[key] = m; return m;
        }

        /// <summary>An always-glowing (or dark) variant of a table material, used for signal lamps and light bars.</summary>
        public static Material Lamp(string name, bool on)
        {
            string key = name + (on ? "@on" : "@off");
            Material m;
            if (cache.TryGetValue(key, out m)) return m;
            MatDef d;
            if (!Defs.TryGetValue(name, out d)) d = new MatDef { name = name, color = Color.white };
            var c = d.emission.maxColorComponent > 0.001f ? d.emission : d.color; c.a = 1;
            var v = new MatDef { name = key, metallic = 0, smoothness = .5f, color = on ? c : c * .12f, emission = on ? c * 2.2f : Color.black, emissive = on };
            v.color.a = 1;
            m = Build(v, v.color);
            cache[key] = m; return m;
        }

        static Material Template(string kind)
        {
            // Saved by the editor setup so that the shader variants (emission, transparency) survive a player build.
            return Resources.Load<Material>("WCMat/" + kind);
        }

        public static string KindOf(bool unlit, bool transparent, bool emission)
        {
            return unlit ? "unlit" : (transparent ? "transparent" : "opaque") + (emission ? "_emissive" : "");
        }

        /// <summary>Creates a blank material of one of the template kinds. Also used by the editor to bake the templates.</summary>
        public static Material MakeBase(string kind)
        {
            bool u = GraphicsSettings.currentRenderPipeline != null && Shader.Find("Universal Render Pipeline/Lit") != null;
            Shader sh;
            if (kind == "unlit") sh = (u ? Shader.Find("Universal Render Pipeline/Unlit") : null) ?? Shader.Find("Unlit/Color") ?? Shader.Find("Sprites/Default");
            else sh = (u ? Shader.Find("Universal Render Pipeline/Lit") : null) ?? Shader.Find("Standard") ?? Shader.Find("Sprites/Default");
            var m = new Material(sh) { name = "WC_" + kind };
            if (kind.StartsWith("transparent"))
            {
                m.SetOverrideTag("RenderType", "Transparent");
                if (m.HasProperty("_Surface")) m.SetFloat("_Surface", 1);
                if (m.HasProperty("_Blend")) m.SetFloat("_Blend", 0);
                if (m.HasProperty("_Mode")) m.SetFloat("_Mode", 3);
                if (m.HasProperty("_SrcBlend")) m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                if (m.HasProperty("_DstBlend")) m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                if (m.HasProperty("_ZWrite")) m.SetFloat("_ZWrite", 0);
                m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.EnableKeyword("_ALPHABLEND_ON");
                m.renderQueue = (int)RenderQueue.Transparent;
            }
            if (kind == "cutout")
            {   // hair cards, lashes: alpha tested. The meshes already hold both sides, so back faces stay culled
                m.SetOverrideTag("RenderType", "TransparentCutout");
                if (m.HasProperty("_AlphaClip")) m.SetFloat("_AlphaClip", 1);
                if (m.HasProperty("_Mode")) m.SetFloat("_Mode", 1);
                if (m.HasProperty("_Cutoff")) m.SetFloat("_Cutoff", .35f);
                m.EnableKeyword("_ALPHATEST_ON"); m.renderQueue = (int)RenderQueue.AlphaTest;
            }
            if (kind == "opaque_normal") m.EnableKeyword("_NORMALMAP");
            if (kind.EndsWith("_emissive"))
            {
                m.EnableKeyword("_EMISSION");
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", Color.white);
            }
            return m;
        }

        static Material Build(MatDef d, Color col)
        {
            bool em = d.night || d.emissive || d.emissionTex != null || d.emission.maxColorComponent > 0.001f;
            string kind = d.cutout ? "cutout" : d.normalTex != null ? "opaque_normal" : KindOf(d.unlit, d.transparent, em);
            var tpl = Template(kind);
            var m = tpl != null ? new Material(tpl) : MakeBase(kind);
            m.name = d.name;
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", col);
            if (m.HasProperty("_Color")) m.SetColor("_Color", col);
            var at = Tex(d.albedoTex);
            if (at != null) { if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", at); if (m.HasProperty("_MainTex")) m.SetTexture("_MainTex", at); }
            var nt = Tex(d.normalTex);
            if (nt != null && m.HasProperty("_BumpMap")) { m.SetTexture("_BumpMap", nt); m.EnableKeyword("_NORMALMAP"); }
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", d.metallic);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", d.smoothness);
            if (m.HasProperty("_Glossiness")) m.SetFloat("_Glossiness", d.smoothness);
            if (em && m.HasProperty("_EmissionColor"))
            {
                var e = d.emission.maxColorComponent > 0.001f ? d.emission : Color.white;
                var et = Tex(d.emissionTex);
                if (et != null && m.HasProperty("_EmissionMap")) m.SetTexture("_EmissionMap", et);
                m.SetColor("_EmissionColor", d.night ? Color.black : e);
                if (d.night) nightMats.Add(new KeyValuePair<Material, Color>(m, e));
            }
            return m;
        }

        /// <summary>Fades window / lamp emission in and out with the time of day.</summary>
        public static void SetNight(float night)
        {
            if (Mathf.Abs(night - lastNight) < 0.01f) return;
            lastNight = night;
            foreach (var kv in nightMats) if (kv.Key != null) kv.Key.SetColor("_EmissionColor", kv.Value * night);
        }

        /// <summary>Simple unlit, vertex-coloured, alpha-blended material (particles, tracers, markers).</summary>
        public static Material Fx(bool additive = false)
        {
            string key = additive ? "@fxadd" : "@fx";
            Material m;
            if (cache.TryGetValue(key, out m)) return m;
            m = new Material(Shader.Find("Sprites/Default")) { name = key };
            if (additive) { m.SetInt("_SrcBlend", (int)BlendMode.SrcAlpha); m.SetInt("_DstBlend", (int)BlendMode.One); }
            cache[key] = m; return m;
        }
    }

    public static class ModelLib
    {
        static readonly Dictionary<string, GameObject> prefabs = new Dictionary<string, GameObject>();
        public delegate Material MatFn(string materialName);

        public static void Reset() { prefabs.Clear(); }

        static GameObject Prefab(string name)
        {
            GameObject p;
            if (prefabs.TryGetValue(name, out p)) return p;
            p = Resources.Load<GameObject>("Models/" + name);
            if (p == null) Debug.LogError("Wave City: model not found: Resources/Models/" + name);
            prefabs[name] = p; return p;
        }

        public static Transform Find(Transform t, string name)
        {
            if (t.name == name) return t;
            for (int i = 0; i < t.childCount; i++) { var r = Find(t.GetChild(i), name); if (r != null) return r; }
            return null;
        }

        /// <summary>
        /// Instantiates a model under a new holder object. The holder's local axes are the game's:
        /// +Z forward, +Y up, +X right, 1 unit = 1 m, whatever the importer did. The four marker
        /// empties (_mo, _mx, _my, _mz) exported from Blender tell us where Blender's origin and
        /// axes ended up, and the instance is rotated / scaled inside the holder to compensate.
        /// </summary>
        public static GameObject Spawn(string name, Transform parent, MatFn mats = null, bool shadows = true)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(parent, false);
            var prefab = Prefab(name);
            if (prefab == null) return holder;
            var inst = Object.Instantiate(prefab);
            inst.name = name + "_model";
            var it = inst.transform;
            Transform mo = Find(it, "_mo"), my = Find(it, "_my"), mz = Find(it, "_mz"), mx = Find(it, "_mx");
            if (mo != null && my != null && mz != null)
            {
                Vector3 o = mo.position, ey = my.position - o, ez = mz.position - o;
                float s = ey.magnitude;
                if (s > 1e-6f)
                {
                    var r = Quaternion.Inverse(Quaternion.LookRotation(ey, ez));
                    it.rotation = r * it.rotation;
                    it.position = r * (it.position - o) / s;
                    it.localScale = it.localScale / s;
                }
            }
            else Debug.LogWarning("Wave City: model " + name + " has no axis markers; using the import as is.");
            foreach (var m in new[] { mo, mx, my, mz }) if (m != null) Object.Destroy(m.gameObject);
            it.SetParent(holder.transform, false);
            foreach (var r in inst.GetComponentsInChildren<Renderer>(true))
            {
                var sm = r.sharedMaterials;
                for (int i = 0; i < sm.Length; i++)
                {
                    string mn = sm[i] != null ? MaterialLib.CleanName(sm[i].name) : "default";
                    Material rep = mats != null ? mats(mn) : null;
                    sm[i] = rep != null ? rep : MaterialLib.Get(mn);
                }
                r.sharedMaterials = sm;
                r.shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
            }
            return holder;
        }
    }

    /// <summary>
    /// A rigid part of a model (wheel, limb) animated in the holder's axes. The rest rotation is
    /// captured once; Set() applies a rotation expressed in model space on top of it.
    /// </summary>
    public sealed class Part3
    {
        public readonly Transform t; readonly Transform holder; readonly Quaternion rest;
        public Part3(Transform holder, string name)
        {
            this.holder = holder; t = ModelLib.Find(holder, name);
            if (t != null) rest = Quaternion.Inverse(holder.rotation) * t.rotation;
        }
        public bool Ok { get { return t != null; } }
        public void Set(Quaternion modelRot) { if (t != null) t.rotation = holder.rotation * modelRot * rest; }
        public void Show(bool on) { if (t != null && t.gameObject.activeSelf != on) t.gameObject.SetActive(on); }
        /// <summary>Position of the pivot in holder space (metres).</summary>
        public Vector3 LocalPos { get { return t != null ? holder.InverseTransformPoint(t.position) : Vector3.zero; } }
    }
}
