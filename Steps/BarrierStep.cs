using System;
using System.IO;
using System.Linq;

namespace TerrariumCore.Steps
{
    /// <summary>Synchronize the two clients of an isolated multiplayer scenario.</summary>
    public sealed class BarrierStep : Step
    {
        private string directory;
        private string name;

        public override void Begin(RunContext ctx)
        {
            directory = Environment.GetEnvironmentVariable("TERRARIUM_BARRIER_DIR");
            string actor = Environment.GetEnvironmentVariable("TERRARIUM_ACTOR");
            name = Get<string>("name");
            if (string.IsNullOrEmpty(directory) || (actor != "Tester" && actor != "Viewer") ||
                string.IsNullOrEmpty(name) || !name.All(c => char.IsLetterOrDigit(c) || c == '_'))
                throw new InvalidOperationException("barrier requires a test directory, actor and simple name");
            Directory.CreateDirectory(directory);
            File.WriteAllText(Path.Combine(directory, name + "." + actor), "ready");
        }

        public override bool Tick(RunContext ctx) =>
            File.Exists(Path.Combine(directory, name + ".Tester")) &&
            File.Exists(Path.Combine(directory, name + ".Viewer"));
    }
}
