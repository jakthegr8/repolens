import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(cleanup);

// The chat calls useRouter(), which needs the App Router that tests do not mount. A test that checks the router's
// calls mocks it again, with spies of its own.
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: () => undefined }) }));
