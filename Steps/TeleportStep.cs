using Microsoft.Xna.Framework;
using Terraria;
using Terraria.ID;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"teleport","x":100,"y":200} — tile coordinates of the player's feet.</summary>
	public class TeleportStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var p = ctx.Player;
			var offset = Get("offset", new float[] { 0f, 0f });
			var pos = Get("origin", false) ? ctx.PlayerOrigin ?? throw new System.InvalidOperationException("player origin unavailable")
				: Args.ContainsKey("offset")
				? p.position + new Vector2(offset[0], offset[1]) * 16f
				: new Vector2(Get<float>("x") * 16f, Get<float>("y") * 16f - p.height);
			p.Teleport(pos, -1);
			p.position = pos;
			if (Main.netMode == NetmodeID.MultiplayerClient)
				NetMessage.SendData(MessageID.TeleportEntity, number: 0, number2: p.whoAmI,
					number3: pos.X, number4: pos.Y);
			p.velocity = Vector2.Zero;
			p.fallStart = (int)(pos.Y / 16f);
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
