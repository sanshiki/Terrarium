using System;
using System.Collections.Generic;
using Terraria;

namespace TerrariumCore
{
    /// <summary>Explicit, disposable extension points for independently maintained test adapters.</summary>
    public static class TerrariumExtensions
    {
        private static readonly Dictionary<string, Func<Step>> Steps = new();
        private static readonly Dictionary<string, Func<Projectile, object>> ProjectileProbes = new();
        private static readonly Dictionary<string, Func<Item, object>> ItemProbes = new();

        public static IDisposable RegisterStep(string name, Func<Step> factory) => Register(Steps, name, factory);
        public static IDisposable RegisterProjectileProbe(string name, Func<Projectile, object> probe) => Register(ProjectileProbes, name, probe);
        public static IDisposable RegisterItemProbe(string name, Func<Item, object> probe) => Register(ItemProbes, name, probe);

        private static IDisposable Register<T>(Dictionary<string, T> registry, string name, T value) where T : Delegate
        {
            if (string.IsNullOrWhiteSpace(name) || !name.Contains(':'))
                throw new ArgumentException("Extension names must be namespaced, for example adapter:operation.", nameof(name));
            if (value == null) throw new ArgumentNullException(nameof(value));
            if (!registry.TryAdd(name, value)) throw new InvalidOperationException($"Extension '{name}' is already registered.");
            return new Registration(() => registry.Remove(name));
        }

        internal static bool TryCreateStep(string name, out Step step)
        {
            step = Steps.TryGetValue(name, out var factory) ? factory() : null;
            return step != null;
        }

        public static Dictionary<string, object> ObserveProjectile(Projectile projectile) => Observe(ProjectileProbes, projectile);
        public static Dictionary<string, object> ObserveItem(Item item) => Observe(ItemProbes, item);

        private static Dictionary<string, object> Observe<T>(Dictionary<string, Func<T, object>> registry, T subject)
        {
            var result = new Dictionary<string, object>();
            foreach (var pair in registry)
            {
                object value = pair.Value(subject);
                if (value != null) result.Add(pair.Key, value);
            }
            return result;
        }

        private sealed class Registration : IDisposable
        {
            private Action remove;
            public Registration(Action action) => remove = action;
            public void Dispose() { remove?.Invoke(); remove = null; }
        }
    }
}
