// Wave City - optional Universal Render Pipeline polish (post-processing, shadow range).
// Done through reflection so the project also compiles and runs without URP.
using System;
using System.Reflection;
using UnityEngine;
using UnityEngine.Rendering;

namespace WaveCity
{
    public static class Urp
    {
        static Type T(string name)
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies()) { var t = asm.GetType(name, false); if (t != null) return t; }
            return null;
        }

        static object Conv(object value, Type t)
        {
            if (value == null || t.IsInstanceOfType(value)) return value;
            return t.IsEnum ? Enum.ToObject(t, value) : Convert.ChangeType(value, t);
        }

        static void SetParam(object comp, string field, object value)
        {
            var f = comp.GetType().GetField(field, BindingFlags.Public | BindingFlags.Instance); if (f == null) return;
            var p = f.GetValue(comp); if (p == null) return;
            var vp = p.GetType().GetProperty("value"); var op = p.GetType().GetProperty("overrideState");
            if (vp == null) return;
            var vt = vp.PropertyType;
            vp.SetValue(p, Conv(value, vt), null);
            if (op != null) op.SetValue(p, true, null);
        }

        static void SetProp(object o, string name, object value)
        {
            var p = o.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) p.SetValue(o, Conv(value, p.PropertyType), null);
        }

        public static void Apply(Camera cam, Transform root, bool lowSpec)
        {
            var rp = GraphicsSettings.currentRenderPipeline;
            if (rp == null) { QualitySettings.shadowDistance = lowSpec ? 60 : 120; return; }
            try
            {
                SetProp(rp, "shadowDistance", lowSpec ? 60f : 120f);
                if (lowSpec) SetProp(rp, "renderScale", .8f);
                var camData = T("UnityEngine.Rendering.Universal.UniversalAdditionalCameraData");
                if (camData != null)
                {
                    var cd = cam.GetComponent(camData); if (cd == null) cd = cam.gameObject.AddComponent(camData);
                    SetProp(cd, "renderPostProcessing", true);
                    if (!lowSpec) SetProp(cd, "antialiasing", 1); // FXAA
                }
                Type volume = T("UnityEngine.Rendering.Volume"), profile = T("UnityEngine.Rendering.VolumeProfile");
                if (volume == null || profile == null) return;
                var go = new GameObject("PostFx"); go.transform.SetParent(root, false);
                var v = go.AddComponent(volume); SetProp(v, "isGlobal", true);
                var prof = ScriptableObject.CreateInstance(profile);
                var add = profile.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                Action<string, Action<object>> fx = (typeName, setup) =>
                {
                    var t = T("UnityEngine.Rendering.Universal." + typeName); if (t == null || add == null) return;
                    var c = add.Invoke(prof, new object[] { t, false }); if (c != null) setup(c);
                };
                fx("Tonemapping", c => SetParam(c, "mode", 2)); // ACES
                fx("Bloom", c => { SetParam(c, "threshold", 1.05f); SetParam(c, "intensity", .45f); SetParam(c, "scatter", .6f); });
                fx("ColorAdjustments", c => { SetParam(c, "postExposure", .15f); SetParam(c, "contrast", 8f); SetParam(c, "saturation", 6f); });
                fx("Vignette", c => SetParam(c, "intensity", .22f));
                SetProp(v, "sharedProfile", prof);
            }
            catch (Exception e) { Debug.LogWarning("Wave City: URP polish skipped: " + e.Message); }
        }
    }
}
