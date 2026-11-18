using System;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"select","item":"Mod/Name"} — selects the first hotbar slot holding that item.</summary>
	public class SelectStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var name = Get<string>("item") ?? throw new ArgumentException("select: 'item' is required");
			int type = Scenario.ItemType(name);
			for (int i = 0; i < 10; i++)
			{
				if (ctx.Player.inventory[i].type == type)
				{
					ctx.Player.selectedItem = i;
					return;
				}
			}
			throw new InvalidOperationException($"select: '{name}' is not on the hotbar");
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
