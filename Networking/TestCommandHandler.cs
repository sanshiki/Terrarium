using System;
using System.IO;
using Microsoft.Xna.Framework;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore.Networking
{
	/// <summary>Routes test-only server commands and client acknowledgements.</summary>
	internal static class TestCommandHandler
	{
		internal static void Handle(Mod mod, BinaryReader reader, int whoAmI)
		{
			byte kind = reader.ReadByte();
			if (kind == 1 && Main.netMode == NetmodeID.Server &&
				!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_TEST_SERVER")))
			{
				Vector2 center = new Vector2(reader.ReadSingle(), reader.ReadSingle());
				NPC npc = NPC.NewNPCDirect(Main.player[whoAmI].GetSource_Misc("Terrarium"), center, NPCID.BlueSlime);
				npc.Center = center;
				TestNpcHits.Configure(npc);
				npc.life = npc.lifeMax;
				npc.GetGlobalNPC<TestNpcHits>().Tracked = true;
				NetMessage.SendData(MessageID.SyncNPC, number: npc.whoAmI);
				ModPacket response = mod.GetPacket();
				response.Write((byte)2);
				response.Write(npc.whoAmI);
				response.Send(toClient: whoAmI);
			}
			else if (kind == 2 && Main.netMode == NetmodeID.MultiplayerClient && TerrariumSystem.Enabled)
			{
				TerrariumSystem.Ctx.TestNpcIds.Add(reader.ReadInt32());
			}
			else if (kind == 3 && Main.netMode == NetmodeID.Server &&
				!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_TEST_SERVER")))
			{
				bool includeTown = reader.ReadBoolean();
				foreach (NPC npc in Main.npc)
				{
					if (!npc.active || (!includeTown && npc.townNPC))
						continue;
					npc.active = false;
					NetMessage.SendData(MessageID.SyncNPC, number: npc.whoAmI);
				}
				ModPacket response = mod.GetPacket();
				response.Write((byte)4);
				response.Send(toClient: whoAmI);
			}
			else if (kind == 4 && Main.netMode == NetmodeID.MultiplayerClient && TerrariumSystem.Enabled)
			{
				TerrariumSystem.Ctx.WaitingForNpcClear = false;
			}
			else if (kind == 5 && Main.netMode == NetmodeID.Server &&
				!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_TEST_SERVER")))
			{
				int x = reader.ReadInt32(), y = reader.ReadInt32();
				int width = reader.ReadInt32(), height = reader.ReadInt32();
				string tile = reader.ReadString();
				int slope = reader.ReadInt32();
				Steps.PlaceTestTilesStep.Place(x, y, width, height, tile, slope);
				NetMessage.SendTileSquare(-1, x, y, width, height);
				ModPacket response = mod.GetPacket();
				response.Write((byte)6);
				response.Send(toClient: whoAmI);
			}
			else if (kind == 6 && Main.netMode == NetmodeID.MultiplayerClient && TerrariumSystem.Enabled)
			{
				TerrariumSystem.Ctx.WaitingForTilePlacement = false;
			}
		}
	}
}
