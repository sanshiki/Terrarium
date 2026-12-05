using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"clear_npcs"} — removes every non-town NPC. Add "town":true to remove those too.</summary>
	public class ClearNpcsStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			bool town = Get("town", false);
			if (Main.netMode == NetmodeID.MultiplayerClient)
			{
				ctx.WaitingForNpcClear = true;
				ModPacket packet = ModContent.GetInstance<global::TerrariumCore.TerrariumCore>().GetPacket();
				packet.Write((byte)3);
				packet.Write(town);
				packet.Send();
				return;
			}
			foreach (var npc in Main.npc)
			{
				if (npc.active && (town || !npc.townNPC))
					npc.active = false;
			}
		}

		public override bool Tick(RunContext ctx) => !ctx.WaitingForNpcClear;
	}
}
