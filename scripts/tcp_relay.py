"""Loopback TCP byte-stream delay and forced disconnect for isolated tests.

Only the selected client uses this relay. It preserves bytes and stream order;
it does not emulate IP packet loss, retransmission or packet reordering.
"""
import asyncio
import math
import random
import threading


class TcpRelay:
    def __init__(self, target_port, latency_ms=0, jitter_ms=0, seed=1):
        for value in (latency_ms, jitter_ms):
            if not math.isfinite(value) or not 0 <= value <= 1000:
                raise ValueError("relay delays must be finite and between 0 and 1000 ms")
        self.target_port = target_port
        self.latency = latency_ms / 1000
        self.jitter = jitter_ms / 1000
        self.seed = seed
        self.port = None
        self.loop = None
        self.thread = None
        self.ready = threading.Event()
        self.error = None
        self.writers = set()
        self.tasks = set()
        self.stats = dict(connections=0, forced_disconnects=0, client_to_server_bytes=0,
                          server_to_client_bytes=0, forwarded_chunks=0,
                          min_scheduled_delay_ms=None, max_scheduled_delay_ms=None,
                          latency_ms=latency_ms, jitter_ms=jitter_ms, seed=seed)

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self.ready.wait(5):
            raise TimeoutError("relay did not start")
        if self.error:
            raise RuntimeError("relay failed to start") from self.error
        return self

    def _run(self):
        try:
            asyncio.run(self._serve())
        except Exception as error:
            self.error = error
        finally:
            self.ready.set()

    async def _serve(self):
        self.loop = asyncio.get_running_loop()
        self.stopped = asyncio.Event()
        server = await asyncio.start_server(self._accept, "127.0.0.1", 0)
        self.port = server.sockets[0].getsockname()[1]
        self.ready.set()
        try:
            await self.stopped.wait()
        finally:
            server.close()
            self._abort()
            pending = list(self.tasks)
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            await server.wait_closed()

    async def _accept(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        self.writers.add(writer)
        peer = None
        try:
            upstream, peer = await asyncio.open_connection("127.0.0.1", self.target_port)
            self.writers.add(peer)
            ordinal = self.stats["connections"]
            self.stats["connections"] += 1
            directions = [asyncio.create_task(self._pipe(reader, peer, "client_to_server_bytes", ordinal * 2)),
                          asyncio.create_task(self._pipe(upstream, writer, "server_to_client_bytes", ordinal * 2 + 1))]
            try:
                await asyncio.gather(*directions)
            finally:
                for direction in directions:
                    direction.cancel()
                await asyncio.gather(*directions, return_exceptions=True)
        except (ConnectionError, OSError):
            # A peer closing the transport is an expected test event.
            pass
        except Exception as error:
            self.error = error
        finally:
            for stream in (writer, peer):
                if stream is not None:
                    stream.close()
                    self.writers.discard(stream)
            self.tasks.discard(task)

    async def _pipe(self, reader, writer, counter, ordinal):
        queue = asyncio.Queue(maxsize=128)
        rng = random.Random(self.seed + ordinal)

        async def collect():
            previous_due = 0
            while True:
                data = await reader.read(65536)
                if not data:
                    await queue.put(None)
                    return
                now = self.loop.time()
                # Jitter never reorders a TCP stream, and never advances bytes.
                due = max(previous_due, now + max(0, self.latency + rng.uniform(-self.jitter, self.jitter)))
                previous_due = due
                delay_ms = (due - now) * 1000
                lo = self.stats["min_scheduled_delay_ms"]
                hi = self.stats["max_scheduled_delay_ms"]
                self.stats["min_scheduled_delay_ms"] = delay_ms if lo is None else min(lo, delay_ms)
                self.stats["max_scheduled_delay_ms"] = delay_ms if hi is None else max(hi, delay_ms)
                await queue.put((due, data))

        async def send():
            while True:
                value = await queue.get()
                if value is None:
                    if writer.can_write_eof():
                        writer.write_eof()
                    return
                due, data = value
                await asyncio.sleep(max(0, due - self.loop.time()))
                writer.write(data)
                await writer.drain()
                self.stats[counter] += len(data)
                self.stats["forwarded_chunks"] += 1

        producer = asyncio.create_task(collect())
        consumer = asyncio.create_task(send())
        try:
            await asyncio.gather(producer, consumer)
        finally:
            producer.cancel()
            consumer.cancel()
            await asyncio.gather(producer, consumer, return_exceptions=True)

    def _abort(self):
        for writer in list(self.writers):
            writer.transport.abort()

    def disconnect(self):
        """Close current connections without allowing a game-level disconnect handshake."""
        done = threading.Event()
        def abort():
            self.stats["forced_disconnects"] += len(self.writers) // 2
            self._abort()
            done.set()
        self.loop.call_soon_threadsafe(abort)
        if not done.wait(5):
            raise TimeoutError("relay did not disconnect")

    def close(self):
        if self.loop and self.thread.is_alive():
            self.loop.call_soon_threadsafe(self.stopped.set)
            self.thread.join(5)
            if self.thread.is_alive():
                raise TimeoutError("relay did not stop")
        if self.error:
            raise RuntimeError("relay failed") from self.error
