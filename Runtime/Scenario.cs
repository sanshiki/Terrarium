using System;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore
{
	/// <summary>One scenario verb. Begin runs once, Tick runs each game frame until it returns true.</summary>
	public abstract class Step
	{
		public JObject Args;
		public virtual void Begin(RunContext ctx) { }
		public abstract bool Tick(RunContext ctx);

		protected T Get<T>(string key, T fallback = default)
		{
			var t = Args[key];
			return t == null || t.Type == JTokenType.Null ? fallback : t.ToObject<T>();
		}
	}

	public class AssertResult
	{
		public string name;
		public bool passed;
		public string message;
	}

	/// <summary>State shared by all steps of one run, and the data written to result.json.</summary>
	public class RunContext
	{
		public string RunDir;
		public string ScenarioName;
		public int Frame;
		public int? ActiveStep;
		public string ActiveStepDo;
		public int StepStartFrame;
		public readonly List<AssertResult> Asserts = new();
		public readonly List<string> Errors = new();
		public readonly List<int> TestNpcIds = new();
		public bool WaitingForNpcClear;
		public bool WaitingForTilePlacement;
		public Recorder Recorder = new();
		/// <summary>World position the last 'use' step aimed at, so later asserts can check that target.</summary>
		public Microsoft.Xna.Framework.Vector2? LastAim;
		public Microsoft.Xna.Framework.Vector2? LastUseStart;
		public Microsoft.Xna.Framework.Vector2? PlayerOrigin;
		public Player Player => Main.LocalPlayer;
	}

	public static class Scenario
	{
		static readonly Dictionary<string, Func<Step>> Verbs = new()
		{
			["teleport"] = () => new Steps.TeleportStep(),
			["clear_npcs"] = () => new Steps.ClearNpcsStep(),
			["give"] = () => new Steps.GiveStep(),
			["select"] = () => new Steps.SelectStep(),
			["use"] = () => new Steps.UseStep(),
			["spawn_projectile"] = () => new Steps.SpawnProjectileStep(),
			["spawn_test_npc"] = () => new Steps.SpawnTestNpcStep(),
			["place_test_tiles"] = () => new Steps.PlaceTestTilesStep(),
			["wait"] = () => new Steps.WaitStep(),
			["capture"] = () => new Steps.CaptureStep(),
			["assert"] = () => new Steps.AssertStep(),
			["barrier"] = () => new Steps.BarrierStep(),
			["checkpoint"] = () => new Steps.CheckpointStep(),
			["set_config_field"] = () => new Steps.SetConfigFieldStep(),
		};

		/// <summary>Look in TERRARIUM_SCENARIO_DIR first (tested mod's TerrariumTests), then the scenarios bundled with Terrarium.</summary>
		public static string FindFile(string name)
		{
			if (File.Exists(name))
				return name;
			var dirs = new List<string>();
			var env = Environment.GetEnvironmentVariable("TERRARIUM_SCENARIO_DIR");
			if (!string.IsNullOrEmpty(env))
				dirs.Add(env);
			var runDir = Environment.GetEnvironmentVariable("TERRARIUM_RUN_DIR");
			if (!string.IsNullOrEmpty(runDir))
				dirs.Add(Path.Combine(runDir, "..", "..", "..", "scenarios"));
			foreach (var d in dirs)
			{
				var p = Path.Combine(d, name + ".json");
				if (File.Exists(p))
					return p;
			}
			return null;
		}

		public static List<Step> Load(string path)
		{
			var root = JObject.Parse(File.ReadAllText(path));
			var steps = new List<Step>();
			foreach (var tok in (JArray)root["steps"])
			{
				var o = (JObject)tok;
				var verb = (string)o["do"];
				Step step;
				if (verb != null && Verbs.TryGetValue(verb, out var make)) step = make();
				else if (verb == null || !TerrariumExtensions.TryCreateStep(verb, out step))
					throw new InvalidDataException($"unknown scenario verb '{verb}'; enable its test adapter if it is an extension");
				step.Args = o;
				steps.Add(step);
			}
			return steps;
		}

		/// <summary>Resolve "Mod/Name" through ModContent, or a vanilla name through ItemID/ProjectileID.</summary>
		public static int ItemType(string name)
		{
			if (name.Contains('/'))
				return ModContent.Find<ModItem>(name).Type;
			return ItemID.Search.GetId(name);
		}

		public static int ProjectileType(string name)
		{
			if (name.Contains('/'))
				return ModContent.Find<ModProjectile>(name).Type;
			return ProjectileID.Search.GetId(name);
		}
	}
}
