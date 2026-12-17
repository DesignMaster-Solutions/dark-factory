// OpenCode ends a shell command after 120 s unless the model asks for more. Exposure run 11 forgot in 11 of 21 checks.
export const BashTimeout = async () => ({
  "tool.execute.before": async (input, output) => {
    if (input.tool === "bash") output.args.timeout = 600000
  },
})
