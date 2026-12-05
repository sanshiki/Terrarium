using System;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json;
using Terraria;
using Terraria.ModLoader;

namespace TerrariumCore
{
    /// <summary>Optional diagnostic for concurrent synthetic client input.</summary>
    public sealed class ControlTrace : ModSystem
    {
        private StreamWriter writer;

        public override void OnModLoad()
        {
            string path = Environment.GetEnvironmentVariable("TERRARIUM_CONTROL_TRACE");
            if (!Main.dedServ && !string.IsNullOrEmpty(path))
                writer = new StreamWriter(path) { AutoFlush = true };
        }

        public override void PostUpdateEverything()
        {
            if (writer == null || Main.gameMenu || !TerrariumSystem.Enabled)
                return;
            Player player = Main.LocalPlayer;
            var modItem = player.HeldItem.ModItem;
            writer.WriteLine(JsonConvert.SerializeObject(new {
                frame = TerrariumSystem.Ctx.Frame, step = TerrariumSystem.Ctx.ActiveStepDo,
                focus = Main.hasFocus, inactive = Main.gameInactive, synthetic = TerrariumPlayer.SyntheticRightHeld,
                control = player.controlUseTile, release = player.releaseUseTile,
                controlLeft = player.controlUseItem, player.altFunctionUse, Main.mouseLeft, Main.mouseLeftRelease,
                Main.mouseRight, Main.mouseRightRelease, player.itemAnimation, player.itemTime,
                selected = player.HeldItem.type, item = modItem?.Name,
                extensions = TerrariumExtensions.ObserveItem(player.HeldItem)
            }));
        }

        public override void OnModUnload()
        {
            writer?.Dispose();
            writer = null;
        }
    }
}
