namespace TerrariumCore.Steps
{
	/// <summary>
	/// {"do":"capture","every":3,"count":40,"crop":[640,360]} — starts recording and returns immediately,
	/// so later steps (use, wait) play out while frames are written. The run ends after the recorder is done.
	/// crop is optional and centres on the player.
	/// </summary>
	public class CaptureStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var crop = Get("crop", new int[] { 0, 0 });
			ctx.Recorder.Start(Get("every", 1), Get("count", 1), crop[0], crop[1]);
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
