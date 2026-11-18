using System;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>{"do":"give","item":"Mod/Name","stack":1,"slot":0} — slot defaults to the first free hotbar slot.</summary>
	public class GiveStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var name = Get<string>("item") ?? throw new ArgumentException("give: 'item' is required");
			int type = Scenario.ItemType(name);
			int stack = Get("stack", 1);
			var inv = ctx.Player.inventory;

			int slot = Get("slot", -1);
			if (slot < 0)
			{
				for (int i = 0; i < 10 && slot < 0; i++)
					if (inv[i].IsAir)
						slot = i;
			}
			if (slot < 0)
				throw new InvalidOperationException("give: hotbar is full, pass an explicit 'slot'");

			inv[slot].SetDefaults(type);
			inv[slot].stack = stack;
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
