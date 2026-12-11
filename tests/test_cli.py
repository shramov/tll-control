import asyncio
import os
import pytest
from typer.testing import CliRunner

import tll_control

from tll.asynctll.asyncio import Loop, asyncloop_run
from tll.channel import Context
from tll.logger import Logger, init as logger_init
from tll.processor.mock import Mock


logger_init()


@pytest.fixture
def context():
    ctx = Context()
    ctx.load(os.path.join(os.environ.get("BUILD_DIR", "build"), "tll-logic-control"))
    return ctx


@pytest.fixture
def asyncloop(context):
    loop = Loop(context=context)
    yield loop
    loop.destroy()


class ControlMock(Mock):
    def __init__(self, asyncloop, tmp_path):
        super().__init__(asyncloop, f"""yamls://
processor.objects:
  control-processor:
    init: ipc://;mode=client;master=processor/ipc;scheme=channel://processor;dump=yes
    depends: control
  control:
    init: control://;service=cli-test;service-tags=tests;hostname=localhost
    channels: {{processor: control-processor, input: control-input}}
  control-input:
    init: tcp://{tmp_path}/control.sock;mode=server;af=unix;dump=yes
    depends: control
  null:
    init: null://
""")
        self.socket = tmp_path / 'control.sock'
        self.scheme = asyncloop.context.scheme_load('channel://control:input').dump('yamls+gz')

@pytest.fixture
def mock(asyncloop, tmp_path):
    mock = ControlMock(asyncloop, tmp_path)
    yield mock
    mock.destroy()


@pytest.fixture(autouse=True)
def cleanup_loop():
    yield
    if tll_control.common.loop is not None:
        tll_control.common.loop.destroy()
    tll_control.common.loop = None
    tll_control.common.channel = None

async def run_cli(mock, *args):
    return await asyncio.to_thread(CliRunner().invoke, tll_control.app,
        ["--socket", f'{mock.socket}', "--scheme", mock.scheme] + list(args))


@asyncloop_run
async def test_config_get(asyncloop, mock):
    mock.open()
    await mock.wait_stage('active', 'Active')

    result = await run_cli(mock, 'config-get', 'sys.control.*')

    assert result.exit_code == 0
    assert result.output.strip() == 'sys.control.state: Active'


@asyncloop_run
async def test_config_set(asyncloop, context, mock, tmp_path):
    mock.open()
    await mock.wait_stage('active', 'Active')

    result = await run_cli(mock, 'config-set', 'test.key', 'test-value')

    assert result.exit_code == 0
    assert context.get("control").config['info.config.test.key'] == 'test-value'


@asyncloop_run
async def test_set_log_level_sends_recursive_option(asyncloop, mock, tmp_path):
    mock.open()
    await mock.wait_stage('active', 'Active')

    parent = Logger("tll.cli.test")
    child = Logger("tll.cli.test.child")
    parent.level = Logger.Level.Debug
    child.level = Logger.Level.Info

    result = await run_cli(mock, "set-log-level", "tll.cli.test", "Error", "--recursive")

    assert result.exit_code == 0
    assert parent.level == Logger.Level.Error
    assert child.level == Logger.Level.Error
