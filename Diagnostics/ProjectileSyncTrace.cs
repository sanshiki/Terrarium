using System;
using System.IO;
using Newtonsoft.Json;
using Terraria;
using Terraria.ModLoader;
using Terraria.ModLoader.IO;

namespace TerrariumCore
{
    /// <summary>Optional observation of projectile serialization hook calls, not network packet delivery.</summary>
    public sealed class ProjectileSyncTrace : ModSystem
    {
        private static StreamWriter writer;

        public override void OnModLoad()
        {
            string path = Environment.GetEnvironmentVariable("TERRARIUM_PROJECTILE_SYNC_TRACE");
            if (!string.IsNullOrEmpty(path))
                writer = new StreamWriter(path) { AutoFlush = true };
        }

        public static void Record(Projectile projectile)
        {
            if (writer == null || !TraceFilter.Matches(projectile))
                return;
            writer.WriteLine(JsonConvert.SerializeObject(new
            {
                frame = Main.GameUpdateCount,
                type = TraceFilter.Name(projectile), qualifiedType = TraceFilter.QualifiedName(projectile),
                projectile.owner, projectile.identity,
                ai0 = projectile.ai[0], ai1 = projectile.ai[1], ai2 = projectile.ai[2],
                extensions = TerrariumExtensions.ObserveProjectile(projectile)
            }));
        }

        public override void OnModUnload()
        {
            writer?.Dispose();
            writer = null;
        }
    }

    public sealed class ProjectileSyncObserver : GlobalProjectile
    {
        public override void SendExtraAI(Projectile projectile, BitWriter bitWriter, BinaryWriter binaryWriter) =>
            ProjectileSyncTrace.Record(projectile);

        public override void ReceiveExtraAI(Projectile projectile, BitReader bitReader, BinaryReader binaryReader)
        {
            // This observer writes no data into the packet.
        }
    }
}
