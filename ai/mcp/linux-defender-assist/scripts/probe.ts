// Speak MCP over stdio to this server without adding an SDK dependency:
// write JSON-RPC lines, read JSON-RPC lines, print one line per tool.
//
//   (cd ai/mcp/linux-defender-assist && bun run scripts/probe.ts)
//
// A tool that answers with a validation error for `{}` (the two tools that
// require arguments) still proves its schema rejects an empty request; only a
// crash or a transport error makes the probe fail.
import { spawn } from "node:child_process";

type Reply = { result?: CallResult; error?: { message?: string } };
type CallResult = { isError?: boolean; content?: { text?: string }[] };

const child = spawn("bun", ["run", "src/index.ts"], { stdio: ["pipe", "pipe", "inherit"] });
const waiting = new Map<number, (message: Reply) => void>();
let buffer = "";
let exited = false;

child.stdout.on("data", (chunk: Buffer) => {
  buffer += chunk.toString("utf8");
  let newline = buffer.indexOf("\n");
  while (newline !== -1) {
    const line = buffer.slice(0, newline).trim();
    buffer = buffer.slice(newline + 1);
    newline = buffer.indexOf("\n");
    if (!line) continue;
    let message: { id?: unknown };
    try {
      message = JSON.parse(line) as { id?: unknown };
    } catch {
      continue; // server log lines are not protocol messages
    }
    // A notification has no id; only a reply settles a pending request.
    if (typeof message.id === "number") {
      const settle = waiting.get(message.id);
      waiting.delete(message.id);
      settle?.(message as Reply);
    }
  }
});
child.on("exit", () => {
  exited = true;
});

let nextId = 1;
function request(method: string, params: unknown = {}): Promise<Reply> {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    // The cloud gate inside ld_repo_status is network-bound and can take ~30 s;
    // ld_deep_audit runs the static audit, so allow a full ten minutes.
    const timer = setTimeout(() => reject(new Error(`${method} timed out`)), 600_000);
    waiting.set(id, (message) => {
      clearTimeout(timer);
      resolve(message);
    });
    child.stdin.write(`${JSON.stringify({ jsonrpc: "2.0", id, method, params })}\n`);
  });
}

try {
  await request("initialize", {
    protocolVersion: "2025-06-18",
    capabilities: {},
    clientInfo: { name: "probe", version: "0" },
  });
  child.stdin.write(`${JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" })}\n`);

  const listed = await request("tools/list");
  const tools =
    (listed.result as unknown as { tools: { name: string; annotations?: { readOnlyHint?: boolean } }[] })
      ?.tools ?? [];
  if (tools.length === 0) throw new Error("tools/list returned no tools");

  let errors = 0;
  const answered: string[] = [];
  for (const tool of tools) {
    const reply = await request("tools/call", { name: tool.name, arguments: {} });
    const failed = Boolean(reply.error) || reply.result?.isError === true;
    if (failed) errors += 1;
    else answered.push(tool.name);
    const first = reply.result?.content?.[0]?.text?.split("\n")[0] ?? reply.error?.message ?? "";
    console.log(
      `${tool.name}\treadOnly=${tool.annotations?.readOnlyHint}\t${failed ? "error" : "ok"}\t${first.slice(0, 70)}`,
    );
  }
  // These three require arguments, so `{}` must be rejected; every other tool
  // must answer, and the probe fails if it does not.
  const argumentRequired = new Set([
    "ld_translation_candidates",
    "ld_translation_suggest",
    "ld_online_preflight",
  ]);
  // Every tool that does not require arguments must actually answer.
  const unexpected = tools
    .map((tool) => tool.name)
    .filter((name) => !argumentRequired.has(name) && !answered.includes(name));
  console.log(
    `${tools.length} tool(s) answered, ${errors} rejected an empty request (expected ${argumentRequired.size})`,
  );
  if (unexpected.length > 0 || errors !== argumentRequired.size) {
    console.error(`unexpected result for: ${unexpected.join(", ") || "(none)"}`);
    process.exitCode = 1;
  }
} finally {
  if (!exited) child.kill();
}
