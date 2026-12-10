# tll-control

Command-line client for controlling a TLL processor over a Unix socket.

## Installation

Install the package with pip from the repository root:

```shell
python3 -m pip install .
```

or install directly from this repository:

```shell
pip3 install --user git+https://github.com/shramov/tll-control
```

This installs the `tll-control` command and the `typer` dependency. The environment must also
provide the TLL Python runtime used by the client (usually installed from `python3-tll` debian
package).

## Basic usage

Every command requires the Unix socket path:

```shell
tll-control --socket /path/to/control.sock COMMAND
```

Use `-s` as a shorter form:

```shell
tll-control -s /path/to/control.sock ping
```

List the available commands and options with:

```shell
tll-control --help
tll-control -s /path/to/control.sock COMMAND --help
```

### Commands

Check whether the control endpoint replies:

```shell
tll-control -s /path/to/control.sock ping
```

Get configuration values matching a path mask (for example, list all parameters of all loaded
modules):

```shell
tll-control -s /path/to/control.sock config-get 'sys.processor.init.processor.module.**'
```

Set a configuration value under `sys.control.info.config` subtree:

```shell
tll-control -s /path/to/control.sock config-set key.name value
```

Dump channel states:

```shell
tll-control -s /path/to/control.sock state-dump
```

Set a logger level for a prefix:

```shell
tll-control -s /path/to/control.sock set-log-level tll warning
```

Apply the logger level to child loggers as well:

```shell
tll-control -s /path/to/control.sock set-log-level tll info --recursive
```
