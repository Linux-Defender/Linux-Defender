import { describe, expect, test } from "bun:test";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { useActivityRefresh } from "../src/pages/useActivityRefresh";

type RequestRefresh = ReturnType<typeof useActivityRefresh>;

declare global {
  // React 19 checks this before enabling act() warnings in tests.
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean;
}

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

function Probe({
  active,
  refresh,
  handle,
}: {
  active: boolean;
  refresh: () => Promise<void>;
  handle: { current: RequestRefresh | null };
}) {
  handle.current = useActivityRefresh(active, refresh);
  return null;
}

function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((settle) => {
    resolve = settle;
  });
  return { promise, resolve };
}

describe("useActivityRefresh", () => {
  test("waits without Promise.withResolvers on older WebKitGTK", async () => {
    const promiseConstructor = Promise as unknown as { withResolvers?: unknown };
    const original = promiseConstructor.withResolvers;
    promiseConstructor.withResolvers = undefined;
    const container = document.createElement("div");
    const root = createRoot(container);
    const handle: { current: RequestRefresh | null } = { current: null };
    const first = deferred();
    let calls = 0;
    const refresh = () => {
      calls += 1;
      return calls === 1 ? first.promise : Promise.resolve();
    };
    try {
      await act(async () => {
        root.render(createElement(Probe, { active: true, refresh, handle }));
      });
      expect(calls).toBe(1);
      let settled = false;
      const waiting = handle.current!(true).then(() => {
        settled = true;
      });
      await Promise.resolve();
      expect(settled).toBe(false);
      await act(async () => {
        first.resolve();
        await waiting;
      });
      expect(settled).toBe(true);
      expect(calls).toBe(2);
    } finally {
      await act(async () => root.unmount());
      promiseConstructor.withResolvers = original;
    }
  });

  test("serializes visible refreshes and stays dirty while hidden", async () => {
    const container = document.createElement("div");
    const root = createRoot(container);
    const handle: { current: RequestRefresh | null } = { current: null };
    const gates = [deferred(), deferred(), deferred()];
    let calls = 0;
    const refresh = () => {
      const gate = gates[calls];
      calls += 1;
      return gate ? gate.promise : Promise.resolve();
    };
    let active = false;
    await act(async () => {
      root.render(createElement(Probe, { active, refresh, handle }));
    });
    expect(calls).toBe(0);

    // Hidden requests resolve immediately and do not touch the network.
    await act(async () => {
      await handle.current!(true);
    });
    expect(calls).toBe(0);

    await act(async () => {
      active = true;
      root.render(createElement(Probe, { active, refresh, handle }));
    });
    expect(calls).toBe(1);

    // Two more requests coalesce behind the in-flight refresh, then run once.
    let firstDone = false;
    let secondDone = false;
    const waiting = Promise.all([
      handle.current!(true).then(() => { firstDone = true; }),
      handle.current!(true).then(() => { secondDone = true; }),
    ]);
    expect(calls).toBe(1);
    await act(async () => {
      gates[0]!.resolve();
    });
    expect(calls).toBe(2);
    expect(firstDone || secondDone).toBe(false);
    await act(async () => {
      gates[1]!.resolve();
      await waiting;
    });
    expect(calls).toBe(2);
    expect(firstDone && secondDone).toBe(true);

    // Going hidden keeps a request dirty until the page is shown again.
    await act(async () => {
      active = false;
      root.render(createElement(Probe, { active, refresh, handle }));
    });
    await act(async () => {
      await handle.current!(true);
    });
    expect(calls).toBe(2);
    await act(async () => {
      active = true;
      root.render(createElement(Probe, { active, refresh, handle }));
    });
    expect(calls).toBe(3);
    await act(async () => {
      gates[2]!.resolve();
    });
    await act(async () => root.unmount());
  });
});
