using Microsoft.Xna.Framework;
using System;
using Terraria;
using Terraria.GameInput;
using Terraria.ModLoader;

namespace TerrariumCore
{
	/// <summary>Simulated input: holding the use button and pointing the cursor at a world position.</summary>
	public class TerrariumPlayer : ModPlayer
	{
		static bool useHeld;
		static bool rightHeld;
		static int moveDirection;
		public static void HoldMovement(int direction) => moveDirection = Math.Sign(direction);
		public static bool SyntheticRightHeld => rightHeld;
		static Vector2? aimWorld;

		/// <summary>Aim relative to the player's centre, in pixels. Re-evaluated each frame.</summary>
		static Vector2 aimOffset;
		static bool aimRelative;

		/// <summary>Hold the left (use item) or right (alt use, Player.controlUseTile) mouse button.</summary>
		public static void HoldUse(bool held, bool right = false)
		{
			if (right)
				rightHeld = held;
			else
				useHeld = held;
		}

		public static void AimRelative(Vector2 offset)
		{
			aimRelative = true;
			aimOffset = offset;
			aimWorld = null;
		}

		public static void AimAt(Vector2 world)
		{
			aimRelative = false;
			aimWorld = world;
		}

		public static void ReleaseInput()
		{
			useHeld = false;
			rightHeld = false;
			moveDirection = 0;
			aimWorld = null;
			aimRelative = false;
		}

		public override void SetControls()
		{
			if (!TerrariumSystem.Enabled || Player.whoAmI != Main.myPlayer)
				return;

			// Concurrent local test clients cannot both own the OS focus; keep
			// synthetic controls active without changing normal game sessions.
			if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_ACTOR")))
				Main.hasFocus = true;

			if (aimRelative || aimWorld.HasValue)
			{
				var world = aimRelative ? Player.Center + aimOffset : aimWorld.Value;
				var screen = world - Main.screenPosition;
				Main.mouseX = PlayerInput.MouseX = (int)screen.X;
				Main.mouseY = PlayerInput.MouseY = (int)screen.Y;
			}
			if (useHeld)
				Player.controlUseItem = true;
			Player.controlLeft = moveDirection < 0;
			Player.controlRight = moveDirection > 0;
			// Keep raw mouse state consistent with synthetic item controls so
			// consumers of either input API observe the same button chord.
			Main.mouseLeft = useHeld;
			if (rightHeld)
				Player.controlUseTile = true;
		}

		public override void PreUpdate()
		{
			// When another isolated client has focus, vanilla can skip SetControls.
			// Apply the same synthetic inputs before the local player's update.
			if (TerrariumSystem.Enabled && Player.whoAmI == Main.myPlayer &&
				!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TERRARIUM_ACTOR")))
				SetControls();
		}
	}
}
