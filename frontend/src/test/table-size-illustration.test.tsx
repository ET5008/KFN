import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "../App";
import { people, rounds, stubApi } from "./fixtures";

function expectSeats(size: number) {
  const illustration = screen.getByRole("img", {
    name: `${size} people at a table`,
  });
  expect(
    illustration.querySelectorAll('img[src="/assets/cafe/person.svg"]'),
  ).toHaveLength(size);
}

describe("Group-size illustration", () => {
  it("reflects every quick group-size choice in the people around the table", async () => {
    stubApi({ "/people/": people, "/rounds/": rounds });
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expectSeats(3);
    await screen.findByRole("checkbox", { name: "Ana present" });
    fireEvent.click(screen.getByRole("button", { name: "All present" }));
    for (const size of [2, 3, 4, 5, 6]) {
      fireEvent.click(
        screen.getByRole("button", { name: `Groups of ${size}` }),
      );
      expectSeats(size);
    }
  });

  it("reflects custom sizes up to ten and the restored selection", async () => {
    stubApi({
      "/people/": Array.from({ length: 12 }, (_, index) => ({
        ...people[0],
        id: index + 1,
      })),
      "/rounds/": rounds,
    });
    localStorage.setItem("kfn.k", "5");
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expectSeats(5);
    await screen.findByText("0 of 12 present");
    fireEvent.click(screen.getByRole("button", { name: "All present" }));
    for (const size of [7, 8, 9, 10, 2]) {
      fireEvent.change(screen.getByLabelText("Group size k"), {
        target: { value: String(size) },
      });
      expectSeats(size);
    }
  });
});
