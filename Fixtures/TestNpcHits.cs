using System;
using System.Collections.Generic;
using System.IO;
using Terraria;
using Terraria.ModLoader;
using Terraria.ModLoader.IO;

namespace TerrariumCore
{
	/// <summary>Records projectile hits only for NPCs created by a test scenario.</summary>
	public class TestNpcHits : GlobalNPC
	{
		public override bool InstancePerEntity => true;
		public bool Tracked;
		public readonly List<(int Type, ulong Frame, int Damage)> Hits = new();

		public override void EditSpawnRate(Player player, ref int spawnRate, ref int maxSpawns)
		{
			if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_TEST_SERVER")))
				maxSpawns = 0;
		}

		public static void Configure(NPC npc)
		{
			npc.aiStyle = -1;
			npc.noGravity = true;
			npc.damage = 0;
			npc.defense = 0;
			npc.knockBackResist = 0f;
			npc.lifeMax = 10000;
		}

		public override void SendExtraAI(NPC npc, BitWriter bitWriter, BinaryWriter binaryWriter)
		{
			binaryWriter.Write(Tracked);
			if (Tracked)
			{
				// Preserve enlarged fixture health for clients joining mid-test.
				binaryWriter.Write(npc.lifeMax);
				binaryWriter.Write(npc.life);
			}
		}

		public override void ReceiveExtraAI(NPC npc, BitReader bitReader, BinaryReader binaryReader)
		{
			Tracked = binaryReader.ReadBoolean();
			if (Tracked)
			{
				Configure(npc);
				npc.lifeMax = binaryReader.ReadInt32();
				npc.life = binaryReader.ReadInt32();
			}
		}

		public override void OnHitByProjectile(NPC npc, Projectile projectile, NPC.HitInfo hit, int damageDone)
		{
			if (Tracked)
				Hits.Add((projectile.type, Main.GameUpdateCount, damageDone));
		}
	}
}
