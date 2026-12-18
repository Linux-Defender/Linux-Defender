import { describe, expect, test } from "bun:test";

import { virusTotalActionState } from "../src/virusTotalTarget";

describe("virusTotalActionState", () => {
  test("is ready only for one checked regular file", () => {
    expect(virusTotalActionState([], null, false)).toEqual({ singleTarget: null, ready: false, hint: "empty" });
    const selection = ["/home/user/file.bin"];
    expect(virusTotalActionState(selection, { selection, file: true }, false)).toEqual({
      singleTarget: "/home/user/file.bin",
      ready: true,
      hint: null,
    });
    expect(virusTotalActionState(selection, { selection, file: false }, false)).toEqual({
      singleTarget: "/home/user/file.bin",
      ready: false,
      hint: "folder",
    });
    expect(virusTotalActionState(selection, { selection, file: null }, false)).toEqual({
      singleTarget: "/home/user/file.bin",
      ready: false,
      hint: null,
    });
    expect(virusTotalActionState(["/home/user/a", "/home/user/b"], null, false)).toEqual({
      singleTarget: null,
      ready: false,
      hint: "multiple",
    });
    expect(virusTotalActionState(selection, { selection, file: true }, true)).toEqual({
      singleTarget: "/home/user/file.bin",
      ready: false,
      hint: null,
    });
  });

  test("a stale answer for an earlier selection does not enable the action", () => {
    expect(virusTotalActionState(["/home/user/file.bin"], { selection: ["/home/user/old.bin"], file: true }, false)).toEqual({
      singleTarget: "/home/user/file.bin",
      ready: false,
      hint: null,
    });
  });
});
