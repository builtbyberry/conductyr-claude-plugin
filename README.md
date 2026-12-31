# Conductyr for Claude Code

A Claude Code plugin that helps you use [Conductyr](https://conductyr.com), the Mac tool that runs coding agents through a release.

This plugin is for you, in your own Claude Code sessions. The build loop that Conductyr's agents run is a separate plugin, which Homebrew installs with Conductyr.

## Install

You need Claude Code. In a session, run:

```
/plugin install conductyr-guide --marketplace builtbyberry/conductyr-claude-plugin
```

On Claude Code older than 2.1.275, do it in two steps:

```
/plugin marketplace add builtbyberry/conductyr-claude-plugin
/plugin install conductyr-guide@conductyr
```

Then ask in your own words, such as "Help me set up Conductyr for this repo" or "Write Conductyr issues for adding partial refunds". The skills are written for Conductyr 0.13.0 or later.

See [what's in it](conductyr-guide/README.md).

## Try a copy of this repo

```sh
claude --plugin-dir ./conductyr-guide
```

## License

[MIT](LICENSE). Conductyr itself has its own license.
