using System;
using BansheeGz.BGSpline.Components;
using BansheeGz.BGSpline.Curve;
using RimWorld;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Verse;

namespace ZeFlammenwerfer
{
	[StaticConstructorOnStartup]
	public static class Assets
	{
		const string AssetBundleBaseName = "flamethrower";

		public static readonly Color lineForeground = new(137f / 255f, 44f / 255f, 31f / 255f);
		public static readonly Color lineBackground = Color.black;

		public static readonly AssetBundle assets = LoadAssetBundle();
		public static readonly GameObject fire = assets.LoadAsset<GameObject>("Fire");
		public static readonly GameObject smoke = assets.LoadAsset<GameObject>("Smoke");
		public static readonly GameObject blockerVisual = assets.LoadAsset<GameObject>("BlockerVisual");
		public static readonly GameObject curveInner = CreateCurve(lineForeground, 0.2f, 20);
		public static readonly GameObject curveOuter = CreateCurve(lineBackground, 0.35f, 20);
		public static readonly GameObject blockCube = assets.LoadAsset<GameObject>("BlockCube"); // visually blocks flames
		public static readonly Material tank = MaterialPool.MatFrom("Tank", ShaderDatabase.Cutout);

		static Assets()
		{
			ReplaceNativeShaders(fire, smoke, blockerVisual, blockCube);
			UnityEngine.Object.DontDestroyOnLoad(fire);
			UnityEngine.Object.DontDestroyOnLoad(smoke);
			UnityEngine.Object.DontDestroyOnLoad(blockerVisual);
			UnityEngine.Object.DontDestroyOnLoad(curveInner);
			UnityEngine.Object.DontDestroyOnLoad(curveOuter);
			UnityEngine.Object.DontDestroyOnLoad(blockCube);
		}

		static void ReplaceNativeShaders(params GameObject[] prefabs)
		{
			var fireBlockShader = DefDatabase<ShaderDef>.GetNamed("ZeFlammenwerferFireBlock").Shader;
			var alphaShader = DefDatabase<ShaderDef>.GetNamed("ZeFlammenwerferParticleAlpha").Shader;
			var additiveShader = DefDatabase<ShaderDef>.GetNamed("ZeFlammenwerferParticleAdditive").Shader;
			var unresolved = new List<string>();
			foreach (var prefab in prefabs)
			{
				if (prefab == null)
					throw new InvalidOperationException("The Ze Flammenwerfer bundle is missing a loaded render prefab.");
				foreach (var renderer in prefab.GetComponentsInChildren<UnityEngine.Renderer>(true))
					foreach (var material in renderer.sharedMaterials)
					{
						if (material == null)
							continue;
						var shaderName = material.shader?.name;
						Shader replacement = null;
						if (shaderName == "Unlit/FireBlock" || (shaderName == null && material.name.StartsWith("Mat_Block", StringComparison.Ordinal)))
						{
							replacement = fireBlockShader;
						}
						else if (shaderName == "Unlit/ParticleUnlit" || shaderName == null)
						{
							// Bundle shader reflection can omit blend properties. These material names
							// have fixed blend modes in the source Unity materials.
							var materialName = material.name;
							var isFire = materialName.StartsWith("Mat_Fire", StringComparison.Ordinal) || materialName.StartsWith("Mat_GlowDot", StringComparison.Ordinal);
							var isSmoke = materialName.StartsWith("Mat_Smoke", StringComparison.Ordinal);
							var sourceBlend = shaderName != null && material.HasProperty("_SrcBlend") ? material.GetFloat("_SrcBlend") : -1f;
							var destinationBlend = shaderName != null && material.HasProperty("_DstBlend") ? material.GetFloat("_DstBlend") : -1f;
							if (isFire || (sourceBlend == 5f && destinationBlend == 1f))
							{
								replacement = additiveShader;
							}
							else if (isSmoke || (sourceBlend == 5f && destinationBlend == 10f))
							{
								replacement = alphaShader;
							}
							else if (shaderName != null)
								throw new InvalidOperationException($"Unsupported ParticleUnlit blend factors: {sourceBlend}, {destinationBlend}.");
						}
						if (replacement == null)
						{
							unresolved.Add($"{prefab.name}/{renderer.name}/{material.name}: {shaderName ?? "<null shader>"}");
							continue;
						}
						var renderQueue = material.renderQueue;
						material.shader = replacement;
						material.renderQueue = renderQueue;
					}
			}
			if (unresolved.Count > 0)
				Log.Warning($"Some Ze Flammenwerfer bundle materials kept their original shader: {string.Join(", ", unresolved)}.");
		}

		public static GameObject CreateCurve(Color color, float width, int sections)
		{
			var result = new GameObject();
			var curve = result.AddComponent<BGCurve>();
			var math = result.AddComponent<BGCcMath>();
			result.AddComponent<BGCcVisualizationLineRenderer>();
			var lineRenderer = result.GetComponent<LineRenderer>();
			lineRenderer.sharedMaterial = SolidColorMaterials.SimpleSolidColorMaterial(color);
			lineRenderer.startWidth = lineRenderer.endWidth = width;
			math.SectionParts = sections;
			curve.AddPoint(new BGCurvePoint(curve, Vector3.zero, BGCurvePoint.ControlTypeEnum.Absent, Vector3.zero, Vector3.zero));
			curve.AddPoint(new BGCurvePoint(curve, Vector3.zero, BGCurvePoint.ControlTypeEnum.Absent, Vector3.zero, Vector3.zero));
			return result;
		}

		public static string GetModRootDirectory()
		{
			var me = LoadedModManager.GetMod<ZeFlammenwerferMain>();
			return me.Content.RootDir;
		}

		public static AssetBundle LoadAssetBundle()
		{
			var resourcesDirectory = Path.Combine(GetModRootDirectory(), "1.7", "Resources");
			var candidateBundleNames = GetCandidateBundleNames();

			for (var i = 0; i < candidateBundleNames.Length; i++)
			{
				var bundleName = candidateBundleNames[i];
				var path = Path.Combine(resourcesDirectory, bundleName);
				if (File.Exists(path) == false)
					continue;

				var bundle = AssetBundle.LoadFromFile(path);
				if (bundle != null)
				{
					if (i > 0)
						Log.Warning($"Loaded legacy asset bundle '{bundleName}'. Build platform-specific bundles to avoid cross-platform asset issues.");
					return bundle;
				}

				Log.Error($"Failed to load asset bundle at '{path}'.");
			}

			throw new FileNotFoundException(
				$"No compatible asset bundle found for platform {Application.platform}. Tried: {string.Join(", ", Array.ConvertAll(candidateBundleNames, name => Path.Combine(resourcesDirectory, name)))}");
		}

		static string[] GetCandidateBundleNames()
		{
			// RimWorld 1.7 uses Vulkan on every platform. The Metal-only Mac bundle
			// loses its particle materials before their shaders can be replaced.
			if (File.Exists(Path.Combine(GetModRootDirectory(), "1.7", "Resources", "flamethrower-linux")))
				return new[] { "flamethrower-linux" };
			var platformBundleName = GetPlatformBundleName(Application.platform);
			if (platformBundleName == AssetBundleBaseName)
				return new[] { AssetBundleBaseName };

			return new[] { platformBundleName, AssetBundleBaseName };
		}

		static string GetPlatformBundleName(RuntimePlatform platform)
		{
			switch (platform)
			{
				case RuntimePlatform.OSXEditor:
				case RuntimePlatform.OSXPlayer:
					return $"{AssetBundleBaseName}-mac";
				case RuntimePlatform.WindowsEditor:
				case RuntimePlatform.WindowsPlayer:
					return $"{AssetBundleBaseName}-win";
				case RuntimePlatform.LinuxEditor:
				case RuntimePlatform.LinuxPlayer:
					return $"{AssetBundleBaseName}-linux";
				default:
					return AssetBundleBaseName;
			}
		}
	}

	[DefOf]
	public static class Defs
	{
		public static ThingDef ZeFlammenwerfer;
		public static JobDef ZeFlammenwerfer_RefuelGround;
		public static JobDef ZeFlammenwerfer_RefuelGroundAtomic;
		public static JobDef ZeFlammenwerfer_RefuelEquipped;
	}
}
