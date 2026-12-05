using System.IO;
using Terraria.ModLoader;
using TerrariumCore.Networking;

namespace TerrariumCore
{
	public class TerrariumCore : Mod
	{
		public override void HandlePacket(BinaryReader reader, int whoAmI) =>
			TestCommandHandler.Handle(this, reader, whoAmI);
	}
}
