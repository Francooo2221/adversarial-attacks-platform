import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi, describe } from "vitest";
import { UploadDatasetStep } from "./upload-dataset";
import "@testing-library/jest-dom/vitest";

vi.mock("sonner", () => ({
  toast: { success: vi.fn() },
}));

describe("UploadDatasetStep", () => {
  const defaultProps = {
    onFolderPathChange: () => {},
    onFilesCountChange: () => {},
    onFilesSelected: () => {},
  };

  it("powinien pozwolić na ręczną zmianę ścieżki do folderu", () => {
    const onFolderPathChange = vi.fn();
    render(<UploadDatasetStep {...defaultProps} folderPath="" selectedFilesCount={0} onFolderPathChange={onFolderPathChange} />);

    fireEvent.change(screen.getByLabelText(/Ścieżka do folderu/i), { target: { value: "moj-dataset" } });

    expect(onFolderPathChange).toHaveBeenCalledWith("moj-dataset");
  });

  it("powinien wyświetlić liczbę wykrytych plików, gdy folder jest wybrany", () => {
    render(<UploadDatasetStep {...defaultProps} folderPath="moje-dane" selectedFilesCount={5} />);
    expect(screen.getByText(/Wykryte pliki: 5/i)).toBeInTheDocument();
  });

  it("nie powinien wyświetlać informacji o plikach, gdy ich liczba wynosi 0", () => {
    render(<UploadDatasetStep {...defaultProps} folderPath="moje-dane" selectedFilesCount={0} />);
    expect(screen.queryByText(/Wykryte pliki/i)).not.toBeInTheDocument();
  });

  it("nie powinien pokazywać podglądu, gdy folder nie jest jeszcze wybrany", () => {
    render(<UploadDatasetStep {...defaultProps} folderPath="" selectedFilesCount={0} />);
    expect(screen.queryByText(/Wykryte pliki/i)).not.toBeInTheDocument();
  });
});
