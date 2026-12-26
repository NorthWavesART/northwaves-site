// Wave City - import settings for the Blender exports. The game finds its materials by the
// Blender material NAME and its parts by object name, so both must survive the import.
using UnityEditor;

namespace WaveCity.EditorTools
{
    public sealed class WaveCityModelImport : AssetPostprocessor
    {
        public const string ModelDir = "Assets/WaveCity/Resources/Models/";

        public static bool Configure(ModelImporter mi)
        {
            bool ok = mi.materialImportMode == ModelImporterMaterialImportMode.ImportStandard && mi.materialName == ModelImporterMaterialName.BasedOnMaterialName
                && mi.materialLocation == ModelImporterMaterialLocation.InPrefab && mi.preserveHierarchy && mi.animationType == ModelImporterAnimationType.None
                && !mi.importCameras && !mi.importLights;
            if (ok) return false;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            mi.materialName = ModelImporterMaterialName.BasedOnMaterialName;
            mi.materialLocation = ModelImporterMaterialLocation.InPrefab;
            mi.preserveHierarchy = true;
            mi.animationType = ModelImporterAnimationType.None;
            mi.importAnimation = false; mi.importCameras = false; mi.importLights = false; mi.importBlendShapes = false;
            mi.meshCompression = ModelImporterMeshCompression.Off;
            return true;
        }

        void OnPreprocessModel()
        {
            if (assetPath.Replace('\\', '/').StartsWith(ModelDir)) Configure((ModelImporter)assetImporter);
        }
    }
}
