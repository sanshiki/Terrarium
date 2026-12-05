using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;

namespace TerrariumCore.Steps
{
    /// <summary>Write an explicitly incomplete snapshot for an external fault-injection gate.</summary>
    public sealed class CheckpointStep : Step
    {
        public override void Begin(RunContext ctx)
        {
            string name = Get<string>("name");
            if (string.IsNullOrEmpty(name) || !name.All(c => char.IsLetterOrDigit(c) || c == '_'))
                throw new InvalidDataException("checkpoint requires a simple name");
            string directory = Path.Combine(ctx.RunDir, "checkpoints");
            Directory.CreateDirectory(directory);
            string path = Path.Combine(directory, name + ".json");
            string json = JsonConvert.SerializeObject(new {
                checkpoint = name, completed = false,
                success = ctx.Errors.Count == 0 && ctx.Asserts.TrueForAll(a => a.passed),
                scenario = ctx.ScenarioName, frames = ctx.Frame,
                captured = ctx.Recorder.Written, captures = ctx.Recorder.Captures,
                asserts = ctx.Asserts, errors = ctx.Errors
            }, Formatting.Indented);
            // Publish atomically; the runner must never read a half-written snapshot.
            File.WriteAllText(path + ".tmp", json);
            File.Move(path + ".tmp", path, overwrite: true);
        }

        public override bool Tick(RunContext ctx) => true;
    }
}
