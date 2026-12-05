using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using Newtonsoft.Json;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore
{
    /// <summary>Optional JSON-lines observation of projectiles on an isolated test server.</summary>
    public sealed class ServerProjectileTrace : ModSystem
    {
        private StreamWriter writer;
        private long frame;
        private Recorder recorder;
        private RunContext captureContext;
        private string captureType;
        private string captureField;
        private string captureValue;
        private bool captureStarted;
        public override void OnModLoad()
        {
            string path = Environment.GetEnvironmentVariable(Main.dedServ ? "TERRARIUM_SERVER_TRACE" : "TERRARIUM_OBSERVER_TRACE");
            if (string.IsNullOrEmpty(path))
                return;
            writer = new StreamWriter(path) { AutoFlush = true };
            string captureDir = Environment.GetEnvironmentVariable("TERRARIUM_OBSERVER_CAPTURE_DIR");
            if (!Main.dedServ && !string.IsNullOrEmpty(captureDir))
            {
                Directory.CreateDirectory(captureDir);
                captureType = Environment.GetEnvironmentVariable("TERRARIUM_OBSERVER_CAPTURE_TYPE") ?? "";
                captureField = Environment.GetEnvironmentVariable("TERRARIUM_OBSERVER_CAPTURE_FIELD");
                captureValue = Environment.GetEnvironmentVariable("TERRARIUM_OBSERVER_CAPTURE_VALUE");
                recorder = new Recorder { FramesDir = captureDir };
                captureContext = new RunContext();
                Main.OnPostDraw += Capture;
            }
        }

        public override void PostUpdateEverything()
        {
            if (writer == null)
                return;
            frame++;
            var projectiles = Main.projectile
                .Where(p => p.active && TraceFilter.Matches(p))
                .Select(p => new { type = TraceFilter.Name(p), qualifiedType = TraceFilter.QualifiedName(p), p.owner, p.identity, x = p.Center.X, y = p.Center.Y,
                    vx = p.velocity.X, vy = p.velocity.Y, p.rotation, p.friendly, p.timeLeft,
                    localPlayer = Main.myPlayer, ai0 = p.ai[0], ai1 = p.ai[1], ai2 = p.ai[2],
                    extensions = TerrariumExtensions.ObserveProjectile(p) })
                .ToArray();
            var npcs = Main.npc.Where(n => n.active && n.GetGlobalNPC<TestNpcHits>().Tracked)
                .Select(n => new { n.whoAmI, n.life, n.lifeMax, x = n.Center.X, y = n.Center.Y }).ToArray();
            var players = Main.player.Where(p => p.active)
                .Select(p => new { p.whoAmI, p.name, x = p.Center.X, y = p.Center.Y }).ToArray();
            if (recorder != null && !captureStarted && projectiles.Any(p => (p.type == captureType || p.qualifiedType == captureType)
                && (string.IsNullOrEmpty(captureField) || JObject.FromObject(p).SelectToken(captureField)?.ToString() == captureValue)))
            {
                recorder.Start(2, 30, 0, 0);
                captureStarted = true;
            }
            if (projectiles.Length > 0 || npcs.Length > 0)
                writer.WriteLine(JsonConvert.SerializeObject(new { frame, projectiles, npcs, players }));
        }

        private void Capture(Microsoft.Xna.Framework.GameTime time)
        {
            if (recorder == null || !recorder.Active)
                return;
            captureContext.Frame = (int)frame;
            recorder.OnPostDraw(captureContext);
        }

        public override void OnModUnload()
        {
            if (recorder != null)
                Main.OnPostDraw -= Capture;
            writer?.Dispose();
            writer = null;
        }
    }
}
