using Microsoft.Xna.Framework;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"teleport","x":100,"y":200} — tile coordinates of the player's feet.</summary>
	public class TeleportStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var p = ctx.Player;
			var pos = new Vector2(Get<float>("x") * 16f, Get<float>("y") * 16f - p.height);
			p.Teleport(pos, -1);
			p.position = pos;
			p.velocity = Vector2.Zero;
			p.fallStart = (int)(pos.Y / 16f);
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
