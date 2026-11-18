namespace TerrariumCore.Steps
{
	/// <summary>{"do":"wait","frames":30}</summary>
	public class WaitStep : Step
	{
		int remaining;

		public override void Begin(RunContext ctx) => remaining = Get("frames", 30);

		public override bool Tick(RunContext ctx) => --remaining <= 0;
	}
}
