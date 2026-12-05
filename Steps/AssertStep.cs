using System;
using System.Linq;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>
	/// {"do":"assert","name":"projectile exists","check":"projectile_count","type":"Mod/Name","min":1,"max":1}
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
				case "player_moved":
				{
					var start = ctx.LastUseStart ?? throw new InvalidOperationException("player_moved requires a preceding use step");
					float dx = ctx.Player.Center.X - start.X;
					ok = dx >= Get("min_x", float.MinValue) && dx <= Get("max_x", float.MaxValue);
					msg = $"dx={dx:0.0} direction={ctx.Player.direction} vx={ctx.Player.velocity.X:0.0}";
					break;
				}
				case "projectile_owners":
				{
					int type = Scenario.ProjectileType(Get<string>("type"));
					var found = Main.projectile.Where(p => p.active && p.type == type).ToList();
					int local = found.Count(p => p.owner == Main.myPlayer);
					int remote = found.Count(p => p.owner != Main.myPlayer);
					int owners = found.Select(p => p.owner).Distinct().Count();
					ok = local == 1 && remote == 1 && owners == 2;
					msg = $"local={local} remote={remote} owners={owners}";
					break;
				}
				case "projectile_types_count":
				{
					string[] names = Get<string[]>("types") ?? throw new ArgumentException("assert: 'types' is required");
					int[] types = names.Select(Scenario.ProjectileType).ToArray();
					int count = Main.projectile.Count(projectile => projectile.active && types.Contains(projectile.type));
					ok = InRange(count);
					msg = $"count={count}";
					break;
				}
				case "static_property_equals":
				{
					string typeName = Get<string>("type");
					string propertyName = Get<string>("property");
					string expected = Get<string>("value");
					Type type = AppDomain.CurrentDomain.GetAssemblies()
						.Select(assembly => assembly.GetType(typeName, false)).FirstOrDefault(candidate => candidate != null)
						?? throw new ArgumentException($"assert: type '{typeName}' not found");
					var property = type.GetProperty(propertyName, System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static)
						?? throw new ArgumentException($"assert: static property '{propertyName}' not found on '{typeName}'");
					string actual = property.GetValue(null)?.ToString();
					ok = actual == expected;
					msg = $"{typeName}.{propertyName}={actual} (expected {expected})";
					break;
				}
				case "projectile_count":
				{
					int type = Scenario.ProjectileType(Get<string>("type"));
					var found = Main.projectile.Where(p => p.active && p.type == type).ToList();
					int n = found.Count;
					ok = InRange(n);
					float? minOffsetX = Get<float?>("min_offset_x");
					float? maxOffsetX = Get<float?>("max_offset_x");
					float? minOffsetY = Get<float?>("min_offset_y");
					float? maxOffsetY = Get<float?>("max_offset_y");
					if (minOffsetX.HasValue || maxOffsetX.HasValue || minOffsetY.HasValue || maxOffsetY.HasValue)
					{
						ok &= found.Count > 0 && found.All(p =>
							(!minOffsetX.HasValue || p.Center.X - ctx.Player.Center.X >= minOffsetX.Value) &&
							(!maxOffsetX.HasValue || p.Center.X - ctx.Player.Center.X <= maxOffsetX.Value) &&
							(!minOffsetY.HasValue || p.Center.Y - ctx.Player.Center.Y >= minOffsetY.Value) &&
							(!maxOffsetY.HasValue || p.Center.Y - ctx.Player.Center.Y <= maxOffsetY.Value));
					}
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
				case "npc_projectile_hits":
				{
					int index = Get("npc", 0);
					if (index < 0 || index >= ctx.TestNpcIds.Count)
						throw new ArgumentException($"assert: no test NPC at index {index}");
					NPC npc = Main.npc[ctx.TestNpcIds[index]];
					int type = Scenario.ProjectileType(Get<string>("type"));
					var hits = npc.GetGlobalNPC<TestNpcHits>().Hits.Where(hit => hit.Type == type).ToList();
					int minimumInterval = Get("min_interval", 0);
					bool intervalsOk = true;
					for (int i = 1; i < hits.Count; i++)
						intervalsOk &= hits[i].Frame - hits[i - 1].Frame >= (ulong)minimumInterval;
					ok = InRange(hits.Count) && intervalsOk;
					msg = $"count={hits.Count} life={npc.life} hits=" + string.Join(", ", hits.Select(hit => $"{hit.Frame}:{hit.Damage}"));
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
