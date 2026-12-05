using System;
using System.Collections.Generic;
using Terraria;
using Terraria.ModLoader;
using TerrariumCore;

namespace ExampleTestAdapter
{
    /// <summary>A standalone example with no consumer-mod dependency.</summary>
    public sealed class ExampleTestAdapter : Mod
    {
        private readonly List<IDisposable> registrations = new();
        internal static bool DuplicateRejected, DisposalWorked, NamespaceRejected;
        public override void Load()
        {
            using (TerrariumExtensions.RegisterStep("example:temporary", () => new CheckStep()))
            {
                try { TerrariumExtensions.RegisterStep("example:temporary", () => new CheckStep()); }
                catch (InvalidOperationException) { DuplicateRejected = true; }
            }
            using (TerrariumExtensions.RegisterStep("example:temporary", () => new CheckStep())) DisposalWorked = true;
            try { TerrariumExtensions.RegisterStep("unqualified", () => new CheckStep()); }
            catch (ArgumentException) { NamespaceRejected = true; }
            registrations.Add(TerrariumExtensions.RegisterStep("example:check", () => new CheckStep()));
            registrations.Add(TerrariumExtensions.RegisterProjectileProbe("example:state", p => new { p.type }));
        }
        public override void Unload()
        {
            foreach (var registration in registrations) registration.Dispose();
            registrations.Clear();
            DuplicateRejected = DisposalWorked = NamespaceRejected = false;
        }
    }

    public sealed class CheckStep : Step
    {
        public override void Begin(RunContext ctx)
        {
            void Check(string name, bool passed) => ctx.Asserts.Add(new AssertResult { name = name, passed = passed, message = passed.ToString() });
            Check("duplicate extension registration fails", ExampleTestAdapter.DuplicateRejected);
            Check("disposed registration can be replaced", ExampleTestAdapter.DisposalWorked);
            Check("extension names require a namespace", ExampleTestAdapter.NamespaceRejected);
            Check("external projectile probe executes", TerrariumExtensions.ObserveProjectile(new Projectile()).ContainsKey("example:state"));
        }
        public override bool Tick(RunContext ctx) => true;
    }
}
