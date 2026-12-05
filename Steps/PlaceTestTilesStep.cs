using System;
using Microsoft.Xna.Framework;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariumCore.Steps
{
	/// <summary>Place a bounded rectangle of tiles in the isolated test world.</summary>
	public class PlaceTestTilesStep : Step
	{
		public override void Begin(RunContext ctx)
		{
			int[] offset = Get("offset", new int[] { 0, 0 });
			int[] size = Get("size", new int[] { 1, 1 });
			string kind = Get("tile", "stone");
			int slope = Get("slope", 0);
			if (offset.Length != 2 || size.Length != 2 || size[0] < 1 || size[0] > 32 || size[1] < 1 || size[1] > 32)
				throw new ArgumentException("place_test_tiles: offset and size must be two elements, with size 1 to 32");
			if ((kind != "stone" && kind != "platform" && kind != "air") || slope < 0 || slope > 4 || (kind != "stone" && slope != 0))
				throw new ArgumentException("place_test_tiles: expected stone, platform or air and a supported slope");
			Point playerTile = ctx.Player.Center.ToTileCoordinates();
			int startX = playerTile.X + offset[0];
			int startY = playerTile.Y + offset[1];
			if (Main.netMode == NetmodeID.MultiplayerClient)
			{
				ctx.WaitingForTilePlacement = true;
				ModPacket packet = ModContent.GetInstance<global::TerrariumCore.TerrariumCore>().GetPacket();
				packet.Write((byte)5);
				packet.Write(startX);
				packet.Write(startY);
				packet.Write(size[0]);
				packet.Write(size[1]);
				packet.Write(kind);
				packet.Write(slope);
				packet.Send();
				return;
			}
			Place(startX, startY, size[0], size[1], kind, slope);
		}

		public static void Place(int startX, int startY, int width, int height, string kind, int slope)
		{
			if (width < 1 || width > 32 || height < 1 || height > 32 ||
				(kind != "stone" && kind != "platform" && kind != "air") || slope < 0 || slope > 4 || (kind != "stone" && slope != 0))
				throw new ArgumentException("invalid test tile region");
			for (int x = 0; x < width; x++)
			{
				for (int y = 0; y < height; y++)
				{
					int tileX = startX + x;
					int tileY = startY + y;
					if (!WorldGen.InWorld(tileX, tileY, 1))
						throw new ArgumentOutOfRangeException("offset", "test tiles must be inside the world");
					Tile tile = Main.tile[tileX, tileY];
					tile.HasTile = kind != "air";
					if (tile.HasTile)
					{
						tile.TileType = kind == "platform" ? TileID.Platforms : TileID.Stone;
						tile.Slope = (SlopeType)slope;
						tile.IsHalfBlock = false;
					}
					WorldGen.SquareTileFrame(tileX, tileY);
				}
			}
		}

		public override bool Tick(RunContext ctx) => !ctx.WaitingForTilePlacement;
	}
}
