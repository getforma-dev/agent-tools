# Forma Stack agent tools

This Claude Code marketplace provides the Forma Stack project skill and a local MCP server for Forma 3.2 applications. Open Claude Code at the project root that contains `admin/`. Install the project's dependencies, including `@getforma/cli@3.2.2`, in `admin/` before enabling the plugin.

The server starts with `node admin/node_modules/@getforma/cli/bin/forma.js mcp`. It exposes `info`, `check`, `explain` and `docs`. Use the project CLI's `verify full` command for the final application check.

```text
/plugin marketplace add getforma-dev/agent-tools#v3.2.2
/plugin install forma-stack@getforma-agent-tools
```

The marketplace entry points to the plugin at the matching Git tag. The skill and local launcher configuration come from the corresponding Forma CLI release. See the [Forma documentation](https://getforma.dev/docs/3.2/agents/).
