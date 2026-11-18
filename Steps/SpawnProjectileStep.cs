using System;
using Microsoft.Xna.Framework;
using Terraria;

namespace TerrariumCore.Steps
{
	/// <summary>
	/// {"do":"spawn_projectile","type":"Mod/Name","offset":[0,-48],"velocity":[0,0],"damage":10,"knockback":0,"ai":[0,0,0]}
	/// offset is relative to the player centre in pixels.
	/// </summary>
	public class SpawnProjectileStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			var name = Get<string>("type") ?? throw new ArgumentException("spawn_projectile: 'type' is required");
			int type = Scenario.ProjectileType(name);
			var offset = Get("offset", new float[] { 0f, -48f });
			var vel = Get("velocity", new float[] { 0f, 0f });
			var ai = Get("ai", new float[] { 0f, 0f, 0f });
			var pos = ctx.Player.Center + new Vector2(offset[0], offset[1]);

			Projectile.NewProjectile(ctx.Player.GetSource_Misc("Terrarium"), pos, new Vector2(vel[0], vel[1]), type,
				Get("damage", 10), Get("knockback", 0f), ctx.Player.whoAmI,
				ai.Length > 0 ? ai[0] : 0f, ai.Length > 1 ? ai[1] : 0f, ai.Length > 2 ? ai[2] : 0f);
		}

		public override bool Tick(RunContext ctx) => true;
	}
}
