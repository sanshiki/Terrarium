using Microsoft.Xna.Framework;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore.Steps
{
	/// <summary>Spawn a stationary hostile NPC and record it for hit assertions.</summary>
	public class SpawnTestNpcStep : Step
	{
		private int expectedCount;
		public override void Begin(RunContext ctx)
		{
			float[] offset = Get("offset", new float[] { 80f, 0f });
			Vector2 center = ctx.Player.Center + new Vector2(offset[0], offset[1]);
			if (Main.netMode == NetmodeID.MultiplayerClient)
			{
				expectedCount = ctx.TestNpcIds.Count + 1;
				ModPacket packet = ModContent.GetInstance<global::TerrariumCore.TerrariumCore>().GetPacket();
				packet.Write((byte)1);
				packet.Write(center.X);
				packet.Write(center.Y);
				packet.Send();
				return;
			}
			NPC npc = NPC.NewNPCDirect(ctx.Player.GetSource_Misc("Terrarium"), center, NPCID.BlueSlime);
			npc.Center = center;
			TestNpcHits.Configure(npc);
			npc.life = npc.lifeMax;
			npc.GetGlobalNPC<TestNpcHits>().Tracked = true;
			ctx.TestNpcIds.Add(npc.whoAmI);
		}

		public override bool Tick(RunContext ctx) => expectedCount == 0 ||
			(ctx.TestNpcIds.Count >= expectedCount && Main.npc[ctx.TestNpcIds[expectedCount - 1]].active &&
			 Main.npc[ctx.TestNpcIds[expectedCount - 1]].GetGlobalNPC<TestNpcHits>().Tracked);
	}
}
