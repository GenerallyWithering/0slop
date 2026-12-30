import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "../src/app/App";
import { changeLook, CHOICES, NORMAL } from "../src/lib/look";

const open = () =>
  render(
    <MemoryRouter initialEntries={["/settings"]}>
      <App />
    </MemoryRouter>,
  );

afterEach(() => {
  vi.restoreAllMocks();
  cleanup();
  changeLook(NORMAL);
});

test("a change shows right away and is saved", async () => {
  open();
  await userEvent.selectOptions(screen.getByLabelText("Text size"), "Extra large");
  expect(document.documentElement.dataset.textSize).toBe("Extra large");
  vi.resetModules();
  const afterReload = await import("../src/lib/look");
  afterReload.showLook();
  expect(document.documentElement.dataset.textSize).toBe("Extra large");
});

test("one button puts everything back", async () => {
  const another = CHOICES.accent.find((choice) => choice !== NORMAL.accent) ?? "";
  open();
  await userEvent.selectOptions(screen.getByLabelText("Accent color"), another);
  await userEvent.click(screen.getByRole("button", { name: "Use the normal look" }));
  expect(document.documentElement.dataset.accent).toBe(NORMAL.accent);
  expect(screen.getByLabelText<HTMLSelectElement>("Accent color").value).toBe(NORMAL.accent);
});

test("a choice that can't be saved is told", async () => {
  open();
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  await userEvent.selectOptions(screen.getByLabelText("Font"), "Serif");
  expect(screen.getByRole("alert").textContent).toContain("couldn't be saved");
});

test("a damaged setting becomes the normal one", async () => {
  for (const damaged of ["not json", "null", '{"font":"gone"}']) {
    localStorage.setItem("look", damaged);
    vi.resetModules();
    const afterReload = await import("../src/lib/look");
    afterReload.showLook();
    expect(document.documentElement.dataset.font).toBe("System");
  }
});
