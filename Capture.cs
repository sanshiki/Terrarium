using System;
using System.IO;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;

namespace TerrariumCore
{
	/// <summary>Captures frames by reading the back buffer after the frame has been drawn.</summary>
	public class Recorder
	{
		int every = 1;
		int remaining;
		int sinceLast;
		int cropW, cropH;
		int written;

		public string FramesDir;
		public bool Active => remaining > 0;
		public int Written => written;

		public void Start(int every, int count, int cropW, int cropH)
		{
			this.every = Math.Max(1, every);
			remaining = count;
			sinceLast = this.every; // capture on the first frame
			this.cropW = cropW;
			this.cropH = cropH;
		}

		/// <summary>Called from Main.OnPostDraw once per drawn frame.</summary>
		public void OnPostDraw()
		{
			if (remaining <= 0)
				return;
			if (++sinceLast < every)
				return;
			sinceLast = 0;
			remaining--;
			Save(Path.Combine(FramesDir, $"{written++:D4}.png"));
		}

		void Save(string path)
		{
			var gd = Main.graphics.GraphicsDevice;
			int w = gd.PresentationParameters.BackBufferWidth;
			int h = gd.PresentationParameters.BackBufferHeight;
			var data = new Color[w * h];
			gd.GetBackBufferData(data);

			var rect = new Rectangle(0, 0, w, h);
			if (cropW > 0 && cropH > 0 && Main.LocalPlayer != null)
			{
				// Centre on the player, clamped to the screen. Zoom is ignored.
				var c = Main.LocalPlayer.Center - Main.screenPosition;
				int cw = Math.Min(cropW, w), ch = Math.Min(cropH, h);
				int x = Math.Clamp((int)c.X - cw / 2, 0, w - cw);
				int y = Math.Clamp((int)c.Y - ch / 2, 0, h - ch);
				rect = new Rectangle(x, y, cw, ch);
			}

			var pixels = new Color[rect.Width * rect.Height];
			for (int row = 0; row < rect.Height; row++)
			{
				for (int col = 0; col < rect.Width; col++)
				{
					var p = data[(rect.Y + row) * w + rect.X + col];
					p.A = 255; // the back buffer may report alpha 0
					pixels[row * rect.Width + col] = p;
				}
			}

			using var tex = new Texture2D(gd, rect.Width, rect.Height);
			tex.SetData(pixels);
			using var fs = File.Create(path);
			tex.SaveAsPng(fs, rect.Width, rect.Height);
		}
	}
}
