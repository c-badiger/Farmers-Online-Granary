import { describe, expect, it } from "vitest";
import {
  formatQuantity,
  isQuantityValid,
  minimumQuantity,
  quantityStep,
} from "./quantity";

describe("bulk quantity formatting", () => {
  it.each([
    ["20", "20 kg"],
    ["99", "99 kg"],
    ["100", "1 quintal"],
    ["150", "1.5 quintals"],
    ["200", "2 quintals"],
    ["1000", "10 quintals"],
  ])("formats %s kg as %s", (quantity, expected) => {
    expect(formatQuantity(quantity, "kg")).toBe(expected);
  });

  it("formats configured quintal and tonne amounts as their kg equivalent", () => {
    expect(formatQuantity("0.2", "quintal")).toBe("20 kg");
    expect(formatQuantity("0.02", "ton")).toBe("20 kg");
  });

  it("keeps piece quantities outside the bulk minimum", () => {
    expect(formatQuantity("3", "piece")).toBe("3 pieces");
    expect(minimumQuantity("piece")).toBe(1);
    expect(isQuantityValid(1, "piece", 5)).toBe(true);
    expect(isQuantityValid(0.5, "piece", 5)).toBe(false);
  });
});

describe("bulk quantity validation", () => {
  it("validates the 20kg minimum and respects unit precision steps", () => {
    expect(isQuantityValid(19, "kg", 100)).toBe(false);
    expect(isQuantityValid(20, "kg", 100)).toBe(true);
    expect(isQuantityValid(99, "kg", 100)).toBe(true);
    expect(isQuantityValid(0.2, "quintal", 1)).toBe(true);
    expect(isQuantityValid(0.02, "ton", 1)).toBe(true);
    expect(quantityStep("ton")).toBe(0.001);
    expect(formatQuantity("0.099", "ton")).toBe("99 kg");
  });
});
