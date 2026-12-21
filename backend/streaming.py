import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


async def send_events(socket, run):
    # Only the event loop appends to messages. Every subscriber owns its cursor.
    index = 0
    while True:
        while index < len(run.messages):
            event = run.messages[index]
            await socket.send_json(event)
            index += 1
            if event["type"] == "end":
                await socket.close()
                return
        run.changed.clear()
        await run.changed.wait()


async def wait_for_disconnect(socket):
    while True:
        message = await socket.receive()
        if message["type"] == "websocket.disconnect":
            return


@router.websocket("/runs/{run_id}/events")
async def events(socket: WebSocket, run_id: str):
    run = socket.app.state.registry.runs.get(run_id)
    if run is None:
        await socket.close(code=1008)
        return

    await socket.accept()
    tasks = {
        asyncio.create_task(send_events(socket, run)),
        asyncio.create_task(wait_for_disconnect(socket)),
    }
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
