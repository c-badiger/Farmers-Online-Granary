/** @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import API from "../api";
import Login from "./Login";
import Register from "./Register";

vi.mock("../api", () => ({
  default: {
    post: vi.fn(),
  },
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("password visibility controls", () => {
  it("toggles the login password without submitting or clearing its value", () => {
    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>,
    );

    const password = screen.getByLabelText("Password");
    const form = password.closest("form");
    const submitHandler = vi.fn();
    form.addEventListener("submit", submitHandler);

    fireEvent.change(password, { target: { value: "private-login-value" } });
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));

    expect(password.type).toBe("text");
    expect(password.value).toBe("private-login-value");
    expect(password.autocomplete).toBe("current-password");
    expect(submitHandler).not.toHaveBeenCalled();
    expect(API.post).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Hide password" }));

    expect(password.type).toBe("password");
    expect(password.value).toBe("private-login-value");
  });

  it("toggles registration and confirmation passwords independently", () => {
    render(
      <MemoryRouter>
        <Register />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Register As"), {
      target: { value: "farmer" },
    });

    const password = screen.getByLabelText("Password");
    const confirmation = screen.getByLabelText("Confirm Password");
    const form = password.closest("form");
    const submitHandler = vi.fn();
    form.addEventListener("submit", submitHandler);

    fireEvent.change(password, { target: { value: "private-register-value" } });
    fireEvent.change(confirmation, {
      target: { value: "private-confirm-value" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));

    expect(password.type).toBe("text");
    expect(confirmation.type).toBe("password");
    expect(password.name).toBe("password");
    expect(password.id).toBe("reg-password");
    expect(password.autocomplete).toBe("new-password");
    expect(password.value).toBe("private-register-value");
    expect(confirmation.value).toBe("private-confirm-value");

    fireEvent.click(
      screen.getByRole("button", { name: "Show confirm password" }),
    );
    expect(confirmation.type).toBe("text");
    expect(password.type).toBe("text");

    fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(password.type).toBe("password");
    expect(confirmation.type).toBe("text");
    expect(submitHandler).not.toHaveBeenCalled();
    expect(API.post).not.toHaveBeenCalled();

    fireEvent.click(
      screen.getByRole("button", { name: "Hide confirm password" }),
    );
    expect(confirmation.type).toBe("password");
    expect(confirmation.value).toBe("private-confirm-value");
  });
});
