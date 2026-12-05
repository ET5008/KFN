import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "../App";
import { people, preview, rounds, stubApi } from "./fixtures";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Roster page", () => {
  it("renders active people with attendance checkboxes and the round panel", async () => {
    stubApi({ "/people/": people });
    renderAt("/");
    expect(await screen.findByText("Ana")).toBeInTheDocument();
    expect(screen.getByLabelText("Ana present")).toBeInTheDocument();
    expect(screen.queryByLabelText("Old present")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "This round" })).toBeInTheDocument();
    expect(screen.getByLabelText("Group size k")).toBeInTheDocument();
  });

  it("generates a preview of groups with the chosen k", async () => {
    const fetchMock = stubApi({ "/people/": people, "/rounds/preview/": preview });
    localStorage.setItem("kfn.present", JSON.stringify([1, 2, 3, 4, 5, 6, 7]));
    renderAt("/");
    const generate = await screen.findByRole("button", { name: "Generate" });
    await screen.findByText("7 of 7 present");
    fireEvent.click(generate);
    expect(await screen.findByText("Ana, Dev, Gus")).toBeInTheDocument();
    expect(screen.getByText("some met 1×")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/rounds/preview/"));
    const body = JSON.parse(call![1]!.body as string);
    expect(body.present_ids).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(body.k).toBe(3);
  });
});

describe("History page", () => {
  it("renders past rounds with their groups", async () => {
    stubApi({ "/rounds/": rounds });
    renderAt("/history");
    expect(await screen.findByText(/Round #2/)).toBeInTheDocument();
    expect(screen.getByText("Ana, Dev, Gus")).toBeInTheDocument();
    expect(screen.getByText("Eli, Fay, Gus")).toBeInTheDocument();
  });

  it("renders an empty state", async () => {
    stubApi({ "/rounds/": [] });
    renderAt("/history");
    expect(await screen.findByText("No confirmed rounds yet.")).toBeInTheDocument();
  });
});
