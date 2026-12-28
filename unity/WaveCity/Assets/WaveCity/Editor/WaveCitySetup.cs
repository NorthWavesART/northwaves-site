// Wave City - one-time project setup, run automatically when the project is first opened
// (and from the menu Wave City > Set up project). It makes sure a render pipeline asset is
// assigned, bakes the material templates that keep the needed shader variants in player
// builds, and creates the start scene.
using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace WaveCity.EditorTools
{
    public static class WaveCitySetup
    {
        const string Dir = "Assets/WaveCity", ScenePath = "Assets/WaveCity/Scenes/WaveCity.unity", MatDir = "Assets/WaveCity/Resources/WCMat", UrpPath = "Assets/WaveCity/Settings/WaveCity_URP.asset";

        [InitializeOnLoadMethod]
        static void Auto()
        {
            EditorApplication.delayCall += () =>
            {
                if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling) return;
                if (File.Exists(ScenePath) && File.Exists(MatDir + "/cutout.mat")) return;
                try { Run(); } catch (Exception e) { Debug.LogWarning("Wave City setup: " + e); }
            };
        }

        [MenuItem("Wave City/Set up project")]
        public static void Run()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear) PlayerSettings.colorSpace = ColorSpace.Linear;
            if (PlayerSettings.productName != "Wave City") { PlayerSettings.productName = "Wave City"; PlayerSettings.companyName = "NorthWaves"; }
            CheckModels();
            EnsurePipeline();
            BakeMaterials();
            EnsureScene();
            AssetDatabase.SaveAssets();
            Debug.Log("Wave City: project is set up. Open " + ScenePath + " and press Play.");
        }

        /// <summary>Re-imports any Blender export whose import settings would lose material or object names.</summary>
        static void CheckModels()
        {
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { WaveCityModelImport.ModelDir.TrimEnd('/') }))
            {
                var mi = AssetImporter.GetAtPath(AssetDatabase.GUIDToAssetPath(guid)) as ModelImporter;
                if (mi != null && WaveCityModelImport.Configure(mi, mi.assetPath)) mi.SaveAndReimport();
            }
        }

        static Type T(string name)
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies()) { var t = asm.GetType(name, false); if (t != null) return t; }
            return null;
        }

        static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            string parent = Path.GetDirectoryName(path).Replace('\\', '/'); EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }

        /// <summary>If the project has the URP package but no pipeline asset assigned, create and assign one.</summary>
        static void EnsurePipeline()
        {
            if (GraphicsSettings.defaultRenderPipeline != null) return;
            var urpAsset = T("UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset");
            if (urpAsset == null) { Debug.Log("Wave City: URP package not found, using the built-in render pipeline."); return; }
            EnsureFolder(Path.GetDirectoryName(UrpPath).Replace('\\', '/'));
            var asset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(UrpPath);
            if (asset == null)
            {
                object rendererData = null;
                var rtype = T("UnityEngine.Rendering.Universal.RendererType");
                var createRenderer = urpAsset.GetMethod("CreateRendererAsset", BindingFlags.NonPublic | BindingFlags.Static);
                if (createRenderer != null && rtype != null)
                    rendererData = createRenderer.Invoke(null, new object[] { UrpPath, Enum.Parse(rtype, "UniversalRenderer"), true, "Renderer" });
                var create = urpAsset.GetMethod("Create", BindingFlags.Public | BindingFlags.Static);
                if (create == null) return;
                asset = (RenderPipelineAsset)create.Invoke(null, new[] { rendererData });
                AssetDatabase.CreateAsset(asset, UrpPath);
                foreach (var kv in new[] { new object[] { "supportsHDR", true }, new object[] { "shadowDistance", 120f }, new object[] { "shadowCascadeCount", 3 }, new object[] { "msaaSampleCount", 4 } })
                {
                    var p = urpAsset.GetProperty((string)kv[0]); if (p != null && p.CanWrite) try { p.SetValue(asset, kv[1], null); } catch (Exception) { }
                }
                EditorUtility.SetDirty(asset);
            }
            GraphicsSettings.defaultRenderPipeline = asset;
            int cur = QualitySettings.GetQualityLevel();
            for (int i = 0; i < QualitySettings.names.Length; i++) { QualitySettings.SetQualityLevel(i, false); QualitySettings.renderPipeline = asset; }
            QualitySettings.SetQualityLevel(cur, false);
            Debug.Log("Wave City: created and assigned " + UrpPath);
        }

        [MenuItem("Wave City/Rebuild material templates")]
        public static void BakeMaterials()
        {
            EnsureFolder(MatDir);
            foreach (var kind in new[] { "opaque", "opaque_emissive", "transparent", "transparent_emissive", "unlit", "opaque_normal", "cutout" })
            {
                string path = MatDir + "/" + kind + ".mat";
                var m = MaterialLib.MakeBase(kind);
                var old = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (old != null) { old.shader = m.shader; old.CopyPropertiesFromMaterial(m); EditorUtility.SetDirty(old); }
                else AssetDatabase.CreateAsset(m, path);
            }
        }

        static void EnsureScene()
        {
            if (!File.Exists(ScenePath))
            {
                if (EditorSceneManager.GetActiveScene().isDirty) return; // never discard the user's unsaved work
                EnsureFolder(Path.GetDirectoryName(ScenePath).Replace('\\', '/'));
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                EditorSceneManager.SaveScene(scene, ScenePath);
            }
            var list = new System.Collections.Generic.List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
            if (!list.Exists(s => s.path == ScenePath)) { list.Insert(0, new EditorBuildSettingsScene(ScenePath, true)); EditorBuildSettings.scenes = list.ToArray(); }
        }
    }
}
