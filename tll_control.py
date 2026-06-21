#!/usr/bin/env python3

import asyncio
import functools
import logging
import typer
from typing import Annotated

from tll.channel import Context
from tll.asynctll.asyncio import Loop
import tll.logger

app = typer.Typer()

class Common:
    def __init__(self, app):
        self.loop = None
        self.channel = None
        self.app = app

    def init(self, socket, scheme):
        self.loop = Loop()
        self.channel = self.loop.Channel(f'tcp://;tll.host.path={socket};tll.host.af=unix', name='client', scheme=f'yaml://{scheme}')

    async def open(self):
        self.channel.open()
        if (await self.channel.recv_state()) != self.channel.State.Active:
            print(f'Failed to open connection')
            raise typer.Exit(1)

    async def _run(self, f, *a, **kw):
        async with self.loop:
            try:
                await self.open()
                return await f(*a, **kw)
            except TimeoutError:
                print("Timeout waiting for reply")
                raise typer.Exit(1)

    def wrap(self, f):
        @self.app.command()
        @functools.wraps(f)
        def wrap(*a, **kw):
            with asyncio.Runner() as runner:
                runner.run(self._run(f, *a, **kw))

        return wrap

common = Common(app)

@common.wrap
async def ping():
    common.channel.post(b'', name='Ping')
    m = await common.channel.recv()
    if m.msgid != common.channel.scheme['Pong'].msgid:
        print(f"Invalid reply: {m.msgid}")
        raise typer.Exit(1)

@common.wrap
async def config_get(mask: str):
    common.channel.post({'path': mask}, name='ConfigGet')
    while True:
        m = common.channel.unpack(await common.channel.recv())
        if m.SCHEME.name == 'ConfigEnd':
            break
        if m.SCHEME.name != 'ConfigValue':
            continue
        print(f'{m.key}: {m.value}')

@app.callback()
def main(
        socket: Annotated[str, typer.Option("-s", "--socket", help="Socket path")],
        scheme: Annotated[str, typer.Option("--scheme", help="Path to control scheme")] = 'tll/logic/control.yaml',
        ):
    common.init(socket, scheme)

if __name__ == '__main__':
    tll.logger.init()
    tll.logger.configure({'levels.tll': 'warning'})
    logging.basicConfig()
    app()
