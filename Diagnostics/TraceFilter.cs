using System;
using Terraria;
using Terraria.ID;

namespace TerrariumCore
{
    public static class TraceFilter
    {
        public static string Name(Projectile projectile) => projectile.ModProjectile?.Name ?? ProjectileID.Search.GetName(projectile.type);
        public static string QualifiedName(Projectile projectile) => projectile.ModProjectile == null
            ? "Terraria/" + Name(projectile) : projectile.ModProjectile.Mod.Name + "/" + Name(projectile);

        public static bool Matches(Projectile projectile)
        {
            string selection = Environment.GetEnvironmentVariable("TERRARIUM_TRACE_TYPES");
            if (string.IsNullOrWhiteSpace(selection)) return true;
            foreach (string type in selection.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                if (type == Name(projectile) || type == QualifiedName(projectile)) return true;
            return false;
        }
    }
}
