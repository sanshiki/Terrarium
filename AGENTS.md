# Maintaining Terrarium

Terrarium is an independent agent-in-the-loop testing tool for tModLoader mods.

- Group in-game implementations under Runtime, Steps, Capture, Diagnostics, Fixtures, Networking and Extensibility. Keep only the mod entry point and project metadata at the C# root; follow Docs/Architecture.md when adding files.

- Keep core, runners, examples and documentation independent of consumer projects. Content names, private fields, packed AI layouts, gameplay expectations and specialized shader probes belong in consumer-owned test adapters or validators.
- Prefer namespaced, disposable registrations through `TerrariumExtensions`; never add a consumer-specific branch to `Scenario` or a core assertion.
- Record raw game data with qualified content names. Keep observations separate from their application-specific interpretation.
- Preserve isolated saves, explicit test-server activation, bounded process lifetimes and report failures. A missing validator report must never pass.
- Exclude examples from the core mod's compilation and packaging. Do not modify pristine `assets/` fixtures.
- Validate Python with `python -m unittest discover -s scripts -p "test_*.py"`. Use tModLoader `-build` through the runner for C# validation.
- Run Smoke, ExtensionSmoke and MultiplayerSmoke when changing the relevant execution or extension paths. Serialize real game runs; inspect result reports and captured images.
- Keep README and `skill/terrarium.md` aligned with supported commands. Document platform limits and instrumentation limits precisely.
