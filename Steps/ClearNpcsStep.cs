using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"clear_npcs"} — removes every non-town NPC. Add "town":true to remove those too.</summary>
	public class ClearNpcsStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			bool town = Get("town", false);
			foreach (var npc in Main.npc)
			{
				if (npc.active && (town || !npc.townNPC))
					npc.active = false;
			}
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
