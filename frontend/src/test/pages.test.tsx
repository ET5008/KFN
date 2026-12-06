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
    expect(screen.getByRole("heading", { name: "KFN" })).toBeInTheDocument();
    expect(
      screen.getByText(
        "KNN finds the people most like you. KFN finds the ones you haven't met.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Ana present")).toBeInTheDocument();
    expect(screen.queryByLabelText("Old present")).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "This round" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Group size k")).toBeInTheDocument();
  });

  it("generates a preview of groups with the chosen k", async () => {
    const fetchMock = stubApi({
      "/people/": people,
      "/rounds/preview/": preview,
    });
    localStorage.setItem("kfn.present", JSON.stringify([1, 2, 3, 4, 5, 6, 7]));
    renderAt("/");
    const generate = await screen.findByRole("button", { name: "Generate" });
    await screen.findByText("7 of 7 present");
    fireEvent.click(generate);
    expect(await screen.findByText("Ana, Dev, Gus")).toBeInTheDocument();
    expect(screen.getByText("some met 1×")).toBeInTheDocument();
    expect(screen.getByText("2 groups: 3, 4")).toBeInTheDocument();
    expect(screen.getAllByText(/Group [1-2]/)).toHaveLength(2);
    const call = fetchMock.mock.calls.find((c) =>
      String(c[0]).endsWith("/rounds/preview/"),
    );
    const body = JSON.parse(call![1]!.body as string);
    expect(body.present_ids).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(body.k).toBe(3);
  });

  it("disables Generate when attendance or k is invalid", async () => {
    stubApi({ "/people/": people });
    localStorage.setItem("kfn.present", JSON.stringify([1]));
    renderAt("/");
    const generate = await screen.findByRole("button", { name: "Generate" });
    expect(generate).toBeDisabled();
  });

  it("renders the no-people state", async () => {
    stubApi({ "/people/": [] });
    renderAt("/");
    expect(
      await screen.findByText("No people yet. Add people above."),
    ).toBeInTheDocument();
  });

  it("renders API errors", async () => {
    stubApi({});
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("not found");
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
    expect(
      await screen.findByText("No confirmed rounds yet."),
    ).toBeInTheDocument();
  });

  it("renders an API error", async () => {
    stubApi({});
    renderAt("/history");
    expect(await screen.findByRole("alert")).toHaveTextContent("not found");
  });
});
