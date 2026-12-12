import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi, describe } from "vitest";
import { SplitDataset } from "./split-dataset";
import "@testing-library/jest-dom/vitest";

describe("SplitDataset", () => {
  const defaultProps = {
    splitMethod: "auto" as const,
    onSplitMethodChange: () => { },
    trainRatio: 70,
    valRatio: 15,
    testRatio: 15,
    onTrainRatioChange: () => { },
    onValRatioChange: () => { },
    onTestRatioChange: () => { },
    manualTrainFolder: "",
    manualValFolder: "",
    manualTestFolder: "",
    onManualTrainFolderChange: () => { },
    onManualValFolderChange: () => { },
    onManualTestFolderChange: () => { },
  };

  it("powinien pokazać pola do wprowadzenia proporcji w trybie auto", () => {
    render(<SplitDataset {...defaultProps} />);
    expect(screen.getByText(/Zbiór treningowy \(%\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Zbiór walidacyjny \(%\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Zbiór testowy \(%\)/i)).toBeInTheDocument();
  });

  it("powinien wyświetlić pola do ręcznego wpisywania tylko w trybie 'manual'", () => {
    const { rerender } = render(
      <SplitDataset {...defaultProps} />
    );
    expect(screen.getByText(/Zbiór treningowy \(%\)/i)).toBeInTheDocument();

    const mockChange = vi.fn();
    rerender(
      <SplitDataset
        {...defaultProps}
        splitMethod="manual"
        onSplitMethodChange={mockChange}
        availableFolders={["train", "val", "test"]}
      />
    );
    expect(screen.getByText(/Folder zbioru treningowego/i)).toBeInTheDocument();
    expect(screen.getByText(/Folder zbioru walidacyjnego/i)).toBeInTheDocument();
    expect(screen.getByText(/Folder zbioru testowego/i)).toBeInTheDocument();
  });

  it("powinien wywołać onSplitMethodChange po kliknięciu w opcję 'Ręczny podział'", () => {
    const mockChange = vi.fn();
    render(
      <SplitDataset {...defaultProps} onSplitMethodChange={mockChange} />
    );
    const manualOption = screen.getByLabelText(/Ręczny podział/i);
    fireEvent.click(manualOption);
    expect(mockChange).toHaveBeenCalledWith("manual");
  });
});