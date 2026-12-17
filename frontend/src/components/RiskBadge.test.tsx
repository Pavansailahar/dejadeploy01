import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { RiskBadge } from "./RiskBadge";

describe("RiskBadge", () => {
  it("renders the risk level", () => {
    render(<RiskBadge level="HIGH" />);
    expect(screen.getByText("HIGH")).toBeInTheDocument();
  });

  it("renders the numeric score when provided", () => {
    render(<RiskBadge level="CRITICAL" score={92} />);
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
    expect(screen.getByText("(92/100)")).toBeInTheDocument();
  });

  it("uses the configured colour style per level", () => {
    const { container } = render(<RiskBadge level="LOW" score={4} />);
    expect(container.firstElementChild?.className).toContain("emerald");
  });
});
