// Wave City - import settings for the Blender exports. The game finds its materials by the
// Blender material NAME and its parts by object name, so both must survive the import.
using UnityEditor;

namespace WaveCity.EditorTools
{
    public sealed class WaveCityModelImport : AssetPostprocessor
    {
        public const string ModelDir = "Assets/WaveCity/Resources/Models/";

        /// <summary>People are skinned: without a rig type Unity would import them as rigid meshes.</summary>
        static ModelImporterAnimationType Rig(string path) { return path.Contains("/npc_") ? ModelImporterAnimationType.Legacy : ModelImporterAnimationType.None; }

        public static bool Configure(ModelImporter mi, string path)
        {
            var rig = Rig(path);
            bool ok = mi.materialImportMode == ModelImporterMaterialImportMode.ImportStandard && mi.materialName == ModelImporterMaterialName.BasedOnMaterialName
                && mi.materialLocation == ModelImporterMaterialLocation.InPrefab && mi.preserveHierarchy && mi.animationType == rig
                && !mi.importCameras && !mi.importLights;
            if (ok) return false;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            mi.materialName = ModelImporterMaterialName.BasedOnMaterialName;
            mi.materialLocation = ModelImporterMaterialLocation.InPrefab;
            mi.preserveHierarchy = true;
            mi.animationType = rig;
            mi.importAnimation = false; mi.importCameras = false; mi.importLights = false; mi.importBlendShapes = false;
            mi.meshCompression = ModelImporterMeshCompression.Off;
            return true;
        }

        void OnPreprocessModel()
        {
            if (assetPath.Replace('\\', '/').StartsWith(ModelDir)) Configure((ModelImporter)assetImporter, assetPath);
        }

        void OnPreprocessTexture()
        {
            if (!assetPath.Contains("/Resources/Textures/People/")) return;
            var ti = (TextureImporter)assetImporter; ti.maxTextureSize = 1024;
            if (assetPath.Contains("_normal")) ti.textureType = TextureImporterType.NormalMap;
            else { ti.alphaIsTransparency = assetPath.EndsWith(".png"); ti.mipMapsPreserveCoverage = ti.alphaIsTransparency; }
        }
    }
}
