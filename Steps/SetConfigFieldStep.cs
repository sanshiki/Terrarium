using System;
using System.Linq;
using Terraria.ModLoader;

namespace TerrariumCore.Steps
{
    /// <summary>Change a loaded ModConfig field for an isolated live-settings test.</summary>
    public sealed class SetConfigFieldStep : Step
    {
        public override void Begin(RunContext ctx)
        {
            string typeName = Get<string>("type");
            Type type = AppDomain.CurrentDomain.GetAssemblies()
                .Select(assembly => assembly.GetType(typeName, false))
                .FirstOrDefault(candidate => candidate != null)
                ?? throw new ArgumentException($"config type '{typeName}' not found");
            var field = type.GetField(Get<string>("field"))
                ?? throw new ArgumentException("config field not found");
            var getInstance = typeof(ModContent).GetMethods()
                .Single(method => method.Name == "GetInstance" && method.IsGenericMethodDefinition &&
                    method.GetGenericArguments().Length == 1 && method.GetParameters().Length == 0);
            object config = getInstance.MakeGenericMethod(type).Invoke(null, null);
            object value = field.FieldType.IsEnum
                ? Enum.Parse(field.FieldType, Get<string>("value"), false)
                : Convert.ChangeType(Get<string>("value"), field.FieldType);
            field.SetValue(config, value);
        }

        public override bool Tick(RunContext ctx) => true;
    }
}
