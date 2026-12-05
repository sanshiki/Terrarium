using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using Newtonsoft.Json;
using Terraria;
using Terraria.ModLoader;

namespace TerrariumCore
{
	/// <summary>
	/// Runs a JSON scenario frame by frame. Does nothing unless TERRARIUM_RUN_DIR is set.
	/// </summary>
	public class TerrariumSystem : ModSystem
	{
		/// <summary>Frames to let the world settle after entering it before the first step.</summary>
		const int WarmupFrames = 60;

		public static bool Enabled { get; private set; }
		public static RunContext Ctx { get; private set; }

		List<Step> steps;
		int current = -1;
		bool finished;
		bool exitRequested;

		public override void OnModLoad()
		{
			var runDir = Environment.GetEnvironmentVariable("TERRARIUM_RUN_DIR");
			if (string.IsNullOrEmpty(runDir))
				return;

			Enabled = true;
			Directory.CreateDirectory(runDir);
			var frames = Path.Combine(runDir, "frames");
			Directory.CreateDirectory(frames);
			Ctx = new RunContext
			{
				RunDir = runDir,
				ScenarioName = Environment.GetEnvironmentVariable("TERRARIUM_SCENARIO") ?? "",
			};
			Ctx.Recorder.FramesDir = frames;

			Main.OnPostDraw += OnPostDraw;
			AppDomain.CurrentDomain.UnhandledException += (_, e) =>
			{
				Ctx.Errors.Add("unhandled exception: " + e.ExceptionObject);
				WriteResult();
			};
			Mod.Logger.Info($"Terrarium enabled, scenario '{Ctx.ScenarioName}', run dir {runDir}");
		}

		public override void OnModUnload()
		{
			if (Enabled)
				Main.OnPostDraw -= OnPostDraw;
			Enabled = false;
			Ctx = null;
		}

		void OnPostDraw(Microsoft.Xna.Framework.GameTime gt)
		{
			if (finished)
				return;
			try
			{
				Ctx.Recorder.OnPostDraw(Ctx);
			}
			catch (Exception e)
			{
				Ctx.Errors.Add("capture failed: " + e);
			}
		}

		public override void PostUpdateEverything()
		{
			if (!Enabled || finished || Main.gameMenu)
				return;

			var ctx = Ctx;
			ctx.Frame++;
			KeepTesterStable();

			if (ctx.Frame < WarmupFrames)
				return;
			if (ctx.Frame == WarmupFrames)
				ctx.PlayerOrigin = ctx.Player.position;

			try
			{
				if (steps == null)
					LoadScenario();
				else
					RunSteps();
			}
			catch (Exception e)
			{
				ctx.Errors.Add(e.ToString());
				Mod.Logger.Error("scenario failed", e);
				Finish();
			}
		}

		void LoadScenario()
		{
			var path = Scenario.FindFile(Ctx.ScenarioName)
				?? throw new FileNotFoundException($"scenario '{Ctx.ScenarioName}' not found");
			steps = Scenario.Load(path);
			Mod.Logger.Info($"Loaded {steps.Count} steps from {path}");
		}

		void RunSteps()
		{
			var ctx = Ctx;
			if (current >= 0 && current < steps.Count)
			{
				if (!steps[current].Tick(ctx))
					return;
			}
			current++;
			if (current < steps.Count)
			{
				ctx.ActiveStep = current;
				ctx.ActiveStepDo = (string)steps[current].Args["do"];
				ctx.StepStartFrame = ctx.Frame;
				Mod.Logger.Info($"step {current}: {steps[current].Args.ToString(Formatting.None)}");
				steps[current].Begin(ctx);
				return;
			}
			// All steps done: wait for any recorder still capturing.
			ctx.ActiveStep = null;
			ctx.ActiveStepDo = null;
			if (!ctx.Recorder.Active)
				Finish();
		}

		/// <summary>Keep the test character alive, in daylight, so runs are repeatable.</summary>
		static void KeepTesterStable()
		{
			var p = Main.LocalPlayer;
			p.statLife = p.statLifeMax2;
			p.statMana = p.statManaMax2;
			Main.dayTime = true;
			Main.time = 27000;
			Main.raining = false;
		}

		void Finish()
		{
			if (finished)
				return;
			finished = true;
			TerrariumPlayer.ReleaseInput();
			WriteResult();
			if (exitRequested)
				return;
			exitRequested = true;
			Mod.Logger.Info("Terrarium run finished, exiting game");
			Main.instance.Exit();
			// Backstop in case Exit does not end the process.
			new Thread(() =>
			{
				Thread.Sleep(10000);
				Environment.Exit(0);
			}) { IsBackground = true }.Start();
		}

		void WriteResult()
		{
			var ctx = Ctx;
			bool allPassed = ctx.Asserts.TrueForAll(a => a.passed);
			var result = new
			{
				success = ctx.Errors.Count == 0 && allPassed,
				scenario = ctx.ScenarioName,
				frames = ctx.Frame,
				captured = ctx.Recorder.Written,
				captures = ctx.Recorder.Captures,
				asserts = ctx.Asserts,
				errors = ctx.Errors,
			};
			File.WriteAllText(Path.Combine(ctx.RunDir, "result.json"),
				JsonConvert.SerializeObject(result, Formatting.Indented));
		}
	}
}
