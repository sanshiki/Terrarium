import asyncio
import unittest
import time

from tcp_relay import TcpRelay


class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def echo(reader, writer):
            try:
                while data := await reader.read(65536):
                    writer.write(data)
                    await writer.drain()
            except ConnectionError:
                pass
            finally:
                writer.close()
        self.server = await asyncio.start_server(echo, "127.0.0.1", 0)
        self.relay = None

    async def asyncTearDown(self):
        if self.relay:
            self.relay.close()
        self.server.close()
        await self.server.wait_closed()

    async def test_delayed_jittered_stream_preserves_all_bytes_and_order(self):
        self.relay = TcpRelay(self.server.sockets[0].getsockname()[1], 20, 10, 37).start()
        reader, writer = await asyncio.open_connection("127.0.0.1", self.relay.port)
        started = time.monotonic()
        writer.write(b"P")
        await writer.drain()
        self.assertEqual(await asyncio.wait_for(reader.readexactly(1), 3), b"P")
        self.assertGreaterEqual(time.monotonic() - started, 0.019)
        payload = bytes(range(256)) * 1024
        for i in range(0, len(payload), 4096):
            writer.write(payload[i:i+4096])
            await writer.drain()
            await asyncio.sleep(0.001)
        result = await asyncio.wait_for(reader.readexactly(len(payload)), 5)
        self.assertEqual(result, payload)
        self.assertEqual(self.relay.stats["client_to_server_bytes"], len(payload) + 1)
        self.assertEqual(self.relay.stats["server_to_client_bytes"], len(payload) + 1)
        self.assertGreaterEqual(self.relay.stats["min_scheduled_delay_ms"], 9.9)
        self.assertGreater(self.relay.stats["max_scheduled_delay_ms"], self.relay.stats["min_scheduled_delay_ms"])
        writer.close()
        await writer.wait_closed()

    async def test_forced_disconnect_closes_transport_and_allows_new_connection(self):
        self.relay = TcpRelay(self.server.sockets[0].getsockname()[1]).start()
        reader, writer = await asyncio.open_connection("127.0.0.1", self.relay.port)
        writer.write(b"ready")
        await writer.drain()
        self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"ready")
        self.relay.disconnect()
        self.assertEqual(await asyncio.wait_for(reader.read(), 3), b"")
        self.assertEqual(self.relay.stats["forced_disconnects"], 1)
        writer.close()
        reader2, writer2 = await asyncio.open_connection("127.0.0.1", self.relay.port)
        writer2.write(b"again")
        await writer2.drain()
        self.assertEqual(await asyncio.wait_for(reader2.readexactly(5), 3), b"again")
        self.assertEqual(self.relay.stats["connections"], 2)
        writer2.close()
        await writer2.wait_closed()

    def test_invalid_delays_rejected(self):
        for value in [float("nan"), float("inf"), -1, 1001]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TcpRelay(1, value)
                with self.assertRaises(ValueError):
                    TcpRelay(1, 0, value)


if __name__ == "__main__":
    unittest.main()
