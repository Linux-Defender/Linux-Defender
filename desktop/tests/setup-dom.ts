// Registers a DOM for the few tests that dispatch page events. Bun has
// no window of its own, and the app's events travel through it.
import { GlobalRegistrator } from "@happy-dom/global-registrator";

GlobalRegistrator.register({ url: "https://linux-defender.test/" });
