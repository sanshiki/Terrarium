using Microsoft.Xna.Framework;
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
			aimWorld = null;
			aimRelative = false;
		}

		public override void SetControls()
		{
			if (!TerrariumSystem.Enabled || Player.whoAmI != Main.myPlayer)
				return;

			if (aimRelative || aimWorld.HasValue)
			{
				var world = aimRelative ? Player.Center + aimOffset : aimWorld.Value;
				var screen = world - Main.screenPosition;
				Main.mouseX = PlayerInput.MouseX = (int)screen.X;
				Main.mouseY = PlayerInput.MouseY = (int)screen.Y;
			}
			if (useHeld)
				Player.controlUseItem = true;
			if (rightHeld)
				Player.controlUseTile = true;
		}
	}
}
