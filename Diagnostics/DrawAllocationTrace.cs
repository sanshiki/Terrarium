using System;
using System.IO;
using Microsoft.Xna.Framework;
using Newtonsoft.Json;
using Terraria;
using Terraria.ModLoader;

namespace TerrariumCore
{
    public sealed class DrawAllocationTrace : ModSystem
    {
        internal static StreamWriter Writer;

        public override void OnModLoad()
        {
            string path = Environment.GetEnvironmentVariable("TERRARIUM_DRAW_ALLOCATION_TRACE");
            if (!Main.dedServ && !string.IsNullOrEmpty(path))
                Writer = new StreamWriter(path) { AutoFlush = true };
        }

        public override void OnModUnload()
        {
            Writer?.Dispose();
            Writer = null;
        }
    }

    /// <summary>Measures the local projectile draw interval; logging happens after measurement.</summary>
    public sealed class DrawAllocationObserver : GlobalProjectile
    {
        public override bool InstancePerEntity => true;
        private long before;
        private bool measuring;
        private int samples;

        public override bool PreDraw(Projectile projectile, ref Color lightColor)
        {
            measuring = DrawAllocationTrace.Writer != null && TraceFilter.Matches(projectile);
            if (measuring)
                before = GC.GetAllocatedBytesForCurrentThread();
            return true;
        }

        public override void PostDraw(Projectile projectile, Color lightColor)
        {
            if (!measuring)
                return;
            long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
            measuring = false;
            DrawAllocationTrace.Writer.WriteLine(JsonConvert.SerializeObject(new {
                frame = Main.GameUpdateCount, sample = ++samples, type = TraceFilter.Name(projectile),
                qualifiedType = TraceFilter.QualifiedName(projectile),
                projectile.owner, projectile.identity,
                extensions = TerrariumExtensions.ObserveProjectile(projectile),
                allocated
            }));
        }
    }
}
