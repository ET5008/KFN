import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "../App";
import { people, preview, round, rounds, stubApi } from "./fixtures";

function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe("KFN MVP flow", () => {
  it("previews, regenerates, confirms, and shows the confirmed round in history", async () => {
    const fetchMock = stubApi({
      "/people/": people,
      "/rounds/preview/": preview,
      "/rounds/confirm/": round,
      "/rounds/": rounds,
    });
    localStorage.setItem("kfn.present", JSON.stringify([1, 2, 3, 4, 5, 6, 7]));
    renderApp();

    const kInput = await screen.findByLabelText("Group size k");
    fireEvent.change(kInput, { target: { value: "3" } });
    fireEvent.click(await screen.findByRole("button", { name: "Generate" }));

    expect(await screen.findByText("Ana, Dev, Gus")).toBeInTheDocument();
    expect(screen.getByText("2 groups: 3, 4")).toBeInTheDocument();
    expect(screen.getByText("all new")).toBeInTheDocument();

    const regenerate = screen.getByRole("button", { name: "Regenerate" });
    fireEvent.click(regenerate);

    const previewCalls = fetchMock.mock.calls.filter((call) =>
      String(call[0]).endsWith("/rounds/preview/"),
    );
    expect(previewCalls).toHaveLength(2);
    const previewBody = JSON.parse(previewCalls[1][1]!.body as string);
    expect(previewBody.present_ids).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(previewBody.k).toBe(3);
    expect(previewBody.seed).toBeTypeOf("number");

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Confirm" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Round #2 confirmed",
    );

    fireEvent.click(screen.getByRole("link", { name: "History" }));
    expect(await screen.findByText(/Round #2/)).toBeInTheDocument();
    expect(screen.getByText("Ana, Dev, Gus")).toBeInTheDocument();
  });

  it("supports k = 2 and keeps one-on-one preview input contract-compliant", async () => {
    const fetchMock = stubApi({
      "/people/": people,
      "/rounds/preview/": preview,
    });
    localStorage.setItem("kfn.present", JSON.stringify([1, 2, 3, 4, 5, 6, 7]));
    renderApp();

    fireEvent.change(await screen.findByLabelText("Group size k"), {
      target: { value: "2" },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Generate" }));
    expect(await screen.findByText("Ana, Dev, Gus")).toBeInTheDocument();

    const call = fetchMock.mock.calls.find((item) =>
      String(item[0]).endsWith("/rounds/preview/"),
    );
    const body = JSON.parse(call![1]!.body as string);
    expect(body.k).toBe(2);
    expect(body.present_ids).toHaveLength(7);
  });

  it("clears the current groups immediately when attendance changes", async () => {
    stubApi({ "/people/": people, "/rounds/preview/": preview });
    localStorage.setItem("kfn.present", JSON.stringify([1, 2, 3, 4, 5, 6, 7]));
    const { container } = renderApp();

    fireEvent.click(await screen.findByRole("button", { name: "Generate" }));
    expect(await screen.findByText("2 groups: 3, 4")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Edit attendance" }));
    fireEvent.click(screen.getByLabelText("Gus present"));
    expect(screen.queryByText("2 groups: 3, 4")).not.toBeInTheDocument();
    expect(container.querySelector(".group-cards")).toBeNull();
    expect(screen.getByRole("button", { name: "Confirm" })).toBeDisabled();
  });

  it("prevents generation with fewer than two people or k above attendance", async () => {
    stubApi({ "/people/": people });
    localStorage.setItem("kfn.present", JSON.stringify([1]));
    renderApp();

    const generate = await screen.findByRole("button", { name: "Generate" });
    expect(generate).toBeDisabled();
    expect(
      screen.getByText("1 present. Mark at least 2 people present"),
    ).toBeInTheDocument();

    const kInput = screen.getByLabelText("Group size k");
    fireEvent.change(kInput, { target: { value: "99" } });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });
});
