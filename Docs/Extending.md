# Extending Terrarium

Terrarium owns scenario execution, input simulation, isolated game processes, raw observations and reports. Consumer projects own gameplay expectations, private-field inspection, custom rendering probes and application state decoding. Core code must not import a consumer mod or assume its AI layout.

## Test project manifest

A tested project may declare `TerrariumTests/terrarium.json`:

```json
{
  "test_mods": ["Adapter/MyTestAdapter"],
  "environment": {"TERRARIUM_TRACE_TYPES": "MyMod/MyProjectile"}
}
```

Paths resolve relative to the manifest. Adapters are separate tModLoader mods with their own `build.txt`, declaring `modReferences = TerrariumCore, MyMod`. Exclude adapter sources from the consumer's regular build and packaging. Both runners discover this manifest, build core, consumer and adapters in that order, and enable only the requested mods and their dependencies. `--test-mod-src PATH` adds explicit adapters. `--no-mod` loads no consumer manifest.

## C# registration API

Register in the adapter's `Mod.Load`, and dispose every registration in `Mod.Unload`:

```csharp
registrations.Add(TerrariumExtensions.RegisterStep("myadapter:check", () => new MyStep()));
registrations.Add(TerrariumExtensions.RegisterProjectileProbe("myadapter:state", p => Describe(p)));
registrations.Add(TerrariumExtensions.RegisterItemProbe("myadapter:input", item => Describe(item)));
```

Steps derive from `Step` and implement `Begin(RunContext)` and `Tick(RunContext)`. Custom assertions append `AssertResult` to `ctx.Asserts`. A namespace is required; duplicate registrations fail instead of replacing an existing handler. Disposing a token unregisters it and is idempotent. Providers return serializable objects, or null for subjects they do not handle. Treat providers as read-only observations. Exceptions fail the test instead of being converted into a passing result.

Raw projectile records contain `type`, `qualifiedType`, `owner`, `identity`, positions, velocity and `ai0/ai1/ai2`, as appropriate to the trace. Adapter fields appear only under `extensions["myadapter:state"]`. Core never interprets packed AI fields. Consumers may decode their raw data offline or register an observer. Trace and reflection work can allocate: do not mix such instrumentation with measurements of the same code interval.

`--trace-types` accepts comma-separated short names or `Mod/Name`. Use qualified names when two mods define the same content name. Without a filter all projectile types, including vanilla projectiles, are eligible.

The drawing allocation recorder measures from its `GlobalProjectile.PreDraw` to `PostDraw`; report serialization and adapter observation happen after the allocation delta is captured. It is not a frame-wide or GPU measurement. The sync recorder observes `SendExtraAI` hook calls; it does not measure packet byte size or prove network delivery.

## Local multiplayer

```text
python scripts/run_multiplayer.py --no-mod --observer --no-workshop MultiplayerSmoke
python scripts/run_multiplayer.py --mod-src PATH --observer --trace-types MyMod/MyProjectile Scenario
```

The runner owns a dedicated server, an actor client and an optional observer or second actor. Saves are isolated per process. It records raw server and observer state and supports identity, ownership, motion and final-position checks. The `barrier` step coordinates actors through files on the local machine. Process exit/rejoin is available for either actor, with separate second-phase results. Main-client TCP delay/jitter and checkpoint-gated transport closure are also available; see the README. These tests do not simulate IP packet loss or real WAN conditions.

Observer captures can be triggered by content type and an optional JSONPath/value predicate using `--capture-type`, `--capture-field`, `--capture-value`. Expressions describe input data; core has no built-in gameplay state names.

Custom assertions run outside core through repeatable `--validator SCRIPT.py` and optional `--validation-config CONFIG.json`. The runner copies configuration to the run directory and invokes:

```text
python SCRIPT.py --run-dir RUN --config RUN/validation-config.json --output RUN/validator-N.json
```

The report must contain a nonempty `checks` list of `[description, boolean, details]` entries. A failing check, missing or malformed report, timeout, or nonzero exit hidden behind an otherwise passing report fails the run. Preserve raw observations for review. Consumer wrappers may expose their own gameplay-specific command-line arguments and translate them into validator configuration.

## Independent checks

```text
python -m unittest discover -s scripts -p "test_*.py"
python scripts/run.py --no-mod --no-workshop Smoke
python scripts/run.py --mod-src examples/ExampleTestAdapter --no-workshop ExtensionSmoke
python scripts/run_multiplayer.py --no-mod --observer --no-workshop MultiplayerSmoke
```

`examples/ExampleTestAdapter` demonstrates namespaced steps, disposable registrations and observation providers without a consumer dependency. Real game runs must be serialized because the tML installation log and preparation save are shared. Use `--no-cleanup` on single-player runs whose evidence must be retained outside normal history limits.
