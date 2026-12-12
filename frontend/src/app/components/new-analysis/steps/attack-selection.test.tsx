import { render, screen } from "@testing-library/react";
import { expect, it, describe } from "vitest";
import { AttackSelection } from "./attack-selection";
import "@testing-library/jest-dom/vitest";

const mockAttackLabels = {
  whitebox: "Ataki White-box",
  blackbox: "Ataki Black-box"
};

const mockAttacks = [
  { id: "fgsm", name: "FGSM", type: "whitebox", description: "Szybki atak gradientowy" },
  { id: "pgd", name: "PGD", type: "whitebox", description: "Iteracyjny atak PGD" },
  { id: "boundary", name: "Boundary Attack", type: "blackbox", description: "Atak decyzyjny" },
];

describe("AttackSelection", () => {
  it("powinien wyświetlić kartę z opisem po wybraniu konkretnego ataku", () => {
    render(
      <AttackSelection 
        selectedAttack="fgsm" 
        attacks={mockAttacks} 
        onAttackChange={() => {}} 
      />
    );
    expect(screen.getByText(/Wybrany atak:/i)).toBeInTheDocument();
    expect(screen.getByText("FGSM")).toBeInTheDocument();
    expect(screen.getByText(/Szybki atak gradientowy/i)).toBeInTheDocument();
  });

  it("nie powinien wyświetlać karty opisu, gdy selectedAttack jest pusty", () => {
    render(
      <AttackSelection 
        selectedAttack="" 
        attacks={mockAttacks} 
        onAttackChange={() => {}} 
      />
    );
    expect(screen.queryByText(/Wybrany atak:/i)).not.toBeInTheDocument();
  });

  it("powinien wyświetlić pola parametrów wybranego ataku z aktualnymi wartościami", () => {
    const attacks = [{
      ...mockAttacks[1],
      params: [
        { key: "epsilon", label: "Epsilon", type: "float" as const, default: 0.1, min: 0.001, max: 1, step: 0.001, description: "Perturbacja" },
        { key: "num_iter", label: "Liczba iteracji", type: "int" as const, default: 20, min: 1, max: 1000, step: 1, description: "Iteracje" },
      ],
    }];
    render(
      <AttackSelection
        selectedAttack="pgd"
        attacks={attacks}
        onAttackChange={() => {}}
        attackParams={{ epsilon: 0.2, num_iter: 20 }}
        onAttackParamsChange={() => {}}
      />
    );

    expect(screen.getByLabelText("Epsilon")).toHaveValue(0.2);
    expect(screen.getByLabelText("Liczba iteracji")).toHaveValue(20);
  });

  it("powinien renderować Select z placeholderem", () => {
    render(
      <AttackSelection 
        selectedAttack="" 
        attacks={mockAttacks} 
        onAttackChange={() => {}} 
      />
    );

    expect(screen.getByText(/Wybierz atak\.\.\./i)).toBeInTheDocument();
  });
});