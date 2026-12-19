import assert from "node:assert/strict";
import { MAX_TOOL_TEXT, sanitizeToolText } from "./sanitize";

assert.equal(sanitizeToolText("plain output\nnext line"), "plain output\nnext line");
assert.equal(sanitizeToolText("\u001b[31mred\u001b[0m text"), "red text");
assert.equal(sanitizeToolText("\u001b]0;window title\u0007visible"), "visible");
assert.equal(sanitizeToolText("\u001b]8;;https://example.test\u001b\\link\u001b]8;;\u001b\\"), "link");
assert.equal(sanitizeToolText("\u001b(0ascii"), "ascii");
assert.equal(sanitizeToolText("\u0000bad\u0007chars"), "badchars");
assert.equal(
  sanitizeToolText("api_key=abc123&token: xyz789&password = hidden"),
  "api_key=[REDACTED]&token:[REDACTED]&password=[REDACTED]",
);
assert.equal(sanitizeToolText("Authorization: Bearer eyJhbGciOi.payload.sig"), "Authorization: Bearer [REDACTED]");
assert.equal(sanitizeToolText("safe key=value text"), "safe key=value text");
assert.equal(sanitizeToolText("x".repeat(MAX_TOOL_TEXT + 10)).length, MAX_TOOL_TEXT);
console.log("sanitizeToolText checks passed");
