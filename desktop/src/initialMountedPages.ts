import type { PageId } from "./pageId";

// Scan and Preferences must be mounted from the start: App's selectPage()
// dispatches navigation events synchronously, before a lazily mounted page's
// useEffect has attached its window listeners. Scan needs target/open events;
// Preferences needs the section deep link from URL inspection.
export const INITIAL_MOUNTED_PAGES: readonly PageId[] = ["overview", "scan", "preferences"];
