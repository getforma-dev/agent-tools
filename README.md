# Forma Stack agent tools

This Claude Code marketplace provides the Forma Stack project skill and a local MCP server for Forma 3.2 applications. Open Claude Code at the project root that contains `admin/`. Install the project's dependencies, including `@getforma/cli@3.2.2`, in `admin/` before enabling the plugin.

The server starts with `node admin/node_modules/@getforma/cli/bin/forma.js mcp`. It exposes `info`, `check`, `explain` and `docs`. Use the project CLI's `verify full` command for the final application check.

```text
/plugin marketplace add getforma-dev/agent-tools#v3.2.2
/plugin install forma-stack@getforma-agent-tools
```

## Install for one project

To enable the plugin only for yourself in this project, run these commands from the project root in your terminal.

```sh
claude plugin marketplace add --scope local getforma-dev/agent-tools#v3.2.2
claude plugin install --scope local forma-stack@getforma-agent-tools
claude plugin list --json
```

Find `forma-stack@getforma-agent-tools` in the list. Its version should be `3.2.2`, its scope should be `local`, and `enabled` should be `true`. Check that `projectPath` points to your application root.

The marketplace entry points to the plugin at the matching Git tag. The skill and local launcher configuration come from the corresponding Forma CLI release. See the [Forma documentation](https://getforma.dev/docs/3.2/agents/).
