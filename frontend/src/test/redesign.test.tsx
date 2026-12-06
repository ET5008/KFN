import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "../App";
import { people, preview, rounds, stubApi } from "./fixtures";

function renderRoster() {
  return render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
}

describe("Café workflow", () => {
  it("keeps quick group sizes and the custom input in sync and persists the choice", async () => {
    stubApi({ "/people/": people, "/rounds/": rounds });
    renderRoster();
    fireEvent.click(await screen.findByRole("button", { name: "All present" }));
    fireEvent.click(screen.getByRole("button", { name: "Groups of 4" }));
    expect(screen.getByRole("button", { name: "Groups of 4" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByLabelText("Group size k")).toHaveValue(4);
    expect(localStorage.getItem("kfn.k")).toBe("4");
    fireEvent.change(screen.getByLabelText("Group size k"), {
      target: { value: "2" },
    });
    expect(screen.getByRole("button", { name: "Groups of 2" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("lets attendance be edited from the illustrated preview and invalidates the old arrangement", async () => {
    const fetchMock = stubApi({
      "/people/": people,
      "/rounds/": rounds,
      "/rounds/preview/": preview,
    });
    localStorage.setItem("kfn.present", "[1,2,3,4,5,6,7]");
    renderRoster();
    await screen.findByText("7 of 7 present");
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(
      await screen.findByRole("list", { name: "Proposed groups" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("checkbox", { name: "Ana present" }),
    ).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /Edit attendance/ }));
    fireEvent.click(
      await screen.findByRole("checkbox", { name: "Ana present" }),
    );
    expect(
      screen.queryByRole("list", { name: "Proposed groups" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("6 of 7 present")).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.filter(([url]) =>
        String(url).endsWith("/rounds/confirm/"),
      ),
    ).toHaveLength(0);
  });

  it("preserves adding, renaming, deactivating and reactivating people", async () => {
    const fetchMock = stubApi({});
    const added = { ...people[0], id: 99, name: "Zoe" };
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/rounds/")) return Response.json(rounds);
      if (init?.method === "POST") return Response.json(added);
      if (init?.method === "PATCH")
        return Response.json({ ...added, ...JSON.parse(init.body as string) });
      return Response.json(people);
    });
    renderRoster();
    await screen.findByText("Ana");
    fireEvent.change(screen.getByLabelText("New person's name"), {
      target: { value: "Zoe" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(
      await screen.findByRole("checkbox", { name: "Zoe present" }),
    ).toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: "Rename Zoe" }));
    fireEvent.change(screen.getByLabelText("New name"), {
      target: { value: "Zoe Li" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("checkbox", { name: "Zoe Li present" });
    // The fake server must preserve the renamed name on later PATCH responses.
    added.name = "Zoe Li";
    fireEvent.click(screen.getByRole("button", { name: "Deactivate Zoe Li" }));
    await waitFor(() =>
      expect(
        screen.queryByRole("checkbox", { name: "Zoe Li present" }),
      ).not.toBeInTheDocument(),
    );
    fireEvent.click(screen.getByText("Deactivated (2)"));
    fireEvent.click(screen.getByRole("button", { name: "Reactivate Zoe Li" }));
    expect(
      await screen.findByRole("checkbox", { name: "Zoe Li present" }),
    ).toBeChecked();
  });

  it("renders actual API members for groups larger than the illustrated three/four-person variants", async () => {
    stubApi({
      "/people/": people,
      "/rounds/": rounds,
      "/rounds/preview/": {
        k: 6,
        groups: [{ members: people.slice(0, 6), cost: 0, max_w: 0 }],
        total_cost: 0,
      },
    });
    localStorage.setItem("kfn.present", "[1,2,3,4,5,6]");
    localStorage.setItem("kfn.k", "6");
    renderRoster();
    await screen.findByText("6 of 7 present");
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(await screen.findByText("6 people")).toBeInTheDocument();
    for (const person of people.slice(0, 6))
      expect(
        screen.getByText(person.name, { exact: true }),
      ).toBeInTheDocument();
  });

  it("lets the group size field be cleared and a two-digit size typed", async () => {
    // Ten people present so k = 10 is allowed.
    const many = Array.from({ length: 10 }, (_, i) => ({
      ...people[0],
      id: 100 + i,
      name: `P${i}`,
    }));
    stubApi({ "/people/": many, "/rounds/": rounds });
    localStorage.setItem("kfn.present", JSON.stringify(many.map((p) => p.id)));
    localStorage.setItem("kfn.k", "3");
    renderRoster();
    await screen.findByText("10 of 10 present");
    const kInput = screen.getByLabelText("Group size k");
    fireEvent.change(kInput, { target: { value: "" } });
    expect(kInput).toHaveValue(null);
    fireEvent.change(kInput, { target: { value: "1" } });
    expect(kInput).toHaveValue(1);
    expect(localStorage.getItem("kfn.k")).toBe("3");
    fireEvent.change(kInput, { target: { value: "10" } });
    expect(kInput).toHaveValue(10);
    expect(localStorage.getItem("kfn.k")).toBe("10");
    fireEvent.change(kInput, { target: { value: "1" } });
    fireEvent.blur(kInput);
    expect(kInput).toHaveValue(10);
  });

  it("explains why Generate is disabled when the saved size exceeds attendance", async () => {
    stubApi({ "/people/": people, "/rounds/": rounds });
    localStorage.setItem("kfn.present", "[1,2,3,4]");
    localStorage.setItem("kfn.k", "6");
    renderRoster();
    await screen.findByText("4 of 7 present");
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
    expect(
      screen.getByText(/Groups of 6 need at least 6 people present/),
    ).toBeInTheDocument();
  });
});
