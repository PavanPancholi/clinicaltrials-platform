import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { TrialSummary } from "./api/types";
import { App } from "./App";
import { AuthProvider } from "./auth/AuthContext";
import { SelectionProvider } from "./lib/selection";

const trial = (id: string): TrialSummary => ({
  nct_id: id,
  brief_title: `Study ${id}`,
  overall_status: "RECRUITING",
  study_type: "INTERVENTIONAL",
  phases: ["PHASE2"],
  sponsor_name: "Example University",
  conditions: ["Asthma"],
  countries: ["Peru"],
  enrollment_count: 100,
  enrollment_type: "ESTIMATED",
  start_date: "2024-01-01",
  primary_completion_date: null,
  completion_date: null,
  last_update_posted: null,
  has_results: false,
});
const IDS = ["NCT00000001", "NCT00000002", "NCT00000003", "NCT00000004", "NCT00000005"];
let requested: string[];

beforeEach(() => {
  requested = [];
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  vi.stubGlobal("fetch", async (path: string) => {
    requested.push(path);
    const body = path.includes("/facets")
      ? { countries: ["Peru"], total_trials: 5, last_synced_at: null }
      : { items: IDS.map(trial), total: 5, page: 1, page_size: 20 };
    return new Response(JSON.stringify(body), { status: 200 });
  });
});
afterEach(() => vi.unstubAllGlobals());

function open(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <SelectionProvider>
            <App />
          </SelectionProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("sends the search text and filters to the API", async () => {
  const user = open("/");
  await screen.findByText("Study NCT00000001");
  await user.type(screen.getByRole("searchbox"), "asthma{Enter}");
  await user.click(screen.getByRole("checkbox", { name: "Phase 2" }));
  await waitFor(() => expect(requested).toContain("/api/v1/trials?q=asthma&phase=PHASE2"));
});

it("collects trials to compare, up to four", async () => {
  const user = open("/");
  await user.click(await screen.findByRole("checkbox", { name: `Compare ${IDS[0]}` }));
  const tray = screen.getByRole("complementary", { name: "Trials to compare" });
  expect(within(tray).getByText("Pick at least one more trial")).toBeInTheDocument();
  for (const id of IDS.slice(1, 4)) await user.click(screen.getByRole("checkbox", { name: `Compare ${id}` }));
  expect(within(tray).getByRole("link", { name: "Compare 4 trials" })).toHaveAttribute(
    "href",
    `/compare?${IDS.slice(0, 4).map((id) => `id=${id}`).join("&")}`,
  );
  expect(screen.getByRole("checkbox", { name: `Compare ${IDS[4]}` })).toBeDisabled();
});

it("asks visitors to log in before showing collections", async () => {
  open("/collections");
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});
