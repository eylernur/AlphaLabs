import asyncio
import json
from collections import defaultdict


class SSEManager:
    def __init__(self):
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._buffers: dict[str, list[str]] = defaultdict(list)  # replay buffer per session

    def subscribe(self, session_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        # Replay buffered events to this new subscriber
        for event in self._buffers.get(session_id, []):
            q.put_nowait(event)
        self._subscribers[session_id].append(q)
        return q

    def unsubscribe(self, session_id: str, q: asyncio.Queue):
        if session_id in self._subscribers:
            try:
                self._subscribers[session_id].remove(q)
            except ValueError:
                pass

    async def broadcast(self, session_id: str, event: dict):
        payload = json.dumps(event)
        self._buffers[session_id].append(payload)
        for q in list(self._subscribers.get(session_id, [])):
            await q.put(payload)

    async def close_session(self, session_id: str):
        await self.broadcast(session_id, {"type": "session_complete"})
        # Keep buffer for 60s for late subscribers, then clean up
        await asyncio.sleep(60)
        self._buffers.pop(session_id, None)
        self._subscribers.pop(session_id, None)


sse_manager = SSEManager()
