import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { Badge, StatCard, Empty, fmtTime } from "./ui.jsx";

describe("Badge", () => {
  it("renders the value with a kind-scoped class", () => {
    const { container } = render(<Badge kind="level" value="ERROR" />);
    const el = container.querySelector(".badge");
    expect(el).toHaveTextContent("ERROR");
    expect(el).toHaveClass("level-error");
  });

  it("lowercases the value for the class", () => {
    const { container } = render(<Badge kind="sev" value="HIGH" />);
    expect(container.querySelector(".badge")).toHaveClass("sev-high");
  });
});

describe("StatCard", () => {
  it("shows label, value and tone", () => {
    const { container } = render(<StatCard label="Errors" value={42} tone="danger" />);
    expect(screen.getByText("Errors")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(container.querySelector(".stat-card")).toHaveClass("tone-danger");
  });
});

describe("Empty", () => {
  it("renders its children", () => {
    render(<Empty>Nothing here</Empty>);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});

describe("fmtTime", () => {
  it("returns an em dash for falsy input", () => {
    expect(fmtTime(null)).toBe("—");
    expect(fmtTime(undefined)).toBe("—");
  });

  it("formats a valid timestamp to a non-empty string", () => {
    const out = fmtTime("2026-07-15T10:00:00Z");
    expect(typeof out).toBe("string");
    expect(out.length).toBeGreaterThan(0);
    expect(out).not.toBe("—");
  });
});
