using Microsoft.Xna.Framework;

namespace TerrariumCore.Steps
{
	/// <summary>
	/// {"do":"use","frames":60,"aim":[160,0]} — holds the use button for N frames.
	/// aim is the cursor offset from the player centre in pixels, resolved once when the step begins,
	/// so the cursor stays on that spot even if the player moves (e.g. falls into a hole they dig).
	/// "follow":true re-resolves the offset every frame instead. "aim_world":[x,y] gives absolute tile coordinates.
	/// "button":"right" holds the right mouse button (alt use) instead of the left one.
	/// "release":false keeps holding after the step ends.
	/// </summary>
	public class UseStep : Step
	{
		int remaining;
		bool release;
		bool right;

		public override void Begin(RunContext ctx)
		{
			remaining = Get("frames", 30);
			release = Get("release", true);
			ctx.LastUseStart = ctx.Player.Center;
			TerrariumPlayer.HoldMovement(Get("move", 0));

			var world = Get<float[]>("aim_world");
			var aim = Get("aim", new float[] { 160f, 0f });
			var offset = new Vector2(aim[0], aim[1]);
			if (world != null)
			{
				ctx.LastAim = new Vector2(world[0] * 16f, world[1] * 16f);
				TerrariumPlayer.AimAt(ctx.LastAim.Value);
			}
			else if (Get("follow", false))
			{
				ctx.LastAim = ctx.Player.Center + offset;
				TerrariumPlayer.AimRelative(offset);
			}
			else
			{
				ctx.LastAim = ctx.Player.Center + offset;
				TerrariumPlayer.AimAt(ctx.LastAim.Value);
			}
			right = Get("button", "left") == "right";
			TerrariumPlayer.HoldUse(true, right);
		}

		public override bool Tick(RunContext ctx)
		{
			if (--remaining > 0)
				return false;
			// release:false keeps the button down into later steps (for asserts mid-hold);
			// the run releases all input when it finishes.
			if (release)
			{
				TerrariumPlayer.HoldUse(false, right);
				TerrariumPlayer.HoldMovement(0);
			}
			return true;
		}
	}
}
