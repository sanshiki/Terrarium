using System;
using System.Linq;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>
	/// {"do":"assert","name":"flag exists","check":"projectile_count","type":"Mod/Name","min":1,"max":1}
	/// checks: projectile_count (type, min, max), npc_count (min, max), player_alive, item_selected (item).
	/// A failed assert is recorded and the run continues.
	/// </summary>
	public class AssertStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var check = Get<string>("check") ?? throw new ArgumentException("assert: 'check' is required");
			var name = Get("name", check);
			bool ok;
			string msg;

			switch (check)
			{
				case "projectile_count":
				{
					int type = Scenario.ProjectileType(Get<string>("type"));
					var found = Main.projectile.Where(p => p.active && p.type == type).ToList();
					int n = found.Count;
					ok = InRange(n);
					// Include where each one is relative to the player: tells "exists" from "exists and in the right place".
					var details = string.Join("; ", found.Select(p =>
						$"offset=({p.Center.X - ctx.Player.Center.X:0},{p.Center.Y - ctx.Player.Center.Y:0}) timeLeft={p.timeLeft} ai=[{p.ai[0]:0.##},{p.ai[1]:0.##}]"));
					msg = $"count={n}" + (n > 0 ? " " + details : "")
						+ $" | player channel={ctx.Player.channel} anim={ctx.Player.itemAnimation} screen={Main.screenWidth}x{Main.screenHeight} zoom={Main.GameZoomTarget:0.##}";
					break;
				}
				case "npc_count":
				{
					int n = Main.npc.Count(x => x.active);
					ok = InRange(n);
					msg = $"count={n}";
					break;
				}
				case "tile_active":
				{
					// "offset":[dx,dy] in pixels from the player centre now; without it, the last 'use' aim target.
					var off = Get<float[]>("offset");
					Microsoft.Xna.Framework.Vector2 pos;
					if (off != null)
						pos = ctx.Player.Center + new Microsoft.Xna.Framework.Vector2(off[0], off[1]);
					else if (ctx.LastAim.HasValue)
						pos = ctx.LastAim.Value;
					else
						throw new InvalidOperationException("assert tile_active: give 'offset' or run a 'use' step first");
					int tx = (int)(pos.X / 16f), ty = (int)(pos.Y / 16f);
					bool active = Terraria.WorldGen.InWorld(tx, ty) && Main.tile[tx, ty].HasTile;
					ok = active == Get("active", true);
					msg = $"tile({tx},{ty}) active={active}";
					break;
				}
				case "player_alive":
					ok = !ctx.Player.dead;
					msg = ok ? "alive" : "dead";
					break;
				case "item_selected":
				{
					int type = Scenario.ItemType(Get<string>("item"));
					ok = ctx.Player.HeldItem.type == type;
					msg = $"held={ctx.Player.HeldItem.Name}";
					break;
				}
				default:
					throw new ArgumentException($"assert: unknown check '{check}'");
			}

			ctx.Asserts.Add(new AssertResult { name = name, passed = ok, message = msg });
		}

		bool InRange(int n) => n >= Get("min", 0) && n <= Get("max", int.MaxValue);

		public override bool Tick(RunContext ctx) => true;
	}
}
