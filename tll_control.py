#!/usr/bin/env python3

import asyncio
import functools
import logging
import sys
import typer
from typing import Annotated

from tll.channel import Context
from tll.config import Config
from tll.asynctll.asyncio import Loop
import tll.logger

app = typer.Typer()

class Common:
    loop: Loop | None = None
    channel: Loop.AsyncChannel | None = None
    app: typer.Typer

    def __init__(self, app: typer.Typer):
        self.app = app

    def init(self, socket: str, scheme: str, loglevel: str):
        tll.logger.configure({'levels.tll': loglevel})
        self.loop = Loop()
        if '://' not in scheme:
            scheme = 'yaml://' + scheme
        self.channel = self.loop.Channel(f'tcp://;tll.host.path={socket};tll.host.af=unix', name='client', scheme=scheme)

    async def open(self):
        self.channel.open()
        if (await self.channel.recv_state()) != self.channel.State.Active:
            print(f'Failed to open connection')
            raise typer.Exit(1)

    async def _run(self, f, *a, **kw):
        async with self.loop:
            try:
                try:
                    await self.open()
                except Exception as e:
                    print("Failed to open channel", file=sys.stderr)
                    raise typer.Exit(1)
                return await f(*a, **kw)
            except TimeoutError:
                print("Timeout waiting for reply")
                raise typer.Exit(1)

    def wrap(self, f):
        @self.app.command()
        @functools.wraps(f)
        def wrap(*a, **kw):
            asyncio.run(self._run(f, *a, **kw))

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

@common.wrap
async def config_set(
        key: Annotated[str | None, typer.Argument()] = None,
        value: Annotated[str | None, typer.Argument()] = None,
        config: str | None = typer.Option(None, "-c", "--config", help="YAML config with values to send")):
    values = []
    if config is not None:
        try:
            cfg = Config.load_data('yaml', config)
            values = [{'key': k, 'value': v} for (k, v) in cfg.browse('**')]
        except:
            print(f'Invalid yaml config: {config}')
            raise typer.Exit(1)
    else:
        if key is None or value is None:
            print(f'Required both key and value')
            raise typer.Exit(1)
        values = [{'key': key, 'value': value}]

    common.channel.post({'values': values}, name='ConfigSet')
    m = await common.channel.recv()
    if m.msgid == common.channel.scheme['Error'].msgid:
        m = common.channel.unpack(m)
        print(f"Failed to set: {m.error}")
        raise typer.Exit(1)
    elif m.msgid != common.channel.scheme['Ok'].msgid:
        print(f"Invalid reply: {m.msgid}")
        raise typer.Exit(1)

@common.wrap
async def state_dump():
    common.channel.post({}, name='StateDump')
    while True:
        m = common.channel.unpack(await common.channel.recv())
        if m.SCHEME.name == 'StateDumpEnd':
            break
        if m.SCHEME.name != 'StateUpdate':
            continue
        print(f'{m.channel}: {m.state}')

@common.wrap
async def set_log_level(prefix: str, level: str, recursive: bool = typer.Option(False, "--recursive", help="Change child log levels")):
    common.channel.post({'prefix': prefix, 'level': level, 'recursive': 'Yes' if recursive else 'No'}, name='SetLogLevel')
    m = await common.channel.recv()
    if m.msgid == common.channel.scheme['Error'].msgid:
        m = common.channel.unpack(m)
        print(f"Failed to set: {m.error}")
        raise typer.Exit(1)
    elif m.msgid != common.channel.scheme['Ok'].msgid:
        print(f"Invalid reply: {m.msgid}")
        raise typer.Exit(1)

@app.callback()
def main(
        socket: str = typer.Option(..., "-s", "--socket", help="Socket path"),
        scheme: str = typer.Option('tll/logic/control.yaml', "--scheme", help="Path to control scheme"),
        loglevel: str = typer.Option('warning', "--loglevel", help="log level"),
        ):
    common.init(socket, scheme, loglevel)

if __name__ == '__main__':
    tll.logger.init()
    logging.basicConfig()
    app()
